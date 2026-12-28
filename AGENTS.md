# AGENTS.md

<!-- metadata:type=agent-guide, updated=2025-01-14 -->

## Project Overview

Python CLI tool that monitors The Guardian's show recommendation series. Runs as a single-shot cron job on Fridays. Fetches articles via the Guardian Content API, parses show titles from body HTML, persists to JSON, sends Discord webhook notifications, and creates qBittorrent RSS download rules.

## Directory Map

```
guardian_monitor.py          → CLI entry point (maps commands to app/main.py)
app/                         → Python package (imported as `app.*`)
├── main.py                  → GuardianMonitor orchestrator (core workflow)
├── config.py                → Config singleton (loads config.ini + .env)
├── scraper.py               → GuardianScraper (Guardian Content API + HTML parsing)
├── storage.py               → ShowDataStorage (JSON file persistence)
├── discord_bot.py           → GuardianDiscordBot (webhook notifications)
├── qbittorrent_rules.py     → QBittorrentRulesManager (also standalone CLI)
├── log_manager.py           → LogManager (log rotation, standalone CLI)
├── storage_utils.py         → Storage CLI utility (stats, search, cleanup)
├── manual_integration_test.py → Integration test (uses main() pattern, not pytest)
└── test_discord_sample.py   → Discord notification test
demo_restart.py              → Manual demo of qBittorrent close/restart handling
test_qbt_restart.py          → Manual qBittorrent restart test (not pytest)
pyproject.toml               → pytest + mypy configuration
requirements.txt             → Runtime and dev dependencies
config.ini                   → App settings (URLs, timeouts, logging)
config.ini.example           → Template for config.ini
.env / .env.example          → Secrets (DISCORD_WEBHOOK_URL, GUARDIAN_API_KEY)
download_rules.json          → Sample/reference qBittorrent RSS rules file
cron-setup.md, cron-example.txt → Scheduling docs and sample crontab
DISCORD_SETUP.md             → Discord webhook setup guide
data/                        → JSON persistence (git-ignored)
logs/                        → Timestamped log files (git-ignored, only when log_to_file=true)
tests/                       → Pytest unit tests
├── fixtures/
│   ├── sample_article.html              → Synthetic Guardian article fixture
│   └── guardian_article_realistic.html  → Realistic Guardian markup (includes skip patterns)
├── test_scraper.py          → Tag helpers, API fetching, date/platform extraction
├── test_parsing.py          → parse_show_recommendations with realistic HTML
├── test_orchestration.py    → check_for_new_shows + _save_shows_data flows
├── test_main.py             → Discord routing + qBt series_type branching
├── test_discord_bot.py      → Embed content and routing
├── test_storage.py          → JSON persistence and corruption recovery
├── test_qbittorrent_rules.py → Rule template, title cleaning, load/save/backup
└── test_integration.py      → Network tests (marked 'integration', skipped by default)
specs/                       → Completed feature specifications (A–D)
```

## Architecture

```mermaid
graph LR
    CLI[guardian_monitor.py] --> M[GuardianMonitor]
    M --> S[GuardianScraper]
    M --> ST[ShowDataStorage]
    M --> D[GuardianDiscordBot]
    M --> Q[QBittorrentRulesManager]
```

**Flow**: Fetch Guardian API → Check if new → Save to JSON → Notify Discord → Create qBittorrent rules

**Key patterns**:
- Orchestrator in `app/main.py` coordinates all components
- Config singleton (`from .config import config`) used everywhere
- Graceful degradation: Discord and qBittorrent are optional
- Idempotent: `processed_articles.json` prevents duplicate processing
- Cascading scraper: tries 4 parsing strategies because Guardian article format varies
- Article dicts carry `series_tag` (e.g. `tv-and-radio/series/2025-in-tv`) and `series_type` (`weekly` | `annual_tv` | `annual_film`) — routing in `main.py` and Discord branching depend on these

## Configuration

| Source | Contains | Tracked in Git |
|--------|----------|----------------|
| `config.ini` | URLs, timeouts, log settings, data path, HTTP settings | Yes |
| `.env` | `DISCORD_WEBHOOK_URL`, `GUARDIAN_API_KEY` | No (`.env.example` tracked) |

Config is loaded once at module import time via the global `config` instance in `app/config.py`. **Exception:** `GUARDIAN_API_KEY` is read directly by `app/scraper.py` via `os.getenv` — it is not part of the `Config` class and is not validated at startup. A missing key fails silently until the first API call.

## Data Files (in `data/`)

| File | Purpose | Retention |
|------|---------|-----------|
| `shows_history.json` | Complete archive of all shows | Indefinite |
| `processed_articles.json` | Deduplication registry | Auto-capped at 100 |
| `last_checked.json` | Last processed article reference | Single entry |

## Notable Implementation Details

