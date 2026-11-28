"""CLI: `python -m docketsentinel serve | check [--offline] | watch "Party Name" --court dcd | probe-courts`."""
from __future__ import annotations

import argparse
import sys

from . import sources, watch


def main(argv=None):
    ap = argparse.ArgumentParser(prog="docketsentinel")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    c = sub.add_parser("check", help="poll sources, print new filings for watched parties as Markdown")
    c.add_argument("--offline", action="store_true", help="use the bundled real feed snapshots instead of the network")
    c.add_argument("--html", help="also write an HTML digest to this path")
    w = sub.add_parser("watch", help="add parties/courts to the watchlist")
    w.add_argument("party", nargs="*")
    w.add_argument("--court", action="append", default=[], help="CM/ECF court id, e.g. dcd, mdb, flsd")
    w.add_argument("--alias", action="append", default=[], help="alias for the (single) party given")
    p = sub.add_parser("probe-courts", help="check which court RSS feeds respond")
    p.add_argument("courts", nargs="*", default=["dcd", "mdd", "mdb", "vaed", "vawd", "flsd", "deb", "nysd", "cand"])
    a = ap.parse_args(argv)
    if a.cmd in (None, "serve"):
        from .server import build_app
        from .webcore import serve
        serve(build_app(), "Docket Sentinel", 8736, open_browser=not getattr(a, "no_browser", False),
              port=getattr(a, "port", None))
        return 0
    if a.cmd == "watch":
        wl = watch.load_watchlist()
        for name in a.party:
            wl["parties"].append({"name": name, "aliases": a.alias if len(a.party) == 1 else []})
        wl["courts"] = sorted(set(wl["courts"]) | {x.lower() for x in a.court})
        wl = watch.save_watchlist(wl)
        print("Watching:", ", ".join(p["name"] for p in wl["parties"]) or "(no parties)")
        print("Courts:", ", ".join(wl["courts"]))
        return 0
    if a.cmd == "probe-courts":
        for court in a.courts:
            try:
                n = len(sources.fetch_pacer_rss(court, 20))
                print(f"{court:6} OK   {n} entries" if n else f"{court:6} EMPTY (feed on but no entries, or RSS disabled)")
            except Exception as exc:
                print(f"{court:6} FAIL {exc}")
        return 0
    res = watch.check(offline=a.offline)
    print(watch.digest_markdown(res))
    print(f"\n(scanned {res['scanned']} entries from: {', '.join(res['polled'])})")
    if a.html:
        with open(a.html, "w") as f:
            f.write(f"<!doctype html><meta charset=utf-8><title>Docket digest</title>{watch.digest_html(res)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
