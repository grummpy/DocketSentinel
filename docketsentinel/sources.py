"""Docket sources. Every network call here is a read-only GET of public data."""
from __future__ import annotations

import email.utils
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "samples" / "real-feeds-2026-11-28"
UA = "DocketSentinel/1.0 (+https://github.com/grummpy/DocketSentinel)"
ATOM = "{http://www.w3.org/2005/Atom}"


@dataclass
class Entry:
    guid: str
    source: str  # pacer-rss:<court> | courtlistener-feed | courtlistener-api
    court: str
    case_number: str
    case_title: str
    entry_type: str
    link: str
    filed: str  # ISO date/time as published

    def to_dict(self):
        return self.__dict__.copy()


def _get(url: str, timeout: int = 30, headers: dict | None = None) -> bytes:
    """GET with two retries: court CM/ECF RSS endpoints intermittently answer 404/5xx under load."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403) or attempt == 2:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError("unreachable")


def pacer_rss_url(court: str) -> str:
    if not re.fullmatch(r"[a-z]{2,6}", court):
        raise ValueError(f"bad court code {court!r} (examples: dcd, mdb, vawd)")
    return f"https://ecf.{court}.uscourts.gov/cgi-bin/rss_outside.pl"


def parse_pacer_rss(data: bytes, court: str) -> list[Entry]:
    if not data.strip():
        return []
    root = ET.fromstring(data)
    out: list[Entry] = []
    by_guid: dict[str, Entry] = {}
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        num, _, name = title.partition(" ")
        desc = html.unescape(it.findtext("description") or "")
        from .summarize import extract_entry_type

        filed = it.findtext("pubDate") or ""
        try:
            filed = email.utils.parsedate_to_datetime(filed).isoformat()
        except (TypeError, ValueError):
            pass
        guid = (it.findtext("guid") or it.findtext("link") or title).strip()
        etype = extract_entry_type(desc)
        if guid in by_guid:  # one docket entry can be published once per entry type; merge them
            prev = by_guid[guid]
            if etype and etype not in prev.entry_type:
                prev.entry_type = f"{prev.entry_type}; {etype}" if prev.entry_type else etype
            continue
        e = Entry(guid=guid, source=f"pacer-rss:{court}", court=court, case_number=num,
                  case_title=re.sub(r"\s+", " ", name).strip(), entry_type=etype,
                  link=(it.findtext("link") or "").strip(), filed=filed)
        by_guid[guid] = e
        out.append(e)
    return out


def fetch_pacer_rss(court: str, timeout: int = 30) -> list[Entry]:
    return parse_pacer_rss(_get(pacer_rss_url(court), timeout), court)


def courtlistener_feed_url(party: str) -> str:
    q = urllib.parse.quote(f'"{party}"')
    return f"https://www.courtlistener.com/feed/search/?q={q}&type=r&order_by=dateFiled%20desc"


def parse_courtlistener_feed(data: bytes) -> list[Entry]:
    root = ET.fromstring(data)
    out = []
    for e in root.iter(ATOM + "entry"):
        link = e.find(ATOM + "link")
        href = link.get("href") if link is not None else ""
        summary = re.sub(r"<[^>]+>", " ", html.unescape(e.findtext(ATOM + "summary") or ""))
        summary = re.sub(r"\s+", " ", summary.replace("Original document", "")).strip()
        # Drop the stamped PDF header ("Case 1:26-cv-1 Document 17 Filed 11/24/26 Page 1 of 3") that leads OCR text.
        summary = re.sub(r"^Case [\w:.-]+ (?:Document|Doc\.?) [\d-]+ Filed [\d/]+ Page \d+ of \d+\s*", "", summary)
        m = re.search(r"/docket/(\d+)/(?:(\d+)/)?", href)
        out.append(Entry(guid=(e.findtext(ATOM + "id") or href).strip(), source="courtlistener-feed",
                         court=(e.findtext(f"{ATOM}author/{ATOM}name") or "").strip(),
                         case_number=f"CL docket {m.group(1)}" if m else "",
                         case_title=(e.findtext(ATOM + "title") or "").strip(), entry_type=summary[:300],
                         link=href, filed=(e.findtext(ATOM + "published") or "").strip()))
    return out


def fetch_courtlistener_feed(party: str, timeout: int = 30) -> list[Entry]:
    return parse_courtlistener_feed(_get(courtlistener_feed_url(party), timeout))


def courtlistener_token() -> str:
    cfg = ROOT / "config.local.json"
    if cfg.exists():
        tok = json.loads(cfg.read_text()).get("courtlistener_token", "")
        if tok:
            return tok
    return os.environ.get("COURTLISTENER_TOKEN", "")


def fetch_courtlistener_api(party: str, token: str | None = None, timeout: int = 30) -> list[Entry]:
    """CourtListener REST v4 search (RECAP). Needs a free API token. Returns docket entries with descriptions."""
    token = token or courtlistener_token()
    if not token:
        raise ValueError("CourtListener API needs a free token: put it in config.local.json as courtlistener_token "
                         "or set COURTLISTENER_TOKEN. The keyless CourtListener feed still works without it.")
    q = urllib.parse.urlencode({"q": f'"{party}"', "type": "r", "order_by": "entry_date_filed desc"})
    data = json.loads(_get(f"https://www.courtlistener.com/api/rest/v4/search/?{q}", timeout,
                           {"Authorization": f"Token {token}"}))
    out = []
    for d in data.get("results", []):
        for doc in d.get("recap_documents", [])[:5]:
            out.append(Entry(guid=f"cl-api:{doc.get('id')}", source="courtlistener-api", court=d.get("court", ""),
                             case_number=d.get("docketNumber", ""), case_title=d.get("caseName", ""),
                             entry_type=(doc.get("description") or doc.get("short_description") or "")[:300],
                             link="https://www.courtlistener.com" + (doc.get("absolute_url") or d.get("docket_absolute_url", "")),
                             filed=doc.get("entry_date_filed") or d.get("dateFiled") or ""))
    return out


def fixture_entries() -> list[Entry]:
    out = []
    for court in ("dcd", "mdb"):
        out += parse_pacer_rss((FIXTURES / f"{court}.xml").read_bytes(), court)
    out += parse_courtlistener_feed((FIXTURES / "courtlistener-wmata.xml").read_bytes())
    return out
