# Review Notes

## Consistency Check

No critical inconsistencies found. The codebase and documentation are aligned.

**Minor items:**

- `GUARDIAN_API_KEY` is loaded directly by `app/scraper.py` via `os.getenv` rather than through the `Config` class. This means it's absent from `config.get_summary()` output and not validated on startup. It fails silently at first API call rather than at init time. Low impact but worth noting if debugging "no articles found" issues.

- `app/discord_bot.py` loads `.env` itself in `__init__` via `load_dotenv`, duplicating what `app/config.py` already does. Harmless but redundant.

- The existing `AGENTS.md` still mentions "HTML parsing, multiple strategies" in the scraper description — this is accurate (the cascading parse strategies remain), but the article *discovery* path changed from HTML scraping to the Guardian Content API. The description could be more precise.

---

## Completeness Check

**Gaps:**

**1. No test for `_fetch_articles_for_tag` HTTP error handling**
The per-tag try/except that lets one failing series not block others is tested indirectly via `test_continues_if_one_series_fails`, but there's no test for the specific 4xx/5xx response case (only network exception is tested).

**2. `QBittorrentRulesManager` has no unit tests**
The entire `app/qbittorrent_rules.py` module (592 lines) is untested by pytest. It's covered only by the manual `demo_restart.py` and `test_qbt_restart.py` scripts. This is the most complex and destructive part of the codebase (closes/restarts a process, writes config files).

**3. `guardian_monitor.py` CLI argument mapping is undocumented**
The top-level CLI in `guardian_monitor.py` maps `--qbt-rules` and `--storage` to their respective standalone CLIs, but the full list of accepted subcommands isn't documented anywhere except the source file itself.

**4. `app/storage_utils.py` and `app/log_manager.py` are standalone scripts that use `sys.path` manipulation**
Unlike the rest of `app/`, these two files do `sys.path.insert(0, ...)` to import sibling modules. This is noted in the existing AGENTS.md but not in the detail docs.

**5. `specs/` directory contents are undocumented**
The `specs/` directory contains feature specifications but is not catalogued anywhere in the documentation.

---

## Recommendations

1. Add `GUARDIAN_API_KEY` loading to `Config._load_env_file` and validation to `_validate_config`, or at minimum log a warning at startup if it's missing.
2. Add pytest coverage for `QBittorrentRulesManager` using mocked `subprocess` calls.
3. Document the `specs/` directory contents in `codebase_info.md`.
4. Consider moving `GUARDIAN_API_KEY` handling into `Config` for consistency with other secrets.
