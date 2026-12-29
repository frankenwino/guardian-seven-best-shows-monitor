---
name: guardian-monitor
description: Work on the Guardian Seven Best Shows Monitor project — the Python CLI tool that monitors Guardian show recommendation articles and creates qBittorrent RSS download rules. Use when editing, debugging, or extending guardian_monitor.py or any file under app/, or when the qBittorrent rules it creates need to align with config changes.
license: NON-AI-MIT
metadata:
  author: Andrew Browne
  version: "1.6"
---

## Project Location

`~/Repos/guardian-seven-best-shows-monitor/`

Read `AGENTS.md` for the full architecture and implementation details before making changes. Read `.agents/summary/index.md` to find which doc covers a specific question.

## What It Does

Python CLI tool (cron job, Fridays) that:
1. Fetches Guardian show recommendation articles via the Guardian Content API
2. Parses show titles from article body HTML
3. Saves to JSON (`data/shows_history.json`)
4. Sends Discord webhook notifications
5. Creates qBittorrent RSS download rules for discovered shows

## Key Files

| File | Purpose |
|---|---|
| `guardian_monitor.py` | CLI entry point |
| `app/main.py` | GuardianMonitor orchestrator |
| `app/qbittorrent_rules.py` | Creates/manages qBittorrent rules — also a standalone CLI |
| `app/config.py` | Config singleton (loads `config.ini` + `.env`) |
| `app/scraper.py` | Guardian Content API + HTML parsing |
| `app/storage.py` | JSON file persistence |
| `app/discord_bot.py` | Discord webhook notifications |

## qBittorrent Rules Integration

`app/qbittorrent_rules.py` creates rules from two templates: `create_rule_template()` for shows and `create_film_rule_template()` for films. Both set an explicit per-title `save_path` under `~/Torrents/Complete/<Category>/<Title>/` and `"use_auto_tmm": false`.

Show rules (`create_rule_template()`):

- `"assignedCategory": "AlexTV"`
- `mustContain` is `"<clean title> 1080 265"`; `mustNotContain` is `".exe|.zip|2160|4K|8K"`
- `affectedFeeds`: eztv.re, myrss.org/eztv, torrentfunk television
- `episodeFilter` is `"1x1-;"` (season 1 onward, any later season); `torrentParams.tags` is `[<show title>]`, always exactly the JSON key of the rule. Only when specials (season 0) are explicitly wanted should the filter be emptied — qBittorrent's filter syntax allows only a single season prefix, so specials can only be included by leaving the filter empty and relying on title matching

Film rules (`create_film_rule_template()`):

- `"assignedCategory": "Films"`, `torrentParams.tags` is `["Guardian Annual Film"]` — film rules carry only that tag, never the film title

Tag convention across templates: show rules tag with the rule key; film rules tag with `Guardian Annual Film` only.
- `affectedFeeds`: torrentfunk movies + YTS all-movies feed
- `episodeFilter` is `""` for films (no episode structure)

**Important**: when making changes to how qBittorrent config is structured (e.g. category save paths, feed lists, mustNotContain defaults), check whether both templates in `app/qbittorrent_rules.py` need updating to match.

## qBittorrent Config Paths

- Rules file: `~/.config/qBittorrent/rss/download_rules.json`
- Categories: `~/.config/qBittorrent/categories.json`
- Completed torrents base: `~/Torrents/Complete/`
- Category save paths follow the pattern: `~/Torrents/Complete/<Category>/`

## Running the Tool

```bash
cd ~/Repos/guardian-seven-best-shows-monitor
source venv/bin/activate

python guardian_monitor.py              # Check for new shows
python app/qbittorrent_rules.py analyze # Analyse shows vs existing rules
python app/qbittorrent_rules.py create  # Dry run — preview new rules
python app/qbittorrent_rules.py create --apply --auto-qbt  # Create rules
```

## Gotchas

- `GUARDIAN_API_KEY` is read directly by `scraper.py` via `os.getenv` — it is not part of the `Config` class and fails silently until the first API call.
- qBittorrent must be closed before writing its config — `--auto-qbt` handles this automatically.
- `QBittorrentRulesManager` has no pytest coverage — test changes manually with the `create` dry-run command.
- `series_type` (`weekly` | `annual_tv` | `annual_film`) drives all downstream routing — annual films get film rules (`Films` category, movie feeds), everything else gets show rules (`AlexTV`, TV feeds).
