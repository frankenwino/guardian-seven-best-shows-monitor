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

Python CLI tool that monitors Guardian show recommendation articles via the Guardian Content API. Runs as a cron job on Fridays. Fetches article listings + body HTML from the API, parses show titles using BeautifulSoup, saves to JSON, sends Discord webhook notifications, and optionally creates qBittorrent RSS download rules. Supports three article types: `weekly` (7 shows/week), `annual_tv` (best TV of the year, December), `annual_film` (best films of the year, December). All three types create qBittorrent rules — TV rules for `weekly`/`annual_tv`, film rules for `annual_film`.

**Key invariants:**
- `processed_articles.json` makes the run idempotent — an article is never processed twice
- Discord and qBittorrent are optional — missing config is logged, not fatal
- `GUARDIAN_API_KEY` is loaded by `scraper.py` directly via `os.getenv` — not through `Config`
- The article `series_type` field (`weekly`|`annual_tv`|`annual_film`) drives all downstream routing

---

## File Summaries

### [`codebase_info.md`](codebase_info.md)
**Consult for:** project structure, tech stack, directory layout, Python version, external service credentials.

Key facts: Python 3.14.4 (system Python at `/usr/bin/python3`; venv symlinks to it). mypy targets Python 3.10 as a minimum compatibility floor, not the runtime. Guardian Content API + discord-webhook + BeautifulSoup4. Two secrets in `.env`: `DISCORD_WEBHOOK_URL`, `GUARDIAN_API_KEY`. `specs/` contains four completed design specs (A–D: pytest, JSON validation, demo docs, mypy).

---

### [`architecture.md`](architecture.md)
**Consult for:** how the system fits together, execution flow, series type routing diagram, design principles.

Key facts: single-shot execution (cron → run → exit). `GuardianMonitor` orchestrates four components. `series_type` determines Discord embed style and qBittorrent rule template (TV vs film). API-first: article body HTML comes from the API's `show-fields=body`, no separate page fetch. `annual_film` articles create film rules — they do NOT skip qBittorrent.

---

### [`components.md`](components.md)
**Consult for:** what each module does, class method signatures, routing logic, standalone utility scripts.

Key facts:
- `scraper.py` — `get_series_articles` loops over `config.guardian_series_urls`, one API call per tag. `series_type` derived from tag pattern. Four cascading parse strategies in `parse_show_recommendations`. `class_=` lambdas must return `bool` (not `bool | None`) due to BeautifulSoup 4.14 type stubs.
- `main.py` — `_send_discord_notifications` branches on `series_type`. `_manage_qbittorrent_rules` uses `create_film_rule_template` for `annual_film`, `create_rule_template` for all others. `_save_shows_data` short-circuits on first storage failure.
- `storage.py` — all JSON I/O goes through `_safe_load_json`/`_safe_write_json` with corruption recovery.
- `qbittorrent_rules.py` — requires close → backup snapshot → write → restart cycle. Two rule templates: TV (AlexTV category, episodeFilter) and film (Films category, no episodeFilter, movie RSS feeds).
- `config.py` — singleton, lazily initialised at first import. `series_urls` is comma-split, natively supports multiple URLs.
- `guardian_monitor.py` only maps `run`, `test`, `status`, `config`, `help` — standalone utilities are run directly.

---

### [`interfaces.md`](interfaces.md)
**Consult for:** CLI flags, Guardian API parameters, Discord embed field details, internal function signatures.

Key facts: Guardian API uses `show-fields=headline,trailText,body` and `page-size=50`. Discord weekly embed caps at 7 shows; annual embed caps at 20. `GUARDIAN_API_KEY` read by scraper, not Config. Standalone utilities (`storage_utils.py`, `log_manager.py`, `qbittorrent_rules.py`) have their own CLI subcommand patterns and are invoked directly, not via `guardian_monitor.py`.

---

### [`data_models.md`](data_models.md)
**Consult for:** article dict shape, show dict shape, all three JSON file schemas, qBittorrent TV and film rule templates, config.ini and .env schemas.

Key facts: `processed_articles.json` is a dict (not an array). `shows_history.json` is an array with no size limit. All JSON timestamps are ISO format. TV rule uses `episodeFilter: "1x1-;"` and `AlexTV` category; film rule has no episode filter, uses `Films` category and movie RSS feeds. `DISCORD_BOT_TOKEN` is in `.env.example` but is not read by any application code.

---

### [`workflows.md`](workflows.md)
**Consult for:** step-by-step flows with diagrams — scheduled run, article parsing, qBittorrent update, adding a new year's series, manual run commands, storage maintenance commands.

Key facts: adding a new annual series requires only uncommenting a URL in `config.ini`. Manual run: `python guardian_monitor.py`. Storage maintenance uses subcommand pattern: `python -m app.storage_utils stats`.

---

### [`dependencies.md`](dependencies.md)
**Consult for:** Python packages with versions, stdlib modules, external service requirements, mypy configuration notes.

Key facts: 4 runtime packages (requests 2.34.2, beautifulsoup4 4.14.3, discord-webhook 1.4.1, python-dotenv 1.2.2). No ORM, no web framework, no database. Guardian API key is free. mypy targets Python 3.10 but runtime is Python 3.14.4. Venv must be rebuilt if the system Python changes.

---

### [`review_notes.md`](review_notes.md)
**Consult for:** known gaps, documentation corrections made in this regeneration, improvement recommendations.

Key items: `GUARDIAN_API_KEY` not in Config (silent failure); `close_qbittorrent`/`start_qbittorrent` subprocess methods have no pytest coverage; `annual_film` articles DO create qBittorrent rules (film template); BeautifulSoup 4.14 requires `class_=` lambdas to return `bool`; `DISCORD_BOT_TOKEN` in `.env.example` is unused.
