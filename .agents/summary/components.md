# Components

## Component Map

```mermaid
classDiagram
    class GuardianMonitor {
        +check_for_new_shows() bool
        +run() bool
        +get_status() dict
        +test_components() bool
        -_save_shows_data(article, shows) bool
        -_send_discord_notifications(article, shows) bool
        -_manage_qbittorrent_rules(shows, series_type) None
    }
    class GuardianScraper {
        +get_series_articles() list
        +parse_show_recommendations(url, body_html) list
        +fetch_page(url) BeautifulSoup
        -_series_url_to_tag(url) str
        -_series_type_from_tag(tag) str
        -_fetch_articles_for_tag(tag, series_type, api_key) list
        -_extract_platform(text) str
        -_extract_date_from_url(url) str
    }
    class ShowDataStorage {
        +is_article_processed(url) bool
        +add_processed_article(...) bool
        +save_shows_data(...) bool
        +update_last_checked_article(...) bool
        +get_shows_history(limit) list
        +search_shows(query) list
        +get_storage_stats() dict
        -_safe_load_json(path, default) Any
        -_safe_write_json(path, data) bool
    }
    class GuardianDiscordBot {
        +send_new_shows_alert(...) bool
        +send_annual_roundup_alert(..., series_type) bool
        +send_error_notification(...) bool
        +send_test_message() bool
    }
    class QBittorrentRulesManager {
        +load_rules() dict
        +save_rules(rules) None
        +check_existing_rules(title, rules) list
        +create_rule_template(title, platform) dict
        +create_film_rule_template(title, tag) dict
        +clean_title_for_search(title) str
        +backup_rules() Path
        +is_qbittorrent_running() bool
        +close_qbittorrent() bool
        +start_qbittorrent() bool
        +analyze_shows() None
        +create_missing_rules(dry_run, auto_manage_qbt) None
    }
    class Config {
        +guardian_series_urls list
        +discord_webhook_url str
        +request_timeout int
        +setup_logging() None
        +is_discord_configured() bool
        +get_data_directory_path() Path
        +get_summary() dict
    }

    GuardianMonitor --> GuardianScraper
    GuardianMonitor --> ShowDataStorage
    GuardianMonitor --> GuardianDiscordBot
    GuardianMonitor --> QBittorrentRulesManager
    GuardianMonitor --> Config
```

---

## `guardian_monitor.py` — CLI Entry Point

Thin wrapper that maps command-line arguments to `app/main.py`. Does `from app.main import main` and delegates by rewriting `sys.argv`. Supported commands: `run` (default), `test`, `status`, `config`, `help`.

The standalone CLIs in `app/qbittorrent_rules.py`, `app/storage_utils.py`, and `app/log_manager.py` are invoked directly — not via `guardian_monitor.py`.

---

## `app/main.py` — Orchestrator

`GuardianMonitor.__init__` initialises all four components from the `config` singleton. `check_for_new_shows` is the main workflow method — it loops over all unprocessed articles and coordinates scraping, storage, Discord, and qBittorrent.

**Key routing in `_send_discord_notifications`:**
```python
series_type = article.get('series_type', 'weekly')
if series_type in ('annual_tv', 'annual_film'):
    discord_bot.send_annual_roundup_alert(..., series_type)
else:
    discord_bot.send_new_shows_alert(...)
```

**qBittorrent rule type in `_manage_qbittorrent_rules`:**
```python
if series_type == 'annual_film':
    # Creates film rules (create_film_rule_template) for all titles
    shows_needing_rules.append((show, 'film', 'Guardian Annual Film'))
elif series_type == 'annual_tv':
    shows_needing_rules.append((show, 'tv', None))
else:  # weekly
    shows_needing_rules.append((show, 'tv', None))
```

**`_save_shows_data` short-circuits:** if any of `save_shows_data`, `add_processed_article`, or `update_last_checked_article` returns `False`, the method returns `False` immediately — subsequent calls and Discord notification are skipped for that article.

---

## `app/scraper.py` — Guardian Content API Client

`get_series_articles` loops over `config.guardian_series_urls`, converts each to an API tag via `_series_url_to_tag`, classifies it via `_series_type_from_tag`, and calls `_fetch_articles_for_tag`. Results are merged into a single list.

**series_type classification logic:**
- `film/*` tag → `annual_film`
- tag matches `\d{4}-in-tv` or `best-tv-of-\d{4}` → `annual_tv`
- anything else → `weekly`

