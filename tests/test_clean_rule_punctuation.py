"""Unit tests for clean_rule_punctuation module.

Covers:
- clean_path_suffix: path segment replacement logic
- fix_rule: per-rule field mutation for apostrophes, colons, hyphens,
  hand-crafted mustContain variants, and rules that need no changes
- main(): dry-run output, apply/abort branches (qBittorrent running or not)
"""

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest


@pytest.fixture
def manager(tmp_path):
    """Manager with a minimal rules file in tmp_path."""
    from app.qbittorrent_rules import QBittorrentRulesManager

    rules_file = tmp_path / "download_rules.json"
    rules_file.write_text("{}")
    return QBittorrentRulesManager(rules_file_path=str(rules_file))


# ---------------------------------------------------------------------------
# clean_path_suffix
# ---------------------------------------------------------------------------

class TestCleanPathSuffix:
    def test_replaces_trailing_raw_segment(self):
        from clean_rule_punctuation import clean_path_suffix

        result = clean_path_suffix(
            "/home/user/Torrents/Complete/AlexTV/Dad's House",
            "Dad's House",
            "Dads House",
        )
        assert result == "/home/user/Torrents/Complete/AlexTV/Dads House"

    def test_no_change_when_suffix_absent(self):
        from clean_rule_punctuation import clean_path_suffix

        value = "/home/user/Torrents/Complete/AlexTV/Dads House"
        result = clean_path_suffix(value, "Dad's House", "Dads House")
        assert result == value

    def test_partial_match_not_replaced(self):
        from clean_rule_punctuation import clean_path_suffix

        # Segment is a substring of a longer component — must not fire.
        value = "/home/user/Torrents/Complete/AlexTV/Dad's House Extended"
        result = clean_path_suffix(value, "Dad's House", "Dads House")
        assert result == value

    def test_colon_in_title(self):
        from clean_rule_punctuation import clean_path_suffix

        result = clean_path_suffix(
            "/home/user/Torrents/Complete/AlexTV/Show: Subtitle",
            "Show: Subtitle",
            "Show Subtitle",
        )
        assert result == "/home/user/Torrents/Complete/AlexTV/Show Subtitle"

    def test_hyphen_in_title_no_change_needed(self):
        from clean_rule_punctuation import clean_path_suffix

        # clean title equals key when only hyphens present — suffix absent.
        value = "/home/user/Torrents/Complete/AlexTV/X-Men"
        result = clean_path_suffix(value, "X-Men", "X-Men")
        assert result == value


# ---------------------------------------------------------------------------
# fix_rule helpers
# ---------------------------------------------------------------------------

def _make_rule(*, save_path: str, torrent_save_path: str, tags: list, must_contain: str) -> dict:
    return {
        "savePath": save_path,
        "torrentParams": {
            "save_path": torrent_save_path,
            "tags": tags,
        },
        "mustContain": must_contain,
    }


class TestFixRule:
    def test_apostrophe_title_fixes_all_path_fields(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080 265",
        )

        fixes = fix_rule(key, rule, manager)

        assert any(f[0] == "savePath" for f in fixes)
        assert any(f[0] == "torrentParams.save_path" for f in fixes)
        assert any("tags" in f[0] for f in fixes)
        assert rule["savePath"].endswith("Dads House")
        assert rule["torrentParams"]["save_path"].endswith("Dads House")
        assert rule["torrentParams"]["tags"] == ["Dads House"]

    def test_colon_title_fixes_path_fields(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Show: Subtitle"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080 265",
        )

        fix_rule(key, rule, manager)

        assert rule["savePath"].endswith("Show Subtitle")
        assert rule["mustContain"] == "Show Subtitle 1080 265"

    def test_hyphen_only_title_returns_no_fixes(self, manager):
        from clean_rule_punctuation import fix_rule

        # Hyphens are preserved — clean equals key, nothing to do.
        key = "X-Men"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080 265",
        )

        fixes = fix_rule(key, rule, manager)
        assert fixes == []

    def test_legacy_must_contain_1080_rewritten(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080",  # legacy: no "265"
        )

        fix_rule(key, rule, manager)
        assert rule["mustContain"] == "Dads House 1080 265"

    def test_hand_crafted_must_contain_with_pipe_not_touched(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        hand_crafted = "Dad's House|Dads House 1080 265"
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=hand_crafted,
        )

        fix_rule(key, rule, manager)
        assert rule["mustContain"] == hand_crafted

    def test_hand_crafted_must_contain_regex_not_touched(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        hand_crafted = r"\bDads House\b 1080"
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=hand_crafted,
        )

        fix_rule(key, rule, manager)
        assert rule["mustContain"] == hand_crafted

    def test_clean_title_equals_key_returns_no_fixes(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Normal Show Title"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080 265",
        )

        fixes = fix_rule(key, rule, manager)
        assert fixes == []

    def test_fix_returns_correct_field_names_and_values(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Show: Episode"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=[key],
            must_contain=f"{key} 1080 265",
        )

        fixes = fix_rule(key, rule, manager)
        fields = {f[0] for f in fixes}
        assert "savePath" in fields
        assert "torrentParams.save_path" in fields
        assert "torrentParams.tags[0]" in fields
        assert "mustContain" in fields

        old_values = {f[0]: f[1] for f in fixes}
        new_values = {f[0]: f[2] for f in fixes}
        assert old_values["savePath"] == f"{base}/{key}"
        assert new_values["savePath"] == f"{base}/Show Episode"

    def test_multiple_tags_only_matching_one_replaced(self, manager):
        from clean_rule_punctuation import fix_rule

        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        rule = _make_rule(
            save_path=f"{base}/{key}",
            torrent_save_path=f"{base}/{key}",
            tags=["Guardian Annual TV", key],
            must_contain=f"{key} 1080 265",
        )

        fix_rule(key, rule, manager)
        # Only the tag equal to key is replaced; the other is untouched.
        assert "Guardian Annual TV" in rule["torrentParams"]["tags"]
        assert "Dads House" in rule["torrentParams"]["tags"]
        assert key not in rule["torrentParams"]["tags"]


