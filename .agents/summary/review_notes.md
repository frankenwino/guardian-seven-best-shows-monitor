# Review Notes

## Consistency Check

**Issues found and corrected in earlier regenerations (retained as verified facts):**

1. `guardian_monitor.py` maps only `run`, `test`, `status`, `config`, `help`. Earlier docs claimed `--qbt-rules` / `--storage` flags that never existed; standalone utilities are invoked directly.
2. `storage_utils.py` uses an argparse subcommand pattern (`stats`, `search`, `history`, …), not flags.
3. `annual_film` articles do create qBittorrent rules — film rules via `create_film_rule_template`. They do not skip qBittorrent.
4. `processed_articles.json` is a dict (`processed_urls` + `articles_info`), not an array.
5. Python 3.14.4 is the runtime; `python_version = "3.10"` in `pyproject.toml` is only the mypy target.

**Issues found and corrected in this regeneration:**

1. **Deprecated feeds removed from templates** — both rule templates previously listed predb.me feeds. The templates now carry three TV feeds (eztv.re, myrss EZTV mirror, torrentfunk television) and two film feeds (torrentfunk movies, YTS). `data_models.md`, `dependencies.md`, and AGENTS/README now reflect this.
2. **Punctuation containment policy now documented end-to-end** — raw titles live only as rule keys; `clean_title_for_search` (apostrophes glued, other punctuation → space, hyphens preserved) feeds `mustContain`, `savePath`, `torrentParams.save_path`, and tags in both templates. Older docs described tags and save paths as using the raw show title; `test_title_with_special_chars_in_save_path` and `test_tag_is_original_title` codified that behaviour and have been replaced by cleaned-title and hyphen-preservation tests.
3. **New maintenance script documented** — `clean_rule_punctuation.py` (root) retro-applies the policy to pre-existing rules, dry-run by default, with path-suffix-only fixes and an exact-match guard on legacy `mustContain` values. Added to `codebase_info.md`, `components.md`, `interfaces.md`, `workflows.md`, AGENTS.md, and README.md.
4. **Logging default mismatch noted** — tracked `config.ini` sets `log_to_file = true` while `config.ini.example` ships `false`; docs previously claimed file logging was off by default. `codebase_info.md` and `workflows.md` now state the split.
5. **`.github/skills/guardian-monitor/` acknowledged** — a repo-local agent skill (SKILL.md) that routes agents to AGENTS.md and this summary directory.

---

## Completeness Gaps

**1. qBittorrent subprocess methods and maintenance paths have no pytest coverage**
Covered in `tests/test_qbittorrent_rules.py`: both templates, `clean_title_for_search` (including apostrophe gluing, hyphen preservation, ampersand/colon spacing), `check_existing_rules`, `load_rules`/`save_rules`, and `backup_rules` snapshot behaviour. Covered in `tests/test_config.py`: Guardian API key loading from `.env`, the startup warning when it is absent, and its summary/`__str__` reporting. Covered in `tests/test_scraper.py`: explicit-over-environment API key precedence. Covered in `tests/test_subprocess_methods.py`: `is_qbittorrent_running` (both process names, exception path), `close_qbittorrent` (graceful shutdown, force-kill fallback, unkillable, exception), and `start_qbittorrent` (already running, process appears, timeout, exception). Covered in `tests/test_clean_rule_punctuation.py`: `clean_path_suffix` (trailing segment replacement, no-match, partial-match guard, colon, hyphen), `fix_rule` (apostrophe, colon, hyphen-only no-op, legacy `mustContain 1080` rewrite, pipe-variant preserved, regex-variant preserved, clean-equals-key no-op, multiple tags), and `main()` (dry-run diff, no-fixes-needed, apply when not running, abort when running without `--auto-qbt`, `--auto-qbt` close/restart, abort when close fails, restart after write exception). Covered in `tests/test_create_missing_rules_and_analyze.py`: `analyze_shows` (no shows, all covered, unmatched show, pick-of-week flag, tip message, counts, exception) and `create_missing_rules` (dry run: header, no-write, no-backup, apply tip, all-covered early return, pick-of-week; live manual: saves when qBt not running, new rule in saved dict, abort on user decline, proceed on user confirm, backup before save; live auto-qbt: close before write, abort on close failure, abort when still running after close, restart after write, no restart when was-not-running, restart attempted after write exception). All paths in `app/qbittorrent_rules.py` now have pytest coverage.

