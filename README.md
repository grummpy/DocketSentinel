# Docket Sentinel

![icon](assets/icon.png)

Watch **federal court dockets** for the parties you care about and get each **new filing explained in plain English**, sorted by urgency, with a link to the court record.

## Quick start

You need Python 3.10 or newer ([python.org](https://www.python.org/downloads/)).

1. Download this repo (green **Code** button > **Download ZIP**, then unzip) or `git clone` it.
2. Double-click the launcher:
   - **Mac:** `Launch Docket Sentinel.command`. The first time, right-click it and choose **Open** (macOS blocks unsigned scripts on a plain double-click). If it won't run, open Terminal in the folder and run `chmod +x "Launch Docket Sentinel.command"`.
   - **Windows:** `Launch Docket Sentinel.bat`
   - **Linux:** `./launch.sh` (or install `docketsentinel.desktop` in `~/.local/share/applications`)
3. The first run creates a private `.venv` (no third-party packages needed). Your browser opens the app at `http://127.0.0.1:8736` (the next free port if that one is busy). It only listens on your own computer.

Command line instead: `python -m docketsentinel serve` (add `--port N` or `--no-browser`).

The icon is in `assets/` (`icon.png`, `icon-1024.png`, `icon.icns` for Mac, `icon.ico` for Windows, `icon.svg`); rebuild it with `python scripts/make_icon.py` (needs Pillow).

## How it works

1. Add party names (with aliases, for example *Washington Metropolitan Area Transit Authority | WMATA*) and the court RSS feeds to poll.
2. Press **Check now** (or run `python -m docketsentinel check`). It pulls:
   - each court's public CM/ECF RSS feed (`https://ecf.<court>.uscourts.gov/cgi-bin/rss_outside.pl`)
   - CourtListener's keyless search feed for each party, which covers federal courts nationwide
   - optionally the CourtListener REST API (needs a free token, see below)
3. Party names are matched on whole words with punctuation and "Inc./Incorporated, Corp./Corporation" normalised, so *Regal* doesn't match *Regalado*.
4. New filings are stored in a local SQLite file (`local-data/`, git-ignored), so each filing is reported once.
5. About 35 rules turn the entry type into plain English with an urgency level (for example, "Summons Returned Executed" explains the FRCP 12(a) 21-day / 60-day response clock). Download the digest as Markdown, or `check --html digest.html`.

Other commands: `python -m docketsentinel watch "Acme Corp" --court dcd`, `python -m docketsentinel probe-courts`, `python -m docketsentinel check --offline`.

## Real data, offline mode and keys

- **Offline demo:** `samples/real-feeds-2026-11-28/` holds real public feed snapshots captured 2026-11-28: D.D.C. and D. Md. Bankruptcy court RSS and a CourtListener feed. They were trimmed to cases whose parties are organisations or government agencies. Try parties *Regal Cinemas*, *Judicial Watch* or *WMATA*.
- **Live mode** needs no key. Validated 2026-11-28: dcd, mdb, flsd, deb and vawd serve RSS; mdd and nyed return empty feeds; nysd, cand, paed, njd and vaed don't publish one (404). Court servers sometimes return a temporary 404, so requests are retried twice.
- **CourtListener API (optional):** a free token from courtlistener.com adds full docket-entry descriptions. Put it in `config.local.json` as `courtlistener_token` (copy `config.example.json`) or set `COURTLISTENER_TOKEN`. Without a token the API is skipped with a clear message, and the keyless feed still works.
- **Not covered:** state trial courts (for example Maryland Judiciary Case Search) have no public API and their terms bar automated access, so they're left out on purpose. PACER documents behind the paywall aren't downloaded; links go to the public docket page.

## Privacy and limits

The app only reads public feeds (GET requests; a test enforces this) and keeps your watchlist on your computer. Court RSS feeds show only recent entries and only the entry types each court chooses to publish, so check regularly (for example with a daily scheduled `check`). Summaries explain the entry type, not the filing's contents, and are not legal advice.

## Tests

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest ruff
ruff check . && pytest -q            # 24 tests
OFFLINE_ONLY=1 pytest -q             # skips anything that touches the network  (the live CourtListener test is skipped)
```

GitHub Actions runs ruff and the offline tests on every push.

The Mac `.command` launcher was written and checked for syntax but was not run on a real Mac; the Linux launcher was run end to end.

## License

MIT. Docket data comes from the federal courts and CourtListener (Free Law Project).
