# Dependencies

## Python Dependencies (`requirements.txt`)

| Package | Version | Used in | Purpose |
|---|---|---|---|
| `requests` | 2.34.2 | `scraper.py` | HTTP client for Guardian Content API |
| `beautifulsoup4` | 4.14.3 | `scraper.py` | Parse article body HTML |
| `discord-webhook` | 1.4.1 | `discord_bot.py` | Build and POST Discord embeds |
| `python-dotenv` | 1.2.2 | `config.py`, `discord_bot.py` | Load `.env` secrets |
| `python-dateutil` | 2.9.0.post0 | (available but not directly used in core modules) | Date parsing utilities |

## Dev Dependencies (also in `requirements.txt`)

| Package | Version | Purpose |
|---|---|---|
| `pytest` | 9.0.3 | Test runner |
| `mypy` | 2.1.0 | Static type checking (Python 3.10 target, configured in `pyproject.toml`) |

## Standard Library Usage

| Module | Used in | Purpose |
|---|---|---|
| `configparser` | `config.py` | Parse `config.ini` |
| `json` | `storage.py`, `qbittorrent_rules.py`, `clean_rule_punctuation.py` | JSON file I/O |
| `subprocess` | `qbittorrent_rules.py` | `pgrep`, `pkill`, start qBittorrent |
| `gzip` | `qbittorrent_rules.py` | Compress rule backups |
| `pathlib` | throughout | Path manipulation |
| `logging` | throughout | Structured logging |
| `argparse` | `guardian_monitor.py`, `main.py`, `storage_utils.py`, `clean_rule_punctuation.py` | CLI argument parsing |
| `shutil` | `storage.py`, `qbittorrent_rules.py` | File copy and snapshot removal (backups) |
| `re` | `scraper.py`, `qbittorrent_rules.py` | Regex patterns for parsing and title cleaning |
| `typing` | throughout | Type annotations (mypy Python 3.10 floor) |

## External Service Dependencies

| Service | Required | Notes |
|---|---|---|
| Guardian Content API | Yes | Free key from open-platform.theguardian.com |
| Discord Webhook | No | Scan proceeds without it; logs a warning |
| qBittorrent (local) | No | Skipped if `QBittorrentRulesManager` import fails; also optional per article type |

## qBittorrent Rule Feed Dependencies

The rule templates reference live RSS feeds; qBittorrent fetches them, this tool only writes the URLs:
- TV rules: `eztv.re/ezrss.xml`, `myrss.org/eztv`, `torrentfunk.com/television/rss.xml`
- Film rules: `torrentfunk.com/movies/rss.xml`, `yts.pw/rss/0/all/all/0/all`

The predb.me feeds previously referenced by both templates were removed as deprecated.

## No ORM, No Database, No Framework

The project intentionally uses only the standard library and a small set of focused packages. No SQLAlchemy, Django, Flask, or similar. JSON files for storage, argparse for CLI.

## mypy Configuration Notes

`pyproject.toml` sets `python_version = "3.10"` for mypy — this is the minimum type-checking compatibility target, not the runtime version (which is Python 3.14.4). Two third-party stub sets are ignored: `discord_webhook.*` and `bs4.*` (no stubs available for these packages).
