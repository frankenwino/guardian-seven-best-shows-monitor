# Interfaces

## CLI Interface (`guardian_monitor.py`)

```
python guardian_monitor.py              # run a single check (default)
python guardian_monitor.py run          # same as above
python guardian_monitor.py test         # test all components
python guardian_monitor.py status       # print current status
python guardian_monitor.py config       # print loaded configuration
python guardian_monitor.py help         # show usage
```

The main CLI delegates by rewriting `sys.argv` and calling `app/main.py:main()`. The standalone utilities are invoked directly:

```
python app/qbittorrent_rules.py analyze                    # analyse shows vs rules
python app/qbittorrent_rules.py create                     # dry run
python app/qbittorrent_rules.py create --apply             # create rules (manual qBt management)
python app/qbittorrent_rules.py create --apply --auto-qbt  # create rules (auto qBt management)
python app/qbittorrent_rules.py status                     # qBittorrent process status
python app/qbittorrent_rules.py backups                    # show backup snapshot status
python app/qbittorrent_rules.py cleanup                    # remove old backup snapshots

python clean_rule_punctuation.py            # audit rules for punctuation leaks (dry run)
python clean_rule_punctuation.py --apply    # backup + write the planned fixes
python clean_rule_punctuation.py --apply --auto-qbt  # also close/restart qBittorrent around the write

python -m app.storage_utils stats            # storage statistics
python -m app.storage_utils history           # recent show history (--limit N)
python -m app.storage_utils search <query>   # search shows
python -m app.storage_utils platform <name>  # filter by streaming platform
python -m app.storage_utils duplicates       # remove duplicate history entries
python -m app.storage_utils cleanup          # remove old data (prompts for confirmation)
python -m app.storage_utils cleanup-articles # clean up old processed articles
python -m app.storage_utils reset            # delete all stored data

python -m app.log_manager status    # log file status
python -m app.log_manager cleanup   # remove old log files
```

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

**Error handling:** per-tag try/except in `_fetch_articles_for_tag` — a failed tag logs an error and returns `[]`, other tags still proceed. A missing `GUARDIAN_API_KEY` (no Config-provided key and no environment variable) also returns `[]`.

---

## Discord Webhook API (External, Write-only)

**Endpoint:** `POST $DISCORD_WEBHOOK_URL`

**Weekly embed (`send_new_shows_alert`):**
- Title: "🎬 New Guardian Show Recommendations!"
- Colour: `0x052962` (Guardian blue)
- Fields: Published, Source, Read Full Article + up to 7 show fields
- Show fields include ⭐ prefix for `pick_of_the_week`
- Footer: "Guardian Seven Best Shows Monitor" with Guardian favicon icon

**Annual embed (`send_annual_roundup_alert`):**
- Title: "📺 Guardian Best TV of the Year" or "🎬 Guardian Best Films of the Year"
- Colour: `0x005689` (annual TV) or `0x8B0000` (annual film)
- Fields: Published, Source, Read Full Article + up to 20 show fields
- No `pick_of_the_week` indicator
- Footer: "Guardian Annual Roundup Monitor" with Guardian favicon icon

**Auxiliary embeds:** errors use red `0xff0000` (footer "Guardian Seven Best Shows Monitor - Error Alert"); the test message uses green `0x00ff00` (footer "Guardian Seven Best Shows Monitor - Test").

---

## qBittorrent Rules File (Local, Read/Write)

**Path:** `~/.config/qBittorrent/rss/download_rules.json` — top-level keys are rule names; the monitor adds one key per show/film title. `assignedCategory` values must match keys in `~/.config/qBittorrent/categories.json` (case-sensitive). See `data_models.md` for the template shapes.

Writes require qBittorrent to be closed — it rewrites the file on exit and would drop an in-place edit. All write paths (`_manage_qbittorrent_rules`, `create_missing_rules --apply`, `clean_rule_punctuation.py --apply`) follow close → backup snapshot → write → restart.

---

## Internal Module Signatures

### `GuardianScraper`
```python
get_series_articles() -> list[dict]
# Returns: [{url, title, date, path, body_html, series_tag, series_type}, ...]
# Uses self.api_key (Config-provided) or os.getenv("GUARDIAN_API_KEY"); [] if neither.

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
update_last_checked_article(url, title, date) -> bool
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

### `Config`
```python
guardian_api_key: Optional[str]          # loaded from .env (GUARDIAN_API_KEY)
discord_webhook_url: Optional[str]       # loaded from .env (DISCORD_WEBHOOK_URL)
is_guardian_api_configured() -> bool     # startup validation warns when False
get_summary() -> dict                    # includes 'guardian_api_configured'
```

### `QBittorrentRulesManager`
```python
load_rules() -> dict                                   # loads download_rules.json
save_rules(rules: dict) -> None                        # writes directly (caller manages close/restart)
check_existing_rules(title, rules) -> list             # case-insensitive exact match
create_rule_template(title, platform) -> dict          # TV episode rule (cleaned-title fields)
create_film_rule_template(title, tag) -> dict          # film download rule (cleaned-title fields)
clean_title_for_search(title) -> str                   # apostrophes glued, punctuation → space, hyphens kept
backup_rules() -> Path                                 # returns snapshot directory path
is_qbittorrent_running() -> bool
close_qbittorrent() -> bool
start_qbittorrent() -> bool
```

### `clean_rule_punctuation.py`
```python
clean_path_suffix(value, key, clean) -> str   # swap trailing raw-title path segment for cleaned title
fix_rule(key, rule, manager) -> list         # mutate rule dict, return planned (field, old, new) fixes
main() -> int                                # argparse: --apply, --auto-qbt; dry run by default
```
