# Interfaces

## CLI Interface (`guardian_monitor.py`)

```
python guardian_monitor.py              # run a single check (default)
python guardian_monitor.py --test       # test all components
python guardian_monitor.py --status     # print current status
python guardian_monitor.py --config     # print loaded configuration
python guardian_monitor.py --qbt-rules  # manage qBittorrent rules directly
python guardian_monitor.py --storage    # storage utility commands
```

The `--qbt-rules` and `--storage` flags delegate to the standalone CLIs in `app/qbittorrent_rules.py` and `app/storage_utils.py` respectively.

---

## Guardian Content API (External, Read-only)

**Endpoint:** `GET https://content.guardianapis.com/search`

**Parameters used:**
```
tag=<series_tag>
api-key=<GUARDIAN_API_KEY>
show-fields=headline,trailText,body
order-by=newest
page-size=50
```

**Response shape consumed:**
```python
{
  "response": {
    "results": [
      {
        "webUrl": str,       # article URL
        "webTitle": str,     # article title
        "id": str,           # guardian path id
        "fields": {
          "body": str,       # full article HTML
        }
      }
    ]
  }
}
```

**Error handling:** per-tag try/except in `_fetch_articles_for_tag` — a failed tag logs an error and returns `[]`, other tags still proceed.

---

## Discord Webhook API (External, Write-only)

**Endpoint:** `POST $DISCORD_WEBHOOK_URL`

**Weekly embed (`send_new_shows_alert`):**
- Title: "🎬 New Guardian Show Recommendations!"
- Colour: `0x052962` (Guardian blue)
- Fields: Published, Source, Read Full Article + up to 7 show fields
- Show fields include ⭐ prefix for `pick_of_the_week`
- Footer: "Guardian Seven Best Shows Monitor"

**Annual embed (`send_annual_roundup_alert`):**
- Title: "📺 Guardian Best TV of the Year" or "🎬 Guardian Best Films of the Year"
- Colour: `0x005689` (annual TV) or `0x8B0000` (annual film)
- Fields: Published, Source, Read Full Article + up to 20 show fields
- No `pick_of_the_week` indicator
- Footer: "Guardian Annual Roundup Monitor"

---

## Internal Module Signatures

### `GuardianScraper`
```python
get_series_articles() -> list[dict]
# Returns: [{url, title, date, path, body_html, series_tag, series_type}, ...]

parse_show_recommendations(article_url: str, body_html: str = '') -> list[dict]
# Returns: [{title, description, platform, pick_of_the_week}, ...]

_series_type_from_tag(tag: str) -> str
# Returns: 'weekly' | 'annual_tv' | 'annual_film'
```

### `ShowDataStorage`
```python
is_article_processed(url: str) -> bool
add_processed_article(url, title, date, shows_count) -> bool
save_shows_data(url, title, date, shows) -> bool
get_shows_history(limit=10) -> list[dict]
search_shows(query: str) -> list[dict]
get_storage_stats() -> dict
```

### `GuardianDiscordBot`
```python
send_new_shows_alert(title, date, url, shows) -> bool
send_annual_roundup_alert(title, date, url, shows, series_type) -> bool
send_error_notification(message, context=None) -> bool
send_test_message() -> bool
```

### `QBittorrentRulesManager`
```python
load_rules() -> dict          # loads download_rules.json
save_rules(rules: dict)       # writes with close/backup/write/restart cycle
check_existing_rules(title, rules) -> list    # fuzzy match by title
create_rule_template(title, platform) -> dict # TV episode rule template
backup_rules() -> str         # returns backup file path
is_qbittorrent_running() -> bool
close_qbittorrent() -> bool
start_qbittorrent() -> bool
```
