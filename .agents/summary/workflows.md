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
    M & N & O --> P{qBittorrent?}
    P -- annual_film --> Q[skip]
    P -- weekly/annual_tv --> R[close qBT → backup\n→ write rules → restart]
    R --> G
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
    participant main.py
    participant QBittorrentRulesManager
    participant qBittorrent process
    participant download_rules.json

    main.py->>QBittorrentRulesManager: _manage_qbittorrent_rules(shows, 'weekly')
    QBittorrentRulesManager->>download_rules.json: load_rules()
    QBittorrentRulesManager->>QBittorrentRulesManager: check_existing_rules() per show
    QBittorrentRulesManager->>qBittorrent process: close_qbittorrent() (if running)
    QBittorrentRulesManager->>download_rules.json: backup_rules() → .gz in backups/
    QBittorrentRulesManager->>download_rules.json: save_rules(new_rules)
    QBittorrentRulesManager->>qBittorrent process: start_qbittorrent()
    Note over QBittorrentRulesManager: On exception: attempt restart\nbefore re-raising
```

## 4. Adding a New Year's Series

When The Guardian publishes a new annual series (e.g. `2026-in-tv`):

1. Uncomment the relevant URL in `config.ini`:
   ```ini
   # https://www.theguardian.com/tv-and-radio/series/2026-in-tv
   ```
2. The next Friday cron run will pick it up automatically — no code changes needed.
3. `series_type` is derived from the tag pattern, so routing to the correct Discord embed is automatic.

## 5. Manual Run

```bash
# Full run with all jitter/pauses skipped (runs immediately)
python guardian_monitor.py

# Test all components (hits live APIs, sends a test Discord message)
python guardian_monitor.py --test

# Check status without running
python guardian_monitor.py --status
```

## 6. Storage Maintenance

```bash
# View storage statistics
python app/storage_utils.py --stats

# Search shows history
python app/storage_utils.py --search "show title"

# Clean up duplicate history entries
python app/storage_utils.py --cleanup-duplicates

# Reset all data (destructive)
python app/storage_utils.py --reset
```
