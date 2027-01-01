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
- `GUARDIAN_API_KEY` is owned by `Config` (loaded with `.env`, warned about at startup, reported in the summary); `GuardianMonitor` hands it to `GuardianScraper(api_key=...)`, which keeps an `os.getenv` fallback for standalone/test use
- The article `series_type` field (`weekly`|`annual_tv`|`annual_film`) drives all downstream routing
- In qBittorrent rules, raw Guardian titles appear only as rule keys; every rule field uses `clean_title_for_search` output (apostrophes glued, other punctuation → space, hyphens preserved)

---

## File Summaries

### [`codebase_info.md`](codebase_info.md)
**Consult for:** project structure, tech stack, directory layout, Python version, config file split.

Key facts: Python 3.14.4 (system Python at `/usr/bin/python3`; venv symlinks to it). mypy targets Python 3.10 as a minimum compatibility floor, not the runtime. Guardian Content API + discord-webhook + BeautifulSoup4. Two secrets in `.env`, both owned by `Config`: `DISCORD_WEBHOOK_URL` and `GUARDIAN_API_KEY` (validated with a startup warning, reported as `guardian_api_configured` in the summary). `.github/skills/guardian-monitor/` holds a repo-local agent skill pointing at AGENTS.md and this summary. Tracked `config.ini` sets `log_to_file = true` while `config.ini.example` ships `false`. `specs/` contains four completed design specs (A–D).

---

### [`architecture.md`](architecture.md)
**Consult for:** how the system fits together, execution flow, series type routing diagram, design principles.

Key facts: single-shot execution (cron → run → exit). `GuardianMonitor` orchestrates four components. `series_type` determines Discord embed style and qBittorrent rule template (TV vs film). API-first: article body HTML comes from the API's `show-fields=body`, no separate page fetch. `annual_film` articles create film rules — they do NOT skip qBittorrent. Maintenance scripts (`clean_rule_punctuation.py`, storage/log CLIs) sit outside the runtime flow and touch the rules file only under the close → backup → write → restart discipline.

---

### [`components.md`](components.md)
**Consult for:** what each module does, class method signatures, routing logic, standalone utility scripts.

Key facts:
- `scraper.py` — `get_series_articles` loops over `config.guardian_series_urls`, one API call per tag. `series_type` derived from tag pattern. Four cascading parse strategies in `parse_show_recommendations`. Parsed titles are raw Guardian text (kept verbatim for rule keys). `class_=` lambdas must return `bool` (not `bool | None`) due to BeautifulSoup 4.14 type stubs.
- `main.py` — `_send_discord_notifications` branches on `series_type`. `_manage_qbittorrent_rules` uses `create_film_rule_template` for `annual_film`, `create_rule_template` for all others; rules are stored under `new_rules[title]` with only the key carrying raw punctuation. `_save_shows_data` short-circuits on first storage failure.
- `storage.py` — all JSON I/O goes through `_safe_load_json`/`_safe_write_json` with corruption recovery.
- `qbittorrent_rules.py` — requires close → backup snapshot → write → restart cycle. Two rule templates: TV (AlexTV category, episodeFilter, tags `[<clean title>]`) and film (Films category, no episodeFilter, tags `[Guardian Annual Film]`). `clean_title_for_search` implements the punctuation containment policy.
- `config.py` — singleton, lazily initialised at first import. `series_urls` is comma-split, natively supports multiple URLs.
- `clean_rule_punctuation.py` — root-level one-off cleanup CLI (dry-run default); fixes savePath/save_path/tags and legacy `<key> 1080[ 265]` mustContain values, preserving hand-set category bases and hand-crafted matching variants.
- `guardian_monitor.py` only maps `run`, `test`, `status`, `config`, `help` — standalone utilities are run directly.

---

### [`interfaces.md`](interfaces.md)
**Consult for:** CLI flags (entry point plus every standalone utility), Guardian API parameters, Discord embed field details, rules-file write discipline, internal function signatures.

Key facts: Guardian API uses `show-fields=headline,trailText,body` and `page-size=50`. Discord weekly embed caps at 7 shows; annual embeds cap at 20; error and test embeds have their own colours/footers. `GUARDIAN_API_KEY` is loaded and validated by `Config`; `GuardianScraper` receives it via its `api_key` parameter, falling back to `os.getenv` when constructed without Config (tests, standalone runs). `clean_rule_punctuation.py` exposes `--apply` and `--auto-qbt` on top of the dry-run default. `assignedCategory` values must match keys in `~/.config/qBittorrent/categories.json`.

---

### [`data_models.md`](data_models.md)
**Consult for:** article dict shape, show dict shape, all three JSON file schemas, qBittorrent TV and film rule templates, config.ini and .env schemas.

Key facts: `processed_articles.json` is a dict (not an array). `shows_history.json` is an array with no size limit. All JSON timestamps are ISO format. TV rules use `episodeFilter: "1x1-;"`, the `AlexTV` category, tags `[<clean title>]`, and three live TV feeds; film rules have no episode filter, use the `Films` category, tags `[Guardian Annual Film]`, and two film feeds (predb feeds were removed as deprecated). Path/tag/mustContain values all use the cleaned title — punctuation lives only in the rule key. Both `.env` secrets are owned by `Config`; `GUARDIAN_API_KEY` is validated at startup and passed to the scraper as `api_key`. `DISCORD_BOT_TOKEN` is in `.env.example` but is not read by any application code.

---

### [`workflows.md`](workflows.md)
**Consult for:** step-by-step flows with diagrams — scheduled run, article parsing, qBittorrent update, rule-field cleanup, adding a new year's series, manual run commands, storage and log maintenance commands.

Key facts: adding a new annual series requires only uncommenting a URL in `config.ini`. Manual run: `python guardian_monitor.py`. Storage maintenance uses the subcommand pattern: `python -m app.storage_utils stats`. The cleanup workflow prints a dry-run diff first and only writes with `--apply` (plus `--auto-qbt` to manage the qBittorrent process around the write).

---

### [`dependencies.md`](dependencies.md)
**Consult for:** Python packages with versions, stdlib modules, external service requirements, RSS feed references, mypy configuration notes.

Key facts: 4 runtime packages (requests 2.34.2, beautifulsoup4 4.14.3, discord-webhook 1.4.1, python-dotenv 1.2.2). No ORM, no web framework, no database. Guardian API key is free. mypy targets Python 3.10 but runtime is Python 3.14.4. Venv must be rebuilt if the system Python changes. TV/film rule templates reference specific live RSS feeds — the deprecated predb.me feeds are gone.

---

### [`review_notes.md`](review_notes.md)
**Consult for:** known gaps, documentation corrections made across regenerations, improvement recommendations.

Key items: subprocess methods (`close_qbittorrent`/`start_qbittorrent`), `create_missing_rules`, `analyze_shows`, and all of `clean_rule_punctuation.py` lack pytest coverage; four pre-existing mypy errors linger in `app/scraper.py` and `app/main.py`; `annual_film` articles DO create qBittorrent rules (film template); BeautifulSoup 4.14 requires `class_=` lambdas to return `bool`; `DISCORD_BOT_TOKEN` in `.env.example` is unused; rule categories are assumed to already exist in `categories.json`.
