import ast
import os
from pathlib import Path

import pytest

from docketsentinel import sources, watch
from docketsentinel.summarize import extract_entry_type, summarize

FIX = Path(__file__).resolve().parents[1] / "samples" / "real-feeds-2026-11-28"
WL = {"parties": [{"name": "Regal Cinemas, Inc."},
                  {"name": "Washington Metropolitan Area Transit Authority", "aliases": ["WMATA"]},
                  {"name": "Judicial Watch"}], "courts": ["dcd", "mdb"]}


@pytest.mark.parametrize("etype,urgency,word", [
    ("Complaint", "high", "lawsuit"),
    ("Answer to Complaint", "medium", "answer"),
    ("Summons Returned Executed", "medium", "21 days"),
    ("Motion to Dismiss", "high", "throw out"),
    ("Order", "medium", "judge"),
    ("BNC Certificate of Mailing", "low", "mailed"),
])
def test_summary_rules(etype, urgency, word):
    s = summarize(etype)
    assert s["urgency"] == urgency
    assert word.lower() in s["plain"].lower()


def test_extract_entry_type():
    assert extract_entry_type("[Memorandum in opposition to motion] (12)") == "Memorandum in opposition to motion"


def test_parse_real_pacer_fixture_merges_duplicate_guids():
    entries = sources.parse_pacer_rss((FIX / "dcd.xml").read_bytes(), "dcd")
    assert entries and len({e.guid for e in entries}) == len(entries)
    assert all(e.court == "dcd" and e.link.startswith("https://ecf.dcd.uscourts.gov") for e in entries)
    assert any("Regal Cinemas" in e.case_title.title() or "REGAL" in e.case_title for e in entries)


def test_parse_real_courtlistener_fixture():
    entries = sources.parse_courtlistener_feed((FIX / "courtlistener-wmata.xml").read_bytes())
    assert entries and all(e.source == "courtlistener-feed" and "courtlistener.com" in e.link for e in entries)


@pytest.mark.parametrize("party,title,ok", [
    ({"name": "Regal Cinemas, Inc."}, "REGAL CINEMAS, INC. v. NATIONAL LABOR RELATIONS BOARD", True),
    ({"name": "Regal Cinemas Incorporated"}, "Garza v. Regal Cinemas Inc", True),
    ({"name": "Regal"}, "Regalado v. Smith", False),
    ({"name": "X", "aliases": ["WMATA"]}, "Doe v. WMATA", True),
    ({"name": "AT&T"}, "Smith v. AT and T Mobility", True),
])
def test_party_matching(party, title, ok):
    assert watch.matches(party, title) is ok


def test_offline_check_finds_and_dedupes():
    first = watch.check(offline=True, watchlist=WL)
    assert first["offline"] and first["new"]
    assert {f["party"] for f in first["new"]} >= {"Regal Cinemas, Inc.", "Judicial Watch"}
    assert [f["urgency"] for f in first["new"]] == sorted((f["urgency"] for f in first["new"]),
                                                          key=["high", "medium", "low"].index)
    assert watch.check(offline=True, watchlist=WL)["new"] == []
    assert len(watch.history()) == len(first["new"])
    md = watch.digest_markdown(first)
    assert "not legal advice" in md and "REGAL CINEMAS" in md


def test_empty_watchlist_rejected():
    with pytest.raises(ValueError):
        watch.check(offline=True, watchlist={"parties": []})


def test_watchlist_roundtrip_and_court_validation():
    saved = watch.save_watchlist({"parties": ["Acme Corp", {"name": " "}], "courts": ["DCD"]})
    assert saved["parties"] == [{"name": "Acme Corp", "aliases": []}] and saved["courts"] == ["dcd"]
    with pytest.raises(ValueError):
        watch.save_watchlist({"parties": ["A"], "courts": ["evil.example.com/x"]})


def test_api_needs_token_offline():
    with pytest.raises(ValueError, match="token"):
        sources.fetch_courtlistener_api("Acme")


def test_only_read_only_get_requests():
    src = (Path(sources.__file__)).read_text()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg in ("data", "method"):
            raise AssertionError("sources.py must only issue GET requests")


@pytest.mark.skipif(os.environ.get("OFFLINE_ONLY") == "1", reason="live network test")
def test_live_courtlistener_feed():
    assert isinstance(sources.fetch_courtlistener_feed("Judicial Watch"), list)
