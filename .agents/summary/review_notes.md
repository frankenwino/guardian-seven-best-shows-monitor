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

**1. `GUARDIAN_API_KEY` not in Config**
Loaded directly by `app/scraper.py` via `os.getenv` — absent from `config.get_summary()` output and not validated on startup. Fails silently until the first API call. When debugging "no articles found", check this first.

**2. qBittorrent subprocess methods and maintenance paths have no pytest coverage**
Covered in `tests/test_qbittorrent_rules.py`: both templates, `clean_title_for_search` (including apostrophe gluing, hyphen preservation, ampersand/colon spacing), `check_existing_rules`, `load_rules`/`save_rules`, and `backup_rules` snapshot behaviour. Still untested: `close_qbittorrent`, `start_qbittorrent`, `is_qbittorrent_running`, `create_missing_rules`, `analyze_shows`, and every path in `clean_rule_punctuation.py` (`clean_path_suffix`, `fix_rule`, apply/abort branches).

**3. `app/discord_bot.py` loads `.env` redundantly**
`GuardianDiscordBot.__init__` calls `load_dotenv` itself, duplicating what `app/config.py` already does. Harmless, but means Discord can be constructed in isolation without `Config` being loaded.

**4. `specs/` directory contents**
Four completed feature specification files (A–D: pytest setup, JSON validation, demo script documentation, mypy configuration). Historical design documents — all four specs are implemented.

**5. `DISCORD_BOT_TOKEN` in `.env.example` but unused**
The token is listed but no code reads it. The integration uses only `DISCORD_WEBHOOK_URL`.

**6. Rule categories are assumed, not created**
Templates reference the `AlexTV` and `Films` categories and assume they already exist in `~/.config/qBittorrent/categories.json`. If a category is missing, qBittorrent resolves rules against whatever exists at load time — the monitor never creates or repairs categories.

---

## BeautifulSoup 4.14 Type Constraint

`class_=` callable arguments passed to `.find()` must return `bool`, not `bool | None`. Use the `bool(x and ...)` pattern. This was a tightening of the type stubs in 4.14 — worth checking again if `beautifulsoup4` is upgraded.

---

## Recommendations

1. Add `GUARDIAN_API_KEY` loading to `Config._load_env_file` and log a warning at startup if it is missing.
2. Add pytest coverage for `close_qbittorrent` / `start_qbittorrent` (mocked `subprocess`) and for `clean_rule_punctuation.fix_rule` with rules containing apostrophes, colons, hyphens, and hand-crafted `mustContain` variants.
3. Remove `DISCORD_BOT_TOKEN` from `.env.example` or comment it as unused, to avoid confusion.
4. Consider having `create_missing_rules` and `_manage_qbittorrent_rules` verify their target categories exist in `categories.json` before writing rules.