**2. `specs/` directory contents**
Four completed feature specification files (A–D: pytest setup, JSON validation, demo script documentation, mypy configuration). Historical design documents — all four specs are implemented.

**3. `DISCORD_BOT_TOKEN` in `.env.example` but unused**
The token is listed but no code reads it. The integration uses only `DISCORD_WEBHOOK_URL`.

**4. Rule categories are assumed, not created** *(resolved)*
Templates reference the `AlexTV` and `Films` categories and assume they already exist in `~/.config/qBittorrent/categories.json`. Fixed: `QBittorrentRulesManager.get_missing_categories(rules_to_add, categories_file)` reads `categories.json` and returns the set of category names referenced by the rules that are absent. Both write paths now call it before writing:
- `create_missing_rules` (standalone CLI): aborts with a user-facing error listing the missing category names and instructing the user to create them in qBittorrent Settings → Categories.
- `_manage_qbittorrent_rules` (`app/main.py`): raises an exception so the existing error handler in `check_for_new_shows` logs it and optionally sends a Discord error notification.
If `categories.json` is absent or unreadable, every referenced category is treated as missing so both paths fail safe. Covered in `tests/test_create_missing_rules_and_analyze.py` (`TestGetMissingCategories`, `TestCreateMissingRulesCategoryGuard`: 11 new tests) and `tests/test_main.py` (`TestManageQbittorrentRules`: existing 4 tests updated to stub `get_missing_categories.return_value = set()`).

---

## Resolved Gaps

**Four pre-existing mypy errors in `app/scraper.py` and `app/main.py` (fixed)**
`app/scraper.py`: the `page-size` value in the Guardian API `params` dict was an `int` (`50`), making the dict `dict[str, object]` and failing the `requests.get` stub — fixed by stringifying it (`"50"`). `parse_show_recommendations` assigned `BeautifulSoup | None` (the return type of `fetch_page`) to a `BeautifulSoup`-typed variable — fixed by adding an explicit `soup: Optional[BeautifulSoup]` annotation before the assignment. `app/main.py`: `shows_needing_rules` was inferred as `list[tuple[dict[str, str], str, str]]` because the first append saw a `str` tag, so later appends with `None` failed — fixed by annotating the list as `List[Tuple[Dict[str, Any], str, Optional[str]]]` and importing `Tuple` from `typing`.

**`app/discord_bot.py` loads `.env` redundantly (fixed)**
`GuardianDiscordBot.__init__` called `load_dotenv` itself, duplicating what `app/config.py` already does. Fixed: removed the `load_dotenv` import, the `env_path` parameter, and the entire env-loading block. `__init__` now reads `DISCORD_WEBHOOK_URL` directly from the environment, which `Config` has already populated. The test fixtures in `tests/test_discord_bot.py` were updated to drop their now-stale `patch("app.discord_bot.load_dotenv")` wrappers; `call` was also removed from the mock import as it was unused.

**`GUARDIAN_API_KEY` ownership (fixed after the latest regeneration)**
`Config` now loads `GUARDIAN_API_KEY` in `_load_env_file` alongside `DISCORD_WEBHOOK_URL`, warns at startup when it is missing, exposes `is_guardian_api_configured()`, and reports `guardian_api_configured` in `get_summary()` and `__str__`. `GuardianMonitor` passes `config.guardian_api_key` into `GuardianScraper(api_key=...)`; the scraper keeps an `os.getenv("GUARDIAN_API_KEY")` fallback so standalone and test construction without Config still resolves the key, with the explicit parameter taking precedence over the environment. Tests live in `tests/test_config.py` (env-file loading, missing-key warning, summary reporting) and `tests/test_scraper.py` (`TestApiKeyResolution`: explicit key wins, environment key used when no explicit key).


---

## BeautifulSoup 4.14 Type Constraint

`class_=` callable arguments passed to `.find()` must return `bool`, not `bool | None`. Use the `bool(x and ...)` pattern. This was a tightening of the type stubs in 4.14 — worth checking again if `beautifulsoup4` is upgraded.

---

## Recommendations

1. Remove `DISCORD_BOT_TOKEN` from `.env.example` or comment it as unused, to avoid confusion.
2. ~~Consider having `create_missing_rules` and `_manage_qbittorrent_rules` verify their target categories exist in `categories.json` before writing rules.~~ *(done — see Completeness Gap 4)*