# ---------------------------------------------------------------------------
# main() — dry run, apply, abort
# ---------------------------------------------------------------------------

def _write_rules(path: Path, rules: dict) -> None:
    path.write_text(json.dumps(rules, indent=4))


class TestMain:
    """Tests for clean_rule_punctuation.main().

    We patch QBittorrentRulesManager in clean_rule_punctuation's namespace to
    return a real manager instance pointed at a tmp rules file, so main() never
    touches ~/.config/qBittorrent and subprocess calls stay mockable.
    """

    def _make_manager(self, rules_file: Path):
        """Return a real QBittorrentRulesManager for rules_file."""
        from app.qbittorrent_rules import QBittorrentRulesManager

        return QBittorrentRulesManager(rules_file_path=str(rules_file))

    def _dirty_rules(self, tmp_path: Path) -> Path:
        """Write a rules file with one rule that needs cleaning."""
        rules_file = tmp_path / "download_rules.json"
        key = "Dad's House"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        _write_rules(
            rules_file,
            {
                key: {
                    "savePath": f"{base}/{key}",
                    "torrentParams": {
                        "save_path": f"{base}/{key}",
                        "tags": [key],
                    },
                    "mustContain": f"{key} 1080 265",
                }
            },
        )
        return rules_file

    def _clean_rules(self, tmp_path: Path) -> Path:
        """Write a rules file where no field needs cleaning."""
        rules_file = tmp_path / "download_rules.json"
        key = "Normal Show"
        base = str(Path.home() / "Torrents/Complete/AlexTV")
        _write_rules(
            rules_file,
            {
                key: {
                    "savePath": f"{base}/{key}",
                    "torrentParams": {
                        "save_path": f"{base}/{key}",
                        "tags": [key],
                    },
                    "mustContain": f"{key} 1080 265",
                }
            },
        )
        return rules_file

    def test_dry_run_prints_diff_and_does_not_write(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py"]):
                rc = main()

        assert rc == 0
        out = capsys.readouterr().out
        assert "Would fix" in out
        assert "Dads House" in out
        assert "Dry run only" in out

        # File must be unchanged.
        reloaded = json.loads(rules_file.read_text())
        assert "savePath" in reloaded["Dad's House"]
        assert reloaded["Dad's House"]["savePath"].endswith("Dad's House")

    def test_no_fixes_needed_returns_zero(self, tmp_path, capsys):
        rules_file = self._clean_rules(tmp_path)
        manager = self._make_manager(rules_file)

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py"]):
                rc = main()

        assert rc == 0
        assert "No punctuation leaks" in capsys.readouterr().out

    def test_apply_writes_cleaned_rules_when_not_running(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py", "--apply"]):
                with patch.object(manager, "is_qbittorrent_running", return_value=False):
                    rc = main()

        assert rc == 0
        reloaded = json.loads(rules_file.read_text())
        assert reloaded["Dad's House"]["savePath"].endswith("Dads House")

    def test_apply_aborts_when_running_without_auto_qbt(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)
        original = rules_file.read_text()

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py", "--apply"]):
                with patch.object(manager, "is_qbittorrent_running", return_value=True):
                    rc = main()

        assert rc == 1
        # Rules file must be untouched.
        assert rules_file.read_text() == original

    def test_apply_auto_qbt_closes_and_restarts(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py", "--apply", "--auto-qbt"]):
                with patch.object(manager, "is_qbittorrent_running", return_value=True):
                    with patch.object(manager, "close_qbittorrent", return_value=True) as mock_close:
                        with patch.object(manager, "start_qbittorrent", return_value=True) as mock_start:
                            rc = main()

        assert rc == 0
        mock_close.assert_called_once()
        mock_start.assert_called_once()
        reloaded = json.loads(rules_file.read_text())
        assert reloaded["Dad's House"]["savePath"].endswith("Dads House")

    def test_apply_auto_qbt_aborts_when_close_fails(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)
        original = rules_file.read_text()

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py", "--apply", "--auto-qbt"]):
                with patch.object(manager, "is_qbittorrent_running", return_value=True):
                    with patch.object(manager, "close_qbittorrent", return_value=False):
                        rc = main()

        assert rc == 1
        assert rules_file.read_text() == original

    def test_apply_auto_qbt_restarts_after_write_exception(self, tmp_path, capsys):
        rules_file = self._dirty_rules(tmp_path)
        manager = self._make_manager(rules_file)

        with patch("clean_rule_punctuation.QBittorrentRulesManager", return_value=manager):
            from clean_rule_punctuation import main
            with patch("sys.argv", ["clean_rule_punctuation.py", "--apply", "--auto-qbt"]):
                with patch.object(manager, "is_qbittorrent_running", return_value=True):
                    with patch.object(manager, "close_qbittorrent", return_value=True):
                        with patch.object(manager, "backup_rules", side_effect=OSError("disk full")):
                            with patch.object(manager, "start_qbittorrent", return_value=True) as mock_start:
                                rc = main()

        assert rc == 1
        # Even on failure, qBittorrent should be restarted.
        mock_start.assert_called_once()
