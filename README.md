# Guardian Seven Best Shows Monitor

Automated monitoring for The Guardian's show recommendation series with Discord notifications. Tracks weekly "Seven Best Shows to Stream" articles and annual best-of-year TV and film roundups. Saves show data to JSON and optionally creates qBittorrent RSS download rules.

## Quick Setup

```bash
# 1. Clone and install
git clone <repository-url>
cd guardian-seven-best-shows-monitor
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Configure secrets
cp .env.example .env
# Edit .env — add DISCORD_WEBHOOK_URL and GUARDIAN_API_KEY

# 3. Test
python guardian_monitor.py test

# 4. Run
python guardian_monitor.py
```

## Secrets (`.env`)

```env
# Discord webhook URL (required for notifications)
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_WEBHOOK_ID/YOUR_TOKEN

# Guardian Content API key (required — free at open-platform.theguardian.com/access)
GUARDIAN_API_KEY=your_guardian_api_key_here

# Discord bot token (not currently used by the application)
DISCORD_BOT_TOKEN=your_bot_token_here
```

**Getting a Guardian API key:** Register at [open-platform.theguardian.com/access](https://open-platform.theguardian.com/access). The free developer tier allows 12 calls/second and 5,000 calls/day — well within what this tool needs. The key is validated at startup: a missing `GUARDIAN_API_KEY` logs a warning and the run reports it in `python guardian_monitor.py config` output, instead of failing silently at the first API call.

**Getting a Discord webhook URL:** Server Settings → Integrations → Webhooks → New Webhook → copy URL.

## Commands

```bash
python guardian_monitor.py          # Check for new shows (default)
python guardian_monitor.py test     # Test all components
python guardian_monitor.py status   # Show current status
python guardian_monitor.py config   # Show loaded configuration
```

## Scheduling

The Guardian publishes every Friday at 08:00 CET. Add to crontab (`crontab -e`):

```bash
# Two Friday checks (recommended)
30 8 * * 5 /path/to/project/venv/bin/python /path/to/project/guardian_monitor.py
0 10 * * 5 /path/to/project/venv/bin/python /path/to/project/guardian_monitor.py
```

The same cron job handles weekly articles and annual best-of-year roundups — no separate schedule needed. Annual roundup articles (published in December) are picked up on the first Friday run after they appear.

## Monitored Series

Configured in `config.ini` under `series_urls` (comma-separated). Three series are active by default:

| Series | Type | Discord embed |
|---|---|---|
| Seven Best Shows to Stream This Week | `weekly` | 🎬 Guardian blue, 7 shows |
| Best TV of 2025 | `annual_tv` | 📺 Dark blue, up to 20 titles |
| Best Films of 2025 | `annual_film` | 🎬 Dark red, up to 20 titles |

To add next year's series, uncomment the relevant lines in `config.ini` when The Guardian publishes them.

qBittorrent rules are created for all three types: TV episode rules for `weekly` and `annual_tv`, film download rules for `annual_film`.

## App Settings (`config.ini`)

```ini
[guardian]
series_urls =
    https://www.theguardian.com/tv-and-radio/series/the-seven-best-shows-to-stream-this-week,
    https://www.theguardian.com/tv-and-radio/series/2025-in-tv,
    https://www.theguardian.com/film/series/best-films-of-2025

[application]
send_error_notifications = true

[storage]
data_directory = data

[http]
request_timeout = 10
retry_attempts = 3

[logging]
log_level = INFO
log_to_file = false
log_file = logs/guardian_monitor.log
```

## qBittorrent Integration

Automatically creates RSS download rules for shows and films found in Guardian articles:

```bash
# Analyse shows vs existing qBittorrent rules
python app/qbittorrent_rules.py analyze

# Preview rules that would be created
python app/qbittorrent_rules.py create

# Create rules with automatic qBittorrent management
python app/qbittorrent_rules.py create --apply --auto-qbt

# Check qBittorrent process status
python app/qbittorrent_rules.py status

# Show backup snapshot status
python app/qbittorrent_rules.py backups

# Clean up old backups (keeps 10 most recent snapshots)
python app/qbittorrent_rules.py cleanup
```

Rules are created enabled and ready to download. qBittorrent must be closed to write its config — the tool handles this automatically with `--auto-qbt`, including backup and rollback on failure. Each backup is a timestamped snapshot directory containing gzip-compressed copies of `download_rules.json`, `feeds.json`, and `categories.json`.

Each rule is keyed by the raw Guardian title, while its save path, tags, and `mustContain` value use a punctuation-free cleaned form of the title (apostrophes removed so `Dad’s House` becomes `Dads House`, other punctuation replaced by spaces, hyphens preserved).

## Data Storage

| File | Purpose | Retention |
|---|---|---|
| `data/shows_history.json` | Complete archive of all shows | Indefinite |
| `data/processed_articles.json` | Prevents duplicate processing | Auto-capped at 100 entries |
| `data/last_checked.json` | Last processed article reference | Single entry |

```bash
# View statistics
python -m app.storage_utils stats

# Search shows history
python -m app.storage_utils search "netflix"

# View recent history
python -m app.storage_utils history --limit 10

# Clean up old processed articles
python -m app.storage_utils cleanup-articles --max 100
```

## Log Management

When `log_to_file = true` in `config.ini`, each run creates a timestamped log file. Automatically keeps only the 100 most recent.

```bash
python -m app.log_manager status   # View log files
python -m app.log_manager cleanup  # Remove old logs
```

## Troubleshooting

**"No articles found"**
- Check that `GUARDIAN_API_KEY` is set in `.env`
- Verify the key is valid at [open-platform.theguardian.com](https://open-platform.theguardian.com)
- Run `python guardian_monitor.py test`

**"Discord webhook not configured"**
- Set `DISCORD_WEBHOOK_URL` in `.env`

**Permission denied running guardian_monitor.py**
- Use `python guardian_monitor.py` rather than `./guardian_monitor.py`, or `chmod +x guardian_monitor.py`

## Rule Cleanup

Legacy rules created before the title-cleaning fix may carry punctuation (curly apostrophes, colons, ampersands) in their save paths, tags, or `mustContain` values. Raw titles should only ever appear as a rule's main key. Audit and fix them with:

```bash
# Dry run — prints every planned field change, writes nothing
python clean_rule_punctuation.py

# Apply the fixes, closing and restarting qBittorrent around the write
python clean_rule_punctuation.py --apply --auto-qbt
```

The script only replaces path segments that exactly match the rule key (so hand-set category folders like `AndyTV` survive), only rewrites tags equal to the rule key, and only rewrites `mustContain` values that exactly match the legacy `<key> 1080` / `<key> 1080 265` forms — hand-crafted pipe variants and regex rules are left untouched. Run it from the repository root.

## Demo & Test Scripts

These perform real actions (close/start qBittorrent, send Discord messages). Use for manual verification only — not automated tests.

| Script | Purpose |
|---|---|
| `demo_restart.py` | Demonstrates the qBittorrent close/restart workflow |
| `test_qbt_restart.py` | Verifies qBittorrent process control works |
| `app/test_discord_sample.py` | Sends sample show notifications to Discord |

```bash
python demo_restart.py
python test_qbt_restart.py
python app/test_discord_sample.py
```

## Project Structure

```
guardian-seven-best-shows-monitor/
├── app/                    # Application package
├── tests/                  # pytest unit and integration tests
├── data/                   # JSON storage (gitignored)
├── logs/                   # Log files (gitignored)
├── specs/                  # Completed feature specifications
├── guardian_monitor.py     # CLI entry point
├── clean_rule_punctuation.py # One-off qBittorrent rule cleanup CLI
├── config.ini              # App configuration
├── .env                    # Secrets (gitignored)
├── .env.example            # Secrets template
└── requirements.txt        # Python dependencies
```
