# Review Notes

## Consistency Check

**Issues found and corrected in this regeneration:**

1. **`interfaces.md` listed non-existent CLI flags** — `--qbt-rules` and `--storage` were documented as `guardian_monitor.py` flags but don't exist in the code. `guardian_monitor.py` only maps `run`, `test`, `status`, `config`, `help`. Standalone utilities are invoked directly. Fixed.

2. **`workflows.md` storage commands used wrong syntax** — documented as `--stats`, `--search`, etc. (flags), but `storage_utils.py` uses an argparse subcommand pattern (`stats`, `search`, `history`, etc.). Fixed.

3. **`components.md` described `annual_film` as skipping qBittorrent entirely** — the actual `_manage_qbittorrent_rules` code creates film rules via `create_film_rule_template` for `annual_film` articles. The skip-entirely behaviour was an outdated claim. Fixed.

4. **`data_models.md` had an oversimplified qBittorrent rule template** — the actual template includes `torrentParams`, `affectedFeeds`, `assignedCategory`, and other fields. The film rule template was entirely absent. Fixed.

5. **`codebase_info.md` Python version** — the venv symlinks to `/usr/bin/python3` which is Python 3.14.4. The `pyproject.toml` `python_version = "3.10"` is a mypy type-checking target, not the runtime. Both facts are now documented clearly.

---

## Completeness Gaps

**1. `GUARDIAN_API_KEY` not in Config**
Loaded directly by `app/scraper.py` via `os.getenv` — absent from `config.get_summary()` output and not validated on startup. Fails silently until the first API call. When debugging "no articles found", check this first.

**2. `close_qbittorrent` / `start_qbittorrent` have no pytest coverage**
`backup_rules`, `load_rules`, `save_rules`, `check_existing_rules`, `create_rule_template`, `create_film_rule_template`, and `clean_title_for_search` are covered in `test_qbittorrent_rules.py`. What remains untested: `close_qbittorrent`, `start_qbittorrent`, `is_qbittorrent_running`, `create_missing_rules`, `analyze_shows` (subprocess calls and filesystem interaction).

**3. `app/discord_bot.py` loads `.env` redundantly**
`GuardianDiscordBot.__init__` calls `load_dotenv` itself, duplicating what `app/config.py` already does. Harmless, but means Discord can be constructed in isolation without `Config` being loaded.

**4. `specs/` directory contents**
`specs/` contains four completed feature specification files (A–D) covering pytest setup, JSON validation, demo script documentation, and mypy configuration. These are historical design documents — all four specs are implemented.

**5. `DISCORD_BOT_TOKEN` in `.env.example` but unused**
The token is listed in `.env.example` but no code reads it. The integration uses only `DISCORD_WEBHOOK_URL`.

---

## BeautifulSoup 4.14 Type Constraint

`class_=` callable arguments passed to `.find()` must return `bool`, not `bool | None`. Use `bool(x and ...)` pattern. This was a tightening of the type stubs in 4.14 — worth checking again if `beautifulsoup4` is upgraded.

---

## Recommendations

1. Add `GUARDIAN_API_KEY` loading to `Config._load_env_file` and log a warning at startup if it is missing.
2. Add pytest coverage for `close_qbittorrent` / `start_qbittorrent` using mocked `subprocess` calls.
3. Remove `DISCORD_BOT_TOKEN` from `.env.example` or add a comment clarifying it is unused, to avoid confusion.
