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
    "title": str,              # Show or film title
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

## qBittorrent Rule Template

Each entry in `~/.config/qBittorrent/rss/download_rules.json`:

```json
{
  "ShowTitle": {
    "enabled": true,
    "mustContain": "ShowTitle",
    "mustNotContain": "",
    "useRegex": false,
    "episodeFilter": "1x1-;",
    "smartFilter": false,
    "previouslyMatchedEpisodes": [],
    "affectedFeeds": [],
    "ignoreDays": 0,
    "lastMatch": "",
    "addPaused": false,
    "assignedCategory": "",
    "savePath": ""
  }
}
```

Note: `episodeFilter: "1x1-;"` is a TV episode pattern. This is why `annual_film` articles skip qBittorrent rule creation.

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

## .env Schema

```
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
DISCORD_BOT_TOKEN=...
GUARDIAN_API_KEY=...
```

> `GUARDIAN_API_KEY` is read directly by `app/scraper.py` via `os.getenv`, not through the `Config` class.
