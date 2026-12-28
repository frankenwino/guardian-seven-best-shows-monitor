# Workflows

## 1. Weekly Scheduled Run (Cron)

```mermaid
flowchart TD
    A[cron fires\nFriday 08:30] --> B[python guardian_monitor.py]
    B --> C[GuardianMonitor.__init__\nload config, init components]
    C --> D[get_series_articles\nGuardian Content API]
    D --> E{any articles?}
    E -- No --> F[log warning\nexit]
    E -- Yes --> G[loop articles]
    G --> H{is_article_processed?}
    H -- Yes --> G
    H -- No --> I[parse_show_recommendations\nusing body_html from API]
    I --> J{shows found?}
    J -- No --> G
    J -- Yes --> K[save_shows_data\nadd_processed_article\nupdate_last_checked]
    K --> L{series_type?}
    L -- weekly --> M[send_new_shows_alert\nGuardian blue embed]
    L -- annual_tv --> N[send_annual_roundup_alert\ndark blue embed]
    L -- annual_film --> O[send_annual_roundup_alert\ndark red embed]
    M & N --> P[_manage_qbittorrent_rules\ncreate TV rules]
    O --> Q[_manage_qbittorrent_rules\ncreate film rules]
    P & Q --> G
```

## 2. Article Parsing (Four Strategies)

```mermaid
flowchart TD
    A[body_html from API] --> B[BeautifulSoup parse]
    B --> C{h2 headings found?}
    C -- Yes --> D[_parse_show_from_guardian_heading\nfor each h2]
    C -- No --> E{numbered h2/h3?}
    E -- Yes --> F[_parse_show_from_heading]
    E -- No --> G{bold/strong numbered?}
    G -- Yes --> H[_parse_show_from_element]
    G -- No --> I[_parse_shows_from_body\nraw text scan]
    D & F & H & I --> J[list of show dicts]
```

## 3. qBittorrent Rules Update

```mermaid
sequenceDiagram
    participant M as main.py
    participant Q as QBittorrentRulesManager
    participant P as qBittorrent process
    participant F as download_rules.json

    M->>Q: _manage_qbittorrent_rules(shows, series_type)
    Q->>F: load_rules()
    Q->>Q: check_existing_rules() per show
    Q->>P: close_qbittorrent() if running
    Q->>F: backup_rules() → snapshot dir in backups/
    Q->>F: save_rules(new_rules)
    Q->>P: start_qbittorrent()
    Note over Q: On exception: attempt restart before re-raising
```

## 4. Adding a New Year's Series

When The Guardian publishes a new annual series (e.g. `2026-in-tv`):

1. Uncomment the relevant URL in `config.ini`:
   ```ini
   # https://www.theguardian.com/tv-and-radio/series/2026-in-tv
   ```
2. The next Friday cron run will pick it up automatically — no code changes needed.
3. `series_type` is derived from the tag pattern, so routing to the correct Discord embed and qBittorrent template is automatic.

## 5. Manual Runs

```bash
cd /home/andy/Repos/guardian-seven-best-shows-monitor
source venv/bin/activate

# Full check (default)
python guardian_monitor.py

# Test all components (hits live APIs, sends a test Discord message)
python guardian_monitor.py test

# Check status without running
python guardian_monitor.py status

# Analyse shows vs existing rules (dry run, no changes)
python app/qbittorrent_rules.py analyze

# Preview what rules would be created
python app/qbittorrent_rules.py create

# Actually create the rules (auto-manages qBittorrent)
python app/qbittorrent_rules.py create --apply --auto-qbt
```

## 6. Storage Maintenance

```bash
# View storage statistics
python -m app.storage_utils stats

# View recent show history
python -m app.storage_utils history --limit 10

# Search shows history
python -m app.storage_utils search "show title"

# Filter by platform
python -m app.storage_utils platform Netflix

# Clean up duplicate history entries
python -m app.storage_utils duplicates

# Reset all data (destructive — prompts for confirmation)
python -m app.storage_utils reset
```
