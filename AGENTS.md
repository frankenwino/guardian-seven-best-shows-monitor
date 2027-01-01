# AGENTS.md

<!-- metadata:type=agent-guide, updated=2027-01-01 -->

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
clean_rule_punctuation.py    → One-off qBittorrent rule-field cleanup CLI (dry-run default)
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
logs/                        → Timestamped log files (git-ignored; written when log_to_file=true)
tests/                       → Pytest unit tests
├── fixtures/
│   ├── sample_article.html              → Synthetic Guardian article fixture
│   └── guardian_article_realistic.html  → Realistic Guardian markup (includes skip patterns)
├── test_scraper.py          → Tag helpers, API fetching, date/platform extraction
├── test_parsing.py          → parse_show_recommendations with realistic HTML
├── test_orchestration.py    → check_for_new_shows + _save_shows_data flows
├── test_main.py             → Discord routing + qBt series_type branching
├── test_config.py           → Config secret loading + startup validation warnings
├── test_discord_bot.py      → Embed content and routing
├── test_storage.py          → JSON persistence and corruption recovery
├── test_qbittorrent_rules.py → Rule templates, title cleaning, load/save/backup
└── test_integration.py      → Network tests (marked 'integration', skipped by default)
specs/                       → Completed feature specifications (A–D)
.github/skills/guardian-monitor/ → Repo-local agent skill pointing at this file and .agents/summary/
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

Config is loaded once at module import time via the global `config` instance in `app/config.py`. Both `.env` secrets are owned by `Config`: `GUARDIAN_API_KEY` is loaded alongside `DISCORD_WEBHOOK_URL`, validated with a startup warning when missing (a missing key previously failed silently until the first API call), exposed via `is_guardian_api_configured()`, and reported as `guardian_api_configured` in `get_summary()`/`__str__`. `GuardianMonitor` passes `config.guardian_api_key` into `GuardianScraper(api_key=...)`; the scraper keeps an `os.getenv("GUARDIAN_API_KEY")` fallback so standalone and test construction without Config still resolves the key. The tracked `config.ini` sets `log_to_file = true` while `config.ini.example` ships `false`.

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
- **qBittorrent rules**: created for all series types. `weekly` and `annual_tv` use `create_rule_template` (TV episode rules, `AlexTV` category, tags `[<clean title>]`, EZTV/myrss/torrentfunk-television feeds). `annual_film` uses `create_film_rule_template` (film rules, `Films` category, no episode filter, tags `[Guardian Annual Film]`, torrentfunk-movies/YTS feeds). The predb.me feeds once referenced by both templates were removed as deprecated.
- **Punctuation containment in rules**: a rule's main key keeps the raw Guardian title (`"Dad’s House"`); every field inside the rule uses the `clean_title_for_search` output — apostrophes deleted so possessives glue (`Dads House`, matching scene naming), other punctuation replaced by a space (`Dexter Resurrection`), hyphens preserved (`X-Men`). This applies to `mustContain`, `savePath`, `torrentParams.save_path`, and tags. `clean_rule_punctuation.py` retro-applies the policy to legacy rules: dry-run default, path fixes replace only a trailing segment equal to the rule key (hand-set category bases survive), and `mustContain` is rewritten only when it exactly equals `<key> 1080` or `<key> 1080 265` so hand-crafted pipe/regex variants are preserved.
- **Rules-file write discipline**: qBittorrent rewrites `~/.config/qBittorrent/rss/download_rules.json` on exit, so every writer closes qBittorrent first and follows close → backup snapshot (gzip copies of rules/feeds/categories under `rss/backups/`, keeping the 10 most recent) → write → restart, with restart attempted from the `except` block on failure.
- **`_save_shows_data` short-circuits**: if `save_shows_data`, `add_processed_article`, or `update_last_checked_article` returns `False`, the method returns immediately — subsequent storage calls and Discord notification are skipped for that article.
- **Package imports**: `app/` is a real package; modules use relative imports (`from .config import config`) and `guardian_monitor.py` does `from app.main import main`. The standalone CLIs (`app/storage_utils.py`, `app/log_manager.py`) use relative imports too and are run as `python -m app.storage_utils` / `python -m app.log_manager`. `clean_rule_punctuation.py` imports `app.qbittorrent_rules`, so run it from the repo root.
- **CLI commands**: `guardian_monitor.py` maps `run`, `test`, `status`, `config`, `help` only. It does not proxy to `storage_utils`, `qbittorrent_rules`, or the cleanup script — those are invoked directly.
- **Scheduling**: Designed for Friday-only cron execution (Guardian publishes Fridays 08:00 CET). Recommended: `30 8 * * 5` and `0 10 * * 5`.
- **Logging**: Log files are timestamped (`app/config.py`) and pruned to the 100 most recent; the tracked `config.ini` enables file logging, so `logs/` fills up in this checkout (the example config keeps it off).
- **Storage safety**: JSON writes use corruption recovery (safe load with fallback to defaults) and backup-on-write.
- **Python version**: Runtime is Python 3.14.4 (system Python at `/usr/bin/python3`; venv symlinks to it). mypy targets Python 3.10 as a minimum compatibility floor. If the system Python version changes, delete and rebuild the venv.

## Testing

- **pytest** (`tests/`): Unit tests for scraper, storage, discord_bot, main orchestration, parsing, config secrets, qBittorrent rules, and orchestration flows. Integration tests require network. Config in `pyproject.toml` (`testpaths = ["tests"]`, `integration` marker). Run with `-m "not integration"` to skip network tests.
- **`test_parsing.py`**: Tests `parse_show_recommendations` against `guardian_article_realistic.html` — covers pick-of-the-week detection, skip patterns (Privacy notice, Related:), platform extraction, description assembly, and body_html vs fetch_page routing.
- **`test_config.py`**: Tests Config secret handling — Guardian API key loading from `.env`, the startup warning when it is absent, and its presence in the summary/`__str__` output.
- **`test_scraper.py`**: Covers tag helpers, API fetching (including explicit-over-environment API key precedence), date/platform extraction, and show parsing against fixtures.
- **`test_orchestration.py`**: Tests `check_for_new_shows` happy path, deduplication skip, no-shows skip, annual_film qBt handling, and all three `_save_shows_data` failure modes.
- **`test_qbittorrent_rules.py`**: Tests both rule templates (including cleaned-title save paths, tags, and hyphen preservation), title cleaning (apostrophe gluing, ampersand/colon spacing), and load/save/backup operations.
- **Manual test scripts** (`app/manual_integration_test.py`, `app/test_discord_sample.py`, `demo_restart.py`, `test_qbt_restart.py`): Use `if __name__ == "__main__"` pattern.
- **mypy**: Configured in `pyproject.toml` targeting Python 3.10. Four pre-existing errors remain at HEAD in `app/scraper.py` (API `params` dict typing; `BeautifulSoup | None` assignment) and `app/main.py` (pending-rules tuple typing) — see `.agents/summary/review_notes.md`.
- **Gap**: `close_qbittorrent` / `start_qbittorrent` subprocess methods, `create_missing_rules`, `analyze_shows`, and everything in `clean_rule_punctuation.py` have no pytest coverage.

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


