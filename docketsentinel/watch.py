"""Watchlist, matching, the seen-filings store, and digests."""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from . import sources
from .summarize import summarize

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WATCHLIST = {"parties": [], "courts": ["dcd", "mdb"], "use_courtlistener_feed": True,
                     "use_courtlistener_api": False}
SUFFIXES = {"INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO", "LIMITED": "LTD", "L L C": "LLC"}


def data_dir() -> Path:
    d = Path(os.environ.get("DOCKET_DATA_DIR") or ROOT / "local-data")
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_watchlist() -> dict:
    p = data_dir() / "watchlist.json"
    wl = dict(DEFAULT_WATCHLIST)
    if p.exists():
        wl.update(json.loads(p.read_text()))
    return wl


def save_watchlist(wl: dict) -> dict:
    clean = dict(DEFAULT_WATCHLIST)
    parties = []
    for p in wl.get("parties", []):
        name = (p.get("name") if isinstance(p, dict) else str(p)).strip()
        if name:
            aliases = [a.strip() for a in (p.get("aliases", []) if isinstance(p, dict) else []) if a.strip()]
            parties.append({"name": name, "aliases": aliases})
    clean["parties"] = parties
    courts = []
    for c in wl.get("courts", []):
        c = str(c).strip().lower()
        if c:
            sources.pacer_rss_url(c)  # validates
            courts.append(c)
    clean["courts"] = courts
    clean["use_courtlistener_feed"] = bool(wl.get("use_courtlistener_feed", True))
    clean["use_courtlistener_api"] = bool(wl.get("use_courtlistener_api", False))
    (data_dir() / "watchlist.json").write_text(json.dumps(clean, indent=1))
    return clean


def norm(s: str) -> str:
    s = s.upper().replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    for long, short in SUFFIXES.items():
        s = re.sub(rf"\b{long}\b", short, s)
    return s


def matches(party: dict, title: str) -> bool:
    t = f" {norm(title)} "
    for name in [party["name"], *party.get("aliases", [])]:
        n = norm(name)
        if n and f" {n} " in t:
            return True
    return False


def db() -> sqlite3.Connection:
    con = sqlite3.connect(data_dir() / "docketsentinel.sqlite3")
    con.execute("""CREATE TABLE IF NOT EXISTS filings (guid TEXT PRIMARY KEY, party TEXT, source TEXT, court TEXT,
                   case_number TEXT, case_title TEXT, entry_type TEXT, plain TEXT, urgency TEXT, link TEXT, filed TEXT,
                   first_seen TEXT)""")
    return con


def check(offline: bool = False, watchlist: dict | None = None, timeout: int = 30) -> dict:
    wl = {**DEFAULT_WATCHLIST, **(watchlist or load_watchlist())}
    if not wl["parties"]:
        raise ValueError("Add at least one party name to watch.")
    entries, errors, polled = [], [], []
    if offline:
        entries = sources.fixture_entries()
        polled.append("offline fixtures (real feeds captured 2026-11-28)")
    else:
        for c in wl["courts"]:
            try:
                got = sources.fetch_pacer_rss(c, timeout)
                entries += got
                polled.append(f"{c} court RSS ({len(got)} entries)")
            except Exception as exc:
                errors.append(f"{c} court RSS: {type(exc).__name__}: {exc}")
        for p in wl["parties"]:
            if wl.get("use_courtlistener_feed"):
                try:
                    got = sources.fetch_courtlistener_feed(p["name"], timeout)
                    entries += got
                    polled.append(f"CourtListener feed for {p['name']} ({len(got)} entries)")
                except Exception as exc:
                    errors.append(f"CourtListener feed for {p['name']}: {type(exc).__name__}: {exc}")
            if wl.get("use_courtlistener_api"):
                try:
                    got = sources.fetch_courtlistener_api(p["name"], timeout=timeout)
                    entries += got
                    polled.append(f"CourtListener API for {p['name']} ({len(got)} entries)")
                except Exception as exc:
                    errors.append(f"CourtListener API for {p['name']}: {exc}")
    con = db()
    new, now = [], time.strftime("%Y-%m-%dT%H:%M:%S")
    for e in entries:
        for p in wl["parties"]:
            if not matches(p, e.case_title):
                continue
            s = summarize(e.entry_type, e.case_title)
            cur = con.execute("INSERT OR IGNORE INTO filings VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                              (e.guid, p["name"], e.source, e.court, e.case_number, e.case_title, e.entry_type,
                               s["plain"], s["urgency"], e.link, e.filed, now))
            if cur.rowcount:
                new.append({**e.to_dict(), "party": p["name"], "plain": s["plain"], "urgency": s["urgency"]})
            break
    con.commit()
    con.close()
    order = {"high": 0, "medium": 1, "low": 2}
    new.sort(key=lambda x: (order[x["urgency"]], x["case_title"]))
    return {"checked_at": now, "offline": offline, "polled": polled, "errors": errors, "scanned": len(entries),
            "new": new}


def history(limit: int = 200) -> list[dict]:
    con = db()
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("SELECT * FROM filings ORDER BY first_seen DESC, filed DESC LIMIT ?", (limit,))]
    con.close()
    return rows


def digest_markdown(result: dict) -> str:
    lines = [f"# Docket Sentinel digest ({result['checked_at']})", ""]
    if not result["new"]:
        lines.append("No new filings for your watched parties.")
    for f in result["new"]:
        lines += [f"## [{f['urgency'].upper()}] {f['case_title']}", f"{f['court']} · {f['case_number']} · filed {f['filed']}",
                  "", f"**{f['entry_type'] or 'Docket entry'}**: {f['plain']}", "", f"[Open on the court site]({f['link']})", ""]
    if result["errors"]:
        lines += ["## Sources that failed", *[f"- {e}" for e in result["errors"]]]
    lines.append("\n_Plain-English summaries are rule-based explanations of the docket entry type, not legal advice._")
    return "\n".join(lines)


def digest_html(result: dict) -> str:
    e = html.escape
    color = {"high": "#c62828", "medium": "#b7791f", "low": "#5a6b80"}
    parts = [f"<h2>Docket Sentinel digest ({e(result['checked_at'])})</h2>"]
    for f in result["new"]:
        parts.append(f"<div style='border-left:4px solid {color[f['urgency']]};padding:6px 12px;margin:8px 0'>"
                     f"<b>{e(f['case_title'])}</b><br><small>{e(f['court'])} · {e(f['case_number'])} · {e(f['filed'])}</small>"
                     f"<p><b>{e(f['entry_type'])}</b>: {e(f['plain'])}</p><a href='{e(f['link'])}'>Open</a></div>")
    if not result["new"]:
        parts.append("<p>No new filings for your watched parties.</p>")
    return "".join(parts)
