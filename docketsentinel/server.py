"""HTTP API + UI for Docket Sentinel."""
from __future__ import annotations

from pathlib import Path

from . import __version__, sources, watch
from .webcore import App, Response

STATIC = Path(__file__).parent / "static"
LAST: dict = {}


def build_app() -> App:
    app = App(STATIC)

    @app.route("GET", "/api/health")
    def health(query, body):
        return {"ok": True, "app": "Docket Sentinel", "version": __version__,
                "courtlistener_token_configured": bool(sources.courtlistener_token())}

    @app.route("GET", "/api/watchlist")
    def get_wl(query, body):
        return watch.load_watchlist()

    @app.route("POST", "/api/watchlist")
    def set_wl(query, body):
        return watch.save_watchlist(body)

    @app.route("POST", "/api/check")
    def check(query, body):
        res = watch.check(offline=bool(body.get("offline")))
        LAST.clear()
        LAST.update(res)
        return res

    @app.route("GET", "/api/history")
    def hist(query, body):
        return {"items": watch.history()}

    @app.route("GET", "/api/digest.md")
    def digest(query, body):
        if not LAST:
            raise ValueError("Run a check first.")
        return Response(watch.digest_markdown(LAST), 200, "text/markdown; charset=utf-8")

    return app
