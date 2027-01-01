# Data Models

## Article Dict (internal, in-memory)

Returned by `get_series_articles`, passed through the entire pipeline:

```python
{
    "url": str,          # e.g. "https://www.theguardian.com/tv-and-radio/2026/nov/27/..."
    "title": str,        # Guardian article title
    "date": str,         # "YYYY-MM-DD" extracted from URL
    "path": str,         # Guardian API id path
    "body_html": str,    # Full article HTML from API (may be "")
    "series_tag": str,   # e.g. "tv-and-radio/series/2025-in-tv"
    "series_type": str,  # "weekly" | "annual_tv" | "annual_film"
}
```

## Show Dict (internal, in-memory and persisted)

Returned by `parse_show_recommendations`, stored in `shows_history.json`:

```python
{
    "title": str,              # Show or film title — raw Guardian text (kept verbatim)
    "description": str,        # Up to 500 chars from article
    "platform": str,           # e.g. "Netflix", "Platform not specified"
    "pick_of_the_week": bool,  # True if Guardian marked it as pick
}
```

---

## JSON Data Files (`data/`)

### `shows_history.json`
A JSON array, most recent first. No size limit.

```json
[
  {
    "article_url": "https://www.theguardian.com/...",
    "article_title": "Seven best shows to stream this week",
    "article_date": "2026-11-27",
    "saved_at": "2026-11-27T08:35:00.123456",
    "shows_count": 7,
    "shows": [
      {
        "title": "Show Name",
        "description": "Brief description.",
        "platform": "Netflix",
        "pick_of_the_week": true
      }
    ]
  }
]
```

### `processed_articles.json`
A JSON object (not an array). `processed_urls` capped at 100; oldest dropped when exceeded.

```json
{
  "processed_urls": [
    "https://www.theguardian.com/tv-and-radio/2026/nov/27/..."
  ],
  "articles_info": {
    "https://www.theguardian.com/tv-and-radio/2026/nov/27/...": {
      "title": "Seven best shows...",
      "date": "2026-11-27",
      "shows_count": 7,
      "processed_at": "2026-11-27T08:35:00.123456"
    }
  }
}
```

### `last_checked.json`
A single JSON object, overwritten on each update:

```json
{
  "url": "https://www.theguardian.com/tv-and-radio/2026/nov/27/...",
  "title": "Seven best shows to stream this week",
  "article_date": "2026-11-27",
  "checked_at": "2026-11-27T08:35:00.123456",
  "last_updated": "2026-11-27T08:35:00.123456"
}
```

---

## qBittorrent Rule Templates

Each entry in `~/.config/qBittorrent/rss/download_rules.json` is keyed by the show/film title.

**Punctuation containment policy:** the rule's main key keeps the raw Guardian title verbatim (`"Dad’s House"`, `"Dexter: Resurrection"`). Every field inside the rule uses the cleaned title from `clean_title_for_search` — apostrophes deleted so possessives glue (`Dads House`), other punctuation replaced by a space (`Dexter Resurrection`), hyphens preserved (`X-Men`). This applies to `mustContain`, `savePath`, `torrentParams.save_path`, and tags.

### TV Show Rule (`create_rule_template`)

```json
{
  "<Raw Show Title>": {
    "addPaused": null,
    "affectedFeeds": [
      "https://eztv.re/ezrss.xml",
      "https://myrss.org/eztv",
      "https://www.torrentfunk.com/television/rss.xml"
    ],
    "assignedCategory": "AlexTV",
    "enabled": true,
    "episodeFilter": "1x1-;",
    "ignoreDays": 0,
    "lastMatch": "",
    "mustContain": "<clean title> 1080 265",
    "mustNotContain": ".exe|.zip|2160|4K|8K",
    "previouslyMatchedEpisodes": [],
    "priority": 0,
    "savePath": "/home/andy/Torrents/Complete/AlexTV/<clean title>",
    "smartFilter": false,
    "torrentContentLayout": null,
    "torrentParams": {
      "category": "AlexTV",
      "download_limit": -1,
      "download_path": "",
      "inactive_seeding_time_limit": 0,
      "operating_mode": "AutoManaged",
      "ratio_limit": 0,
      "save_path": "/home/andy/Torrents/Complete/AlexTV/<clean title>",
      "seeding_time_limit": 0,
      "share_limit_action": "Default",
      "skip_checking": false,
      "ssl_certificate": "",
      "ssl_dh_params": "",
      "ssl_private_key": "",
      "tags": ["<clean title>"],
      "upload_limit": -1,
      "use_auto_tmm": false
    },
    "useRegex": false
  }
}
```

### Film Rule (`create_film_rule_template`)

```json
{
  "<Raw Film Title>": {
    "addPaused": null,
    "affectedFeeds": [
      "https://www.torrentfunk.com/movies/rss.xml",
      "https://yts.pw/rss/0/all/all/0/all"
    ],
    "assignedCategory": "Films",
    "enabled": true,
    "episodeFilter": "",
    "ignoreDays": 0,
    "lastMatch": "",
    "mustContain": "<clean title> 1080 265",
    "mustNotContain": ".exe|.zip|2160|4K|8K",
    "previouslyMatchedEpisodes": [],
    "priority": 0,
    "savePath": "/home/andy/Torrents/Complete/Films/<clean title>",
    "smartFilter": false,
    "torrentContentLayout": null,
    "torrentParams": {
      "category": "Films",
      "tags": ["Guardian Annual Film"],
      "save_path": "/home/andy/Torrents/Complete/Films/<clean title>",
      "use_auto_tmm": false,
      "..."
    },
    "useRegex": false
  }
}
```

**Key differences between TV and film rules:**
| Field | TV | Film |
|---|---|---|
| `assignedCategory` | `AlexTV` | `Films` |
| `episodeFilter` | `"1x1-;"` | `""` |
| `affectedFeeds` | EZTV / myrss EZTV mirror / torrentfunk television | torrentfunk movies / YTS |
| `tags` | `["<clean title>"]` | `["Guardian Annual Film"]` (or custom tag) |

> Both feed lists previously included predb.me feeds; those were removed as deprecated and the templates now carry only live feeds. The categories `AlexTV` and `Films` must exist in `~/.config/qBittorrent/categories.json` — the templates reference them but do not create them.

---

## config.ini Schema

```ini
[guardian]
series_urls = <comma-separated Guardian series page URLs>
base_url = https://www.theguardian.com

[application]
send_error_notifications = true|false

[storage]
data_directory = data

[http]
request_timeout = 10
user_agent = <User-Agent string>
retry_attempts = 3
retry_delay = 5

[logging]
log_level = INFO|DEBUG|WARNING|ERROR|CRITICAL
log_to_file = false|true
log_file = logs/guardian_monitor.log
```

> The tracked `config.ini` currently sets `log_to_file = true`; `config.ini.example` ships with `false`. Commented-out placeholder URLs for the next year's annual series are kept in `config.ini` — uncomment them when The Guardian publishes those series.

## .env Schema

```
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
DISCORD_BOT_TOKEN=...
GUARDIAN_API_KEY=...
```

> `Config` owns both secrets: `GUARDIAN_API_KEY` is loaded with `.env`, validated with a startup warning, reported as `guardian_api_configured` in the config summary, and passed to `GuardianScraper` as its `api_key` parameter (the scraper keeps an `os.getenv` fallback for standalone and test construction). `DISCORD_BOT_TOKEN` is present in `.env.example` but is not currently used by the application code.
