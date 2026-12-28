# Documentation Index

Primary context file for AI assistants working on the guardian-seven-best-shows-monitor codebase. Use this file to find which doc to read for any question — most answers are summarised here.

---

## How to Use

- **Start here.** The summaries below are often sufficient without opening any other file.
- **For code changes**, read `components.md` for the relevant module, then `data_models.md` if the JSON schema is involved.
- **For flow questions**, read `workflows.md`.
- **For debugging**, check `review_notes.md` for known gaps and gotchas.

---

## Project in One Paragraph

Python CLI tool that monitors Guardian show recommendation articles via the Guardian Content API. Runs as a cron job on Fridays. Fetches article listings + body HTML from the API, parses show titles using BeautifulSoup, saves to JSON, sends Discord webhook notifications, and optionally creates qBittorrent RSS download rules. Supports three article series types: `weekly` (7 shows/week), `annual_tv` (best TV of the year, December), `annual_film` (best films of the year, December — qBittorrent rules skipped for films).

**Key invariants:**
- `processed_articles.json` makes the run idempotent — an article is never processed twice
- Discord and qBittorrent are optional — missing config is logged, not fatal
- `GUARDIAN_API_KEY` is loaded by `scraper.py` directly via `os.getenv` — not through `Config`
- The article `series_type` field (`weekly`|`annual_tv`|`annual_film`) drives all downstream routing

---

## File Summaries

### [`codebase_info.md`](codebase_info.md)
**Consult for:** project structure, tech stack, directory layout, external service credentials.

Key facts: Python 3.14, venv at `./venv/`. Guardian Content API + discord-webhook + BeautifulSoup4. Two secrets in `.env`: `DISCORD_WEBHOOK_URL`, `GUARDIAN_API_KEY`. Test fixtures in `tests/fixtures/`: `sample_article.html` (synthetic), `guardian_article_realistic.html` (mirrors real Guardian markup including skip patterns).

---

### [`architecture.md`](architecture.md)
**Consult for:** how the system fits together, execution flow, series type routing diagram, design principles.

Key facts: single-shot execution (cron → run → exit). `GuardianMonitor` orchestrates four components. `series_type` determines Discord embed style and whether qBittorrent rules are created. API-first: article body HTML comes from the API's `show-fields=body`, no separate page fetch.

---

### [`components.md`](components.md)
**Consult for:** what each module does, class method signatures, routing logic, standalone utility scripts.

Key facts:
- `scraper.py` — `get_series_articles` loops over `config.guardian_series_urls`, one API call per tag. `series_type` derived from tag pattern. Four cascading parse strategies in `parse_show_recommendations`. `class_=` lambdas must return `bool` (not `bool | None`) due to BeautifulSoup 4.14 type stubs.
- `main.py` — `_send_discord_notifications` branches on `series_type`. `_manage_qbittorrent_rules` early-returns for `annual_film`. `_save_shows_data` short-circuits on first storage failure.
- `storage.py` — all JSON I/O goes through `_safe_load_json`/`_safe_write_json` with corruption recovery.
- `qbittorrent_rules.py` — requires close → backup → write → restart cycle. Rule template uses TV episode filter.
- `config.py` — singleton, loaded at import time. `series_urls` is comma-split, natively supports multiple URLs.

---

### [`interfaces.md`](interfaces.md)
**Consult for:** CLI flags, Guardian API parameters, Discord embed field details, internal function signatures.

Key facts: Guardian API uses `show-fields=headline,trailText,body` and `page-size=50`. Discord weekly embed caps at 7 shows; annual embed caps at 20. `GUARDIAN_API_KEY` read by scraper, not Config.

---

### [`data_models.md`](data_models.md)
**Consult for:** article dict shape, show dict shape, all three JSON file schemas, qBittorrent rule template, config.ini and .env schemas.

Key facts: `processed_articles.json` is a dict (not an array). `shows_history.json` is an array with no size limit. All JSON timestamps are ISO format. qBittorrent rule `episodeFilter: "1x1-;"` is why film articles skip rule creation.

---

### [`workflows.md`](workflows.md)
**Consult for:** step-by-step flows with diagrams — scheduled run, article parsing, qBittorrent update, adding a new year's series, manual run commands.

Key facts: adding a new annual series requires only uncommenting a URL in `config.ini`. Manual run: `python guardian_monitor.py`. Storage maintenance: `python app/storage_utils.py --stats`.

---

### [`dependencies.md`](dependencies.md)
**Consult for:** Python packages, stdlib modules, external service requirements, what's intentionally absent.

Key facts: 4 runtime packages (requests, beautifulsoup4, discord-webhook, python-dotenv). No ORM, no web framework, no database. Guardian API key is free. Venv must be built with the system Python — rebuilding with `python3 -m venv venv && venv/bin/pip install -r requirements.txt` is required if the Python version changes.

---

### [`review_notes.md`](review_notes.md)
**Consult for:** known gaps, inconsistencies, improvement recommendations.

Key items: `GUARDIAN_API_KEY` not in Config (silent failure); `close_qbittorrent`/`start_qbittorrent` subprocess methods have no pytest coverage; BeautifulSoup 4.14 requires `class_=` lambdas to return `bool`.
