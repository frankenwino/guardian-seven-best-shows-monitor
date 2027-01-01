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

    subgraph "Maintenance (manual, not in cron flow)"
        CLN[clean_rule_punctuation.py]
        UTIL[app/storage_utils.py, app/log_manager.py]
    end

    CRON --> CLI --> M
    CFG --> M
    M --> S --> GAPI
    M --> ST --> DATA
    M --> D --> DISCORD
    M --> Q --> QBT
    Q --> RULES
    CLN --> RULES
    CLN --> QBT
```

## Core Execution Flow

```mermaid
sequenceDiagram
    participant cron
    participant M as main.py
    participant S as scraper.py
    participant ST as storage.py
    participant D as discord_bot.py
    participant Q as qbittorrent_rules.py

    cron->>M: python guardian_monitor.py
    M->>S: get_series_articles()
    S-->>M: list[article dicts with series_tag, series_type]

    loop For each unprocessed article
        M->>ST: is_article_processed(url)?
        ST-->>M: False
        M->>S: parse_show_recommendations(url, body_html)
        S-->>M: list[show dicts]
        M->>ST: save_shows_data() + add_processed_article() + update_last_checked()
        M->>D: send_new_shows_alert() OR send_annual_roundup_alert()
        M->>Q: _manage_qbittorrent_rules(shows, series_type)
    end
```

## Series Type Routing

```mermaid
flowchart TD
    A[article dict] --> B{series_type?}
    B -- weekly --> C[send_new_shows_alert\n🎬 Guardian blue embed]
    B -- annual_tv --> D[send_annual_roundup_alert\n📺 dark blue embed]
    B -- annual_film --> E[send_annual_roundup_alert\n🎬 dark red embed]

    C --> F[_manage_qbittorrent_rules\ncreate TV rules per show]
    D --> F
    E --> G[_manage_qbittorrent_rules\ncreate film rules per title]

    style G fill:#ffe8cc
```

> **Note:** `annual_film` articles do reach `_manage_qbittorrent_rules` and create film rules via `create_film_rule_template`. The film rule template uses a different set of RSS feeds and no episode filter — see `data_models.md`.

## Design Principles

- **Single-shot execution:** No persistent process. Designed to be called by cron and exit.
- **Idempotent:** `processed_articles.json` prevents any article from being processed twice, regardless of how many times the script runs.
- **Graceful degradation:** Discord and qBittorrent are both optional. Missing webhook URL or unavailable qBittorrent process are logged but don't abort the run.
- **Config singleton:** `from .config import config` loads once at import time. All modules share the same instance.
- **API-first scraping:** Article discovery uses the Guardian Content API (reliable, structured). Article body parsing uses BeautifulSoup on the HTML returned by the API's `show-fields=body` parameter — no separate HTTP request to the article page.
- **Storage safety:** All JSON reads/writes go through `_safe_load_json` / `_safe_write_json` with corruption recovery and `.bak` backup-on-write.
- **Punctuation containment in qBittorrent rules:** raw Guardian titles (curly apostrophes, colons, ampersands) live only as a rule's main key in `download_rules.json`. `clean_title_for_search` derives a punctuation-free form used for `mustContain`, `savePath`, `torrentParams.save_path`, and tags, preserving hyphens. Maintenance script `clean_rule_punctuation.py` retro-applies this policy to pre-existing rules.
