# Codebase Info

## Project

- **Name:** Guardian Seven Best Shows Monitor
- **Language:** Python 3.14.4 (system Python at `/usr/bin/python3`; venv at `./venv/` symlinks to it)
- **Entry point:** `guardian_monitor.py` (CLI wrapper) → `app/main.py` (orchestrator)
- **Runtime:** Direct Python via venv; cron-scheduled at `/home/andy/Repos/guardian-seven-best-shows-monitor/`
- **mypy target:** Python 3.10 (see `pyproject.toml` — this is the minimum compatibility target for type checking, not the runtime version)
- **Venv note:** The venv symlinks to the system Python. If the system Python version changes, delete and rebuild: `rm -rf venv && python3 -m venv venv && venv/bin/pip install -r requirements.txt`

## Directory Structure

```
guardian-seven-best-shows-monitor/
├── guardian_monitor.py          # CLI entry point
├── clean_rule_punctuation.py    # One-off qBittorrent rule-field cleanup CLI (dry-run default)
├── demo_restart.py              # Manual qBittorrent restart demo
├── test_qbt_restart.py          # Manual qBittorrent restart test
├── app/                         # Python package
│   ├── main.py                  # GuardianMonitor orchestrator
│   ├── config.py                # Config singleton (config.ini + .env)
│   ├── scraper.py               # GuardianScraper (Guardian Content API)
│   ├── storage.py               # ShowDataStorage (JSON file persistence)
│   ├── discord_bot.py           # GuardianDiscordBot (webhook notifications)
│   ├── qbittorrent_rules.py     # QBittorrentRulesManager (also standalone CLI)
│   ├── log_manager.py           # LogManager (standalone CLI)
│   ├── storage_utils.py         # Storage CLI utility
│   ├── manual_integration_test.py
│   └── test_discord_sample.py
├── tests/                       # pytest unit + integration tests
│   ├── conftest.py              # Shared fixtures
│   ├── test_scraper.py
│   ├── test_discord_bot.py
│   ├── test_main.py
│   ├── test_config.py            # Config secret loading + startup validation warnings
│   ├── test_storage.py
│   ├── test_parsing.py          # Parsing tests with realistic Guardian HTML fixtures
│   ├── test_orchestration.py    # check_for_new_shows + _save_shows_data tests
│   ├── test_qbittorrent_rules.py # Rule templates, title cleaning, load/save/backup
│   ├── test_integration.py      # Network integration tests (marked 'integration')
│   └── fixtures/
│       ├── sample_article.html
│       └── guardian_article_realistic.html
├── .github/skills/guardian-monitor/ # Repo-local agent skill (SKILL.md) pointing agents at AGENTS.md and this summary
├── config.ini                   # App settings (tracked in git)
├── config.ini.example           # Template
├── .env / .env.example          # Secrets
├── pyproject.toml               # pytest + mypy config
├── requirements.txt             # Dependencies
├── download_rules.json          # Sample/reference qBittorrent RSS rules file
├── data/                        # JSON persistence (gitignored)
├── logs/                        # Timestamped logs (gitignored; only written when log_to_file=true)
├── cron-setup.md, cron-example.txt # Scheduling docs and sample crontab
├── DISCORD_SETUP.md             # Discord webhook setup guide
└── specs/                       # Completed feature specifications (A–D)
    ├── A_pytest_configuration.md
    ├── B_json_validation.md
    ├── C_document_demo_scripts.md
    └── D_type_checking.md
```

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.14.4 (system Python, venv at `./venv/`) |
| Guardian data source | Guardian Content API (REST, free key required) |
| Discord | discord-webhook library |
| Config | configparser (config.ini) + python-dotenv (.env) |
| Storage | JSON files via stdlib json |
| HTML parsing | BeautifulSoup4 |
| Testing | pytest + unittest.mock |
| Type checking | mypy (pyproject.toml, Python 3.10 target) |

## Key External Services

| Service | Purpose | Key |
|---|---|---|
| Guardian Content API | Fetch article listings + body HTML | `GUARDIAN_API_KEY` in `.env` |
| Discord Webhook | Send notifications | `DISCORD_WEBHOOK_URL` in `.env` |
| qBittorrent (local) | Create RSS download rules | No key — local process management |

## Config File Split

| File | Contains | Tracked in Git |
|---|---|---|
| `config.ini` | Series URLs, timeouts, HTTP settings, logging, data path | Yes |
| `.env` | `DISCORD_WEBHOOK_URL`, `GUARDIAN_API_KEY` | No (`.env.example` tracked) |

Note: the repo's `config.ini` currently sets `log_to_file = true`, while `config.ini.example` ships with `false`. Runs therefore write timestamped files under `logs/` (capped at the 100 most recent).
