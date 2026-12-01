# Dependencies

## Python Dependencies (`requirements.txt`)

| Package | Used in | Purpose |
|---|---|---|
| `requests` | `scraper.py`, `discord_bot.py` (via discord-webhook) | HTTP client for Guardian API |
| `beautifulsoup4` | `scraper.py` | Parse article body HTML |
| `discord-webhook` | `discord_bot.py` | Build and POST Discord embeds |
| `python-dotenv` | `config.py`, `discord_bot.py` | Load `.env` secrets |

## Standard Library Usage

| Module | Used in | Purpose |
|---|---|---|
| `configparser` | `config.py` | Parse `config.ini` |
| `json` | `storage.py`, `qbittorrent_rules.py` | JSON file I/O |
| `subprocess` | `qbittorrent_rules.py` | `pgrep`, `pkill`, start qBittorrent |
| `gzip` | `qbittorrent_rules.py` | Compress rule backups |
| `pathlib` | throughout | Path manipulation |
| `logging` | throughout | Structured logging |
| `argparse` | `guardian_monitor.py`, `main.py` | CLI argument parsing |
| `shutil` | `storage.py`, `qbittorrent_rules.py` | File copy (backups) |

## Dev Dependencies

| Package | Purpose |
|---|---|
| `pytest` | Test runner |
| `mypy` | Static type checking (Python 3.10 target, configured in `pyproject.toml`) |

## External Service Dependencies

| Service | Required | Notes |
|---|---|---|
| Guardian Content API | Yes | Free key from open-platform.theguardian.com |
| Discord Webhook | No | Scan proceeds without it; logs a warning |
| qBittorrent (local) | No | Skipped if not installed; also skipped for `annual_film` articles |

## No ORM, No Database, No Framework

The project intentionally uses only the standard library and a small set of focused packages. No SQLAlchemy, Django, Flask, or similar. JSON files for storage, argparse for CLI.