**Article body parsing** uses four cascading strategies (stops at first success):
1. `h2` headings (`_parse_show_from_guardian_heading`) — normal Guardian format
2. Numbered `h2`/`h3` headings (`_parse_show_from_heading`)
3. Bold/strong numbered elements (`_parse_show_from_element`)
4. Raw text line scan (`_parse_shows_from_body`)

Each parsed show dict: `{title, description, platform, pick_of_the_week}`.

**BeautifulSoup 4.14 constraint:** `class_=` callable arguments passed to `.find()` must return `bool`, not `bool | None`. Use `bool(x and ...)` pattern. Violating this causes a mypy error.

---

## `app/storage.py` — JSON Persistence

Three JSON files in `data/`:
- `shows_history.json` — list, prepended, indefinite growth
- `processed_articles.json` — dict with `processed_urls` list (capped at 100) and `articles_info` metadata dict
- `last_checked.json` — single dict, overwritten on each update

All reads go through `_safe_load_json` (catches `JSONDecodeError`, returns default). All writes go through `_safe_write_json` (creates `.bak` backup before writing).

---

## `app/discord_bot.py` — Webhook Notifications

Uses `discord-webhook` library. Two notification paths:

| Method | Trigger | Colour | Max shows |
|---|---|---|---|
| `send_new_shows_alert` | `weekly` articles | `0x052962` Guardian blue | 7 |
| `send_annual_roundup_alert` | `annual_tv` / `annual_film` | `0x005689` dark blue / `0x8B0000` dark red | 20 |

`send_annual_roundup_alert` omits the `pick_of_the_week` indicator and uses footer "Guardian Annual Roundup Monitor".

`GuardianDiscordBot.__init__` calls `load_dotenv` itself — it re-reads `.env` independently of `Config`. This is harmless but means Discord can be instantiated without the full `Config` being loaded.

---

## `app/qbittorrent_rules.py` — qBittorrent Rule Manager

Manages `~/.config/qBittorrent/rss/download_rules.json`. Because qBittorrent holds an exclusive lock on this file, the workflow is:

```
is_running? → close → backup snapshot → write rules → restart
```

**Two rule templates:**
- `create_rule_template(title, platform)` — TV shows: assigns `AlexTV` category, uses `episodeFilter: "1x1-;"`, RSS feeds from EZTV/torrentfunk
- `create_film_rule_template(title, tag)` — Films: assigns `Films` category, no episode filter, uses movie-focused RSS feeds (predb, torrentfunk movies, YTS)

Both templates set `mustContain: "<clean title> 1080 265"` and `mustNotContain: ".exe|.zip|2160|4K|8K"`. `save_path` is set to `~/Torrents/Complete/<Category>/<Title>`.

Backup snapshots are gzip-compressed directories containing `download_rules.json.gz`, `feeds.json.gz`, and `categories.json.gz`. Stored in `~/.config/qBittorrent/rss/backups/`. Auto-cleaned to keep 10 most recent snapshots. `backup_rules()` returns the snapshot `Path`.

On any exception after close, the restart is attempted in the `except` block to avoid leaving qBittorrent closed.

---

## `app/config.py` — Config Singleton

`Config.__init__` calls `_load_env_file` (python-dotenv) then `_load_config_file` (configparser). The global singleton uses lazy initialization:

```python
_config_instance: Optional['Config'] = None

def get_config() -> 'Config':
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance

# module __getattr__ makes `from .config import config` work
```

`series_urls` is comma-split from `config.ini` — multiple URLs are natively supported. `GUARDIAN_API_KEY` is loaded from `.env` by `app/scraper.py` directly via `os.getenv` — it is not part of the `Config` class and is not validated at startup. A missing key fails silently until the first API call.

---

## Standalone Utilities

| Module | Purpose | How to run |
|---|---|---|
| `app/storage_utils.py` | Stats, search, history, cleanup via CLI | `python -m app.storage_utils <subcommand>` |
| `app/log_manager.py` | Log rotation and status | `python -m app.log_manager <subcommand>` |
| `app/qbittorrent_rules.py` | Standalone rules management | `python app/qbittorrent_rules.py <command>` |
| `demo_restart.py` | Manual demo of close/restart cycle | `python demo_restart.py` |
| `test_qbt_restart.py` | Manual qBittorrent restart test | `python test_qbt_restart.py` |
| `app/manual_integration_test.py` | Full workflow integration test | `python app/manual_integration_test.py` |
| `app/test_discord_sample.py` | Discord connectivity test | `python app/test_discord_sample.py` |