- **Article discovery uses the Guardian Content API**: `get_series_articles` calls `https://content.guardianapis.com/search` with `show-fields=body` to get article listings and body HTML in one request. No HTML scraping of the series index page.
- **Cascading body parser**: `parse_show_recommendations` tries h2 headings → numbered h2/h3 → bold numbered text → body text scan. The body HTML comes from the API response — no second HTTP request.
- **BeautifulSoup 4.14 type constraint**: `class_=` callable arguments passed to `.find()` must return `bool`, not `bool | None`. Use `bool(x and ...)` pattern. Violating this causes a mypy error.
- **Multi-series**: `series_urls` in `config.ini` is a comma-separated list. Each URL is converted to a Guardian Content API tag. `series_type` is derived automatically: `weekly` (default), `annual_tv` (tag matches `\d{4}-in-tv` or `best-tv-of-\d{4}`), `annual_film` (tag starts with `film/`). Article dicts include `series_tag` and `series_type` keys — downstream code routes on these.
- **Annual roundups**: same cron job handles weekly and annual articles. Annual roundup articles published in December are picked up on the next Friday run. Add new year series URLs to `config.ini` when The Guardian publishes them (commented-out placeholders are already there for 2026).
- **Discord routing**: `_send_discord_notifications` in `main.py` calls `send_annual_roundup_alert` for `annual_tv`/`annual_film`, `send_new_shows_alert` for `weekly`.
- **qBittorrent rules**: created for all series types. `weekly` and `annual_tv` use `create_rule_template` (TV episode rules, AlexTV category). `annual_film` uses `create_film_rule_template` (film rules, Films category, no episode filter, movie RSS feeds). Requires closing the qBittorrent process to write its config file — handles close → backup snapshot → write → restart with rollback on failure.
- **`_save_shows_data` short-circuits**: if `save_shows_data`, `add_processed_article`, or `update_last_checked_article` returns `False`, the method returns immediately — subsequent storage calls and Discord notification are skipped for that article.
- **Package imports**: `app/` is a real package; modules use relative imports (`from .config import config`) and `guardian_monitor.py` does `from app.main import main`. The standalone CLIs (`app/storage_utils.py`, `app/log_manager.py`) use relative imports too and are run as `python -m app.storage_utils` / `python -m app.log_manager`.
- **CLI commands**: `guardian_monitor.py` maps `run`, `test`, `status`, `config`, `help` only. It does not proxy to `storage_utils` or `qbittorrent_rules` — those are invoked directly.
- **Scheduling**: Designed for Friday-only cron execution (Guardian publishes Fridays 08:00 CET). Recommended: `30 8 * * 5` and `0 10 * * 5`.
- **Logging**: Log files are timestamped (`app/config.py`), but file logging is off by default (`log_to_file = false`), so `logs/` is normally empty.
- **Storage safety**: JSON writes use corruption recovery (safe load with fallback to defaults) and backup-on-write.
- **Python version**: Runtime is Python 3.14.4 (system Python at `/usr/bin/python3`; venv symlinks to it). mypy targets Python 3.10 as a minimum compatibility floor. If the system Python version changes, delete and rebuild the venv.
- **Backup snapshots**: `backup_rules()` creates a timestamped directory in `~/.config/qBittorrent/rss/backups/` containing gzip-compressed copies of `download_rules.json`, `feeds.json`, and `categories.json`. Returns a `Path` to the snapshot directory. Auto-cleaned to keep 10 most recent.

## Testing

- **pytest** (`tests/`): Unit tests for scraper, storage, discord_bot, main orchestration, parsing, qBittorrent rules, and orchestration flows. Integration tests require network. Config in `pyproject.toml` (`testpaths = ["tests"]`, `integration` marker). Run with `-m "not integration"` to skip network tests.
- **`test_parsing.py`**: Tests `parse_show_recommendations` against `guardian_article_realistic.html` — covers pick-of-the-week detection, skip patterns (Privacy notice, Related:), platform extraction, description assembly, and body_html vs fetch_page routing.
- **`test_orchestration.py`**: Tests `check_for_new_shows` happy path, deduplication skip, no-shows skip, annual_film qBt handling, and all three `_save_shows_data` failure modes.
- **`test_qbittorrent_rules.py`**: Tests rule template, film rule template, title cleaning, load/save/backup operations.
- **Manual test scripts** (`app/manual_integration_test.py`, `app/test_discord_sample.py`, `demo_restart.py`, `test_qbt_restart.py`): Use `if __name__ == "__main__"` pattern
- **mypy**: Configured in `pyproject.toml` targeting Python 3.10
- **Gap**: `close_qbittorrent` / `start_qbittorrent` subprocess methods have no pytest coverage

## Detailed Documentation

For deeper information, see `.agents/summary/`:
- `index.md` — Navigation guide and cross-references
- `codebase_info.md` — Project identity, tech stack, entry points
- `architecture.md` — Full system diagrams and design patterns
- `components.md` — Class diagrams and method signatures
- `interfaces.md` — All CLI commands and external integrations
- `data_models.md` — JSON schemas and data structures
- `workflows.md` — Flowcharts for all processes
- `dependencies.md` — Package list and dependency graph
- `review_notes.md` — Documentation gaps and debugging pointers

## Custom Instructions
<!-- This section is for human and agent-maintained operational knowledge.
     Add repo-specific conventions, gotchas, and workflow rules here.
     This section is preserved exactly as-is when re-running codebase-summary. -->

