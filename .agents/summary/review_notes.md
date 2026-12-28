# Review Notes

## Consistency Check

No critical inconsistencies found. The codebase and documentation are aligned.

**Minor items:**

- `GUARDIAN_API_KEY` is loaded directly by `app/scraper.py` via `os.getenv` rather than through the `Config` class. It's absent from `config.get_summary()` output and not validated on startup — fails silently at first API call. Worth knowing when debugging "no articles found" issues.

- `app/discord_bot.py` loads `.env` itself in `__init__` via `load_dotenv`, duplicating what `app/config.py` already does. Harmless but redundant.

- BeautifulSoup 4.14 tightened its type stubs: `class_=` callable arguments must return `bool`, not `bool | None | str`. One lambda in `scraper.py` was updated to use `bool(x and ...)` to satisfy this. Worth checking if BeautifulSoup is upgraded again.

---

## Completeness Check

**Gaps:**

**1. No test for `_fetch_articles_for_tag` HTTP error handling**
The per-tag try/except that lets one failing series not block others is tested indirectly via `test_continues_if_one_series_fails`, but there's no test for the specific 4xx/5xx response case (only network exception is covered).

**2. `QBittorrentRulesManager` has no unit tests**
`app/qbittorrent_rules.py` is covered only by manual scripts (`demo_restart.py`, `test_qbt_restart.py`). The `backup_rules`, `load_rules`, `save_rules`, `check_existing_rules`, `create_rule_template`, and `clean_title_for_search` methods do have pytest coverage in `test_qbittorrent_rules.py`. What remains untested: `close_qbittorrent`, `start_qbittorrent`, `is_qbittorrent_running`, `create_missing_rules`, `analyze_shows` — all of which touch subprocess or the filesystem.

**3. `app/storage_utils.py` and `app/log_manager.py` use `sys.path` manipulation**
Unlike the rest of `app/`, these two files do `sys.path.insert(0, ...)` to import sibling modules directly. This works but means they can't be reliably imported as a package.

**4. `specs/` directory contents are undocumented**
The `specs/` directory contains feature specifications but is not catalogued anywhere in the documentation.

---

## Recommendations

1. Add `GUARDIAN_API_KEY` loading to `Config._load_env_file` and validation to `_validate_config`, or at minimum log a warning at startup if it's missing.
2. Add pytest coverage for `QBittorrentRulesManager.close_qbittorrent` / `start_qbittorrent` using mocked `subprocess` calls.
3. Document the `specs/` directory contents in `codebase_info.md`.
