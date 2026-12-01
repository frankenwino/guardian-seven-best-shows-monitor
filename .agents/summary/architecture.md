# Architecture

## System Overview

```mermaid
graph TB
    subgraph "Trigger"
        CRON[cron Friday 08:30/10:00]
        CLI[guardian_monitor.py]
    end

    subgraph "app/ package"
        M[GuardianMonitor<br/>main.py]
        S[GuardianScraper<br/>scraper.py]
        ST[ShowDataStorage<br/>storage.py]
        D[GuardianDiscordBot<br/>discord_bot.py]
        Q[QBittorrentRulesManager<br/>qbittorrent_rules.py]
        CFG[Config singleton<br/>config.py]
    end

    subgraph "External"
        GAPI[Guardian Content API]
        DISCORD[Discord Webhook]
        QBT[qBittorrent process]
    end

    subgraph "Persistence"
        DATA[data/*.json]
        RULES[~/.config/qBittorrent/rss/download_rules.json]
    end

    CRON --> CLI --> M
    CFG --> M
    M --> S --> GAPI
    M --> ST --> DATA
    M --> D --> DISCORD
    M --> Q --> QBT
    Q --> RULES
```

## Core Execution Flow

```mermaid
sequenceDiagram
    participant cron
    participant main.py
    participant scraper.py
    participant storage.py
    participant discord_bot.py
    participant qbittorrent_rules.py

    cron->>main.py: python guardian_monitor.py
    main.py->>scraper.py: get_series_articles()
    scraper.py-->>main.py: list[article dicts with series_tag, series_type]

    loop For each unprocessed article
        main.py->>storage.py: is_article_processed(url)?
        storage.py-->>main.py: False
        main.py->>scraper.py: parse_show_recommendations(url, body_html)
        scraper.py-->>main.py: list[show dicts]
        main.py->>storage.py: save_shows_data() + add_processed_article()
        main.py->>discord_bot.py: send_new_shows_alert() OR send_annual_roundup_alert()
        main.py->>qbittorrent_rules.py: _manage_qbittorrent_rules(shows, series_type)
    end
```

## Series Type Routing

```mermaid
flowchart TD
    A[article dict] --> B{series_type?}
    B -- weekly --> C[send_new_shows_alert\n🎬 Guardian blue embed]
    B -- annual_tv --> D[send_annual_roundup_alert\n📺 dark blue embed]
    B -- annual_film --> E[send_annual_roundup_alert\n🎬 dark red embed]

    C --> F{qBittorrent?}
    D --> F
    E --> G[skip — film titles\nhave no episode structure]
    F --> H[create rules per show title]
```

## Design Principles

- **Single-shot execution:** No persistent process. Designed to be called by cron and exit.
- **Idempotent:** `processed_articles.json` prevents any article from being processed twice, regardless of how many times the script runs.
- **Graceful degradation:** Discord and qBittorrent are both optional. Missing webhook URL or unavailable qBittorrent process are logged but don't abort the run.
- **Config singleton:** `from .config import config` loads once at import time. All modules share the same instance.
- **API-first scraping:** Article discovery uses the Guardian Content API (reliable, structured). Article body parsing uses BeautifulSoup on the HTML returned by the API's `show-fields=body` parameter — no separate HTTP request to the article page.
- **Storage safety:** All JSON reads/writes go through `_safe_load_json` / `_safe_write_json` with corruption recovery and `.bak` backup-on-write.
