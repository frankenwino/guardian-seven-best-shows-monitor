"""Unit tests for QBittorrentRulesManager.analyze_shows and create_missing_rules.

Both methods depend on get_guardian_shows() (reads data/shows_history.json) and
load_rules().  All file I/O, subprocess calls, and user prompts are mocked so
no real disk state or processes are touched.
"""

import json
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def rules_file(tmp_path):
    """Minimal download_rules.json containing one pre-existing rule."""
    data = {
        "Existing Show": {
            "assignedCategory": "AlexTV",
            "mustContain": "Existing Show 1080 265",
            "mustNotContain": ".exe|.zip|2160|4K|8K",
            "useRegex": False,
        }
    }
    f = tmp_path / "download_rules.json"
    f.write_text(json.dumps(data, indent=4))
    return f


@pytest.fixture
def manager(rules_file):
    """Manager pointed at the temporary rules file."""
    from app.qbittorrent_rules import QBittorrentRulesManager
    return QBittorrentRulesManager(rules_file_path=str(rules_file))


def _make_show(title: str, platform: str = "Netflix", pick: bool = False, desc: str = "") -> dict:
    return {
        "title": title,
        "platform": platform,
        "pick_of_the_week": pick,
        "description": desc,
    }


# ---------------------------------------------------------------------------
# analyze_shows
# ---------------------------------------------------------------------------

class TestAnalyzeShows:
    def test_no_guardian_shows_prints_warning(self, manager, capsys):
        with patch.object(manager, "get_guardian_shows", return_value=[]):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "No Guardian shows found" in out

    def test_no_guardian_shows_does_not_print_summary(self, manager, capsys):
        with patch.object(manager, "get_guardian_shows", return_value=[]):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "SUMMARY" not in out

    def test_all_shows_have_rules(self, manager, capsys):
        shows = [_make_show("Existing Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "SHOWS WITH EXISTING RULES" in out
        assert "SHOWS NEEDING NEW RULES" not in out
        assert "Existing Show" in out

    def test_unmatched_show_appears_in_needing_rules(self, manager, capsys):
        shows = [_make_show("Brand New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "SHOWS NEEDING NEW RULES" in out
        assert "Brand New Show" in out

    def test_pick_of_week_flagged_in_needing_rules(self, manager, capsys):
        shows = [_make_show("Hot Show", pick=True)]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "Pick of the week" in out

    def test_pick_of_week_flagged_in_existing_rules(self, manager, capsys):
        shows = [_make_show("Existing Show", pick=True)]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "Pick of the week" in out

    def test_tip_shown_when_shows_need_rules(self, manager, capsys):
        shows = [_make_show("Missing Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "create-rules" in out

    def test_no_tip_when_all_shows_covered(self, manager, capsys):
        shows = [_make_show("Existing Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "create-rules" not in out

    def test_summary_counts_are_correct(self, manager, capsys):
        shows = [_make_show("Existing Show"), _make_show("New Show A"), _make_show("New Show B")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.analyze_shows()
        out = capsys.readouterr().out
        assert "Shows with rules: 1" in out
        assert "Shows needing rules: 2" in out
        assert "Total Guardian shows: 3" in out

    def test_exception_in_load_rules_is_handled(self, manager, capsys):
        with patch.object(manager, "load_rules", side_effect=OSError("disk error")):
            # Should not propagate — analyze_shows catches and logs the exception.
            manager.analyze_shows()
        # Nothing meaningful to assert on stdout here, just no crash.


# ---------------------------------------------------------------------------
# create_missing_rules — dry run
# ---------------------------------------------------------------------------

class TestCreateMissingRulesDryRun:
    def test_dry_run_prints_header_and_show(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.create_missing_rules(dry_run=True)
        out = capsys.readouterr().out
        assert "DRY RUN" in out
        assert "New Show" in out

    def test_dry_run_does_not_write_rules(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "save_rules") as mock_save:
                manager.create_missing_rules(dry_run=True)
        mock_save.assert_not_called()

    def test_dry_run_does_not_create_backup(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "backup_rules") as mock_backup:
                manager.create_missing_rules(dry_run=True)
        mock_backup.assert_not_called()

    def test_dry_run_prints_apply_tip(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.create_missing_rules(dry_run=True)
        out = capsys.readouterr().out
        assert "--apply" in out

    def test_all_shows_covered_returns_early(self, manager, capsys):
        shows = [_make_show("Existing Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "save_rules") as mock_save:
                manager.create_missing_rules(dry_run=True)
        mock_save.assert_not_called()
        out = capsys.readouterr().out
        assert "already have rules" in out

    def test_pick_of_week_shown_in_dry_run(self, manager, capsys):
        shows = [_make_show("New Show", pick=True)]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            manager.create_missing_rules(dry_run=True)
        out = capsys.readouterr().out
        assert "Pick of the week" in out


# ---------------------------------------------------------------------------
# create_missing_rules — live run, manual qBt management
# ---------------------------------------------------------------------------

class TestCreateMissingRulesLiveManual:
    """auto_manage_qbt=False (the default)."""

    def test_saves_rules_when_qbt_not_running(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "save_rules") as mock_save:
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        mock_save.assert_called_once()

    def test_new_rule_is_included_in_save(self, manager):
        shows = [_make_show("New Show")]
        saved_rules = {}

        def capture_save(rules):
            saved_rules.update(rules)

        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "save_rules", side_effect=capture_save):
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)

        assert "New Show" in saved_rules
        assert "Existing Show" in saved_rules  # pre-existing rule preserved

    def test_aborts_when_user_declines_with_qbt_running(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=True):
                with patch("builtins.input", return_value="n"):
                    with patch.object(manager, "save_rules") as mock_save:
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        mock_save.assert_not_called()
        out = capsys.readouterr().out
        assert "Aborted" in out

    def test_proceeds_when_user_confirms_with_qbt_running(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=True):
                with patch("builtins.input", return_value="y"):
                    with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                        with patch.object(manager, "save_rules") as mock_save:
                            manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        mock_save.assert_called_once()

    def test_backup_is_taken_before_save(self, manager):
        call_order = []
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", side_effect=lambda: call_order.append("backup") or Path("/tmp/snap")):
                    with patch.object(manager, "save_rules", side_effect=lambda _: call_order.append("save")):
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        assert call_order == ["backup", "save"]


# ---------------------------------------------------------------------------
# create_missing_rules — live run, auto qBt management
# ---------------------------------------------------------------------------

class TestCreateMissingRulesLiveAutoQbt:
    """auto_manage_qbt=True."""

    def test_closes_qbt_before_write_when_running(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=True):
                with patch.object(manager, "close_qbittorrent", return_value=True):
                    with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                        with patch.object(manager, "save_rules"):
                            with patch.object(manager, "start_qbittorrent", return_value=True):
                                manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        out = capsys.readouterr().out
        assert "closing" in out.lower() or "Closing" in out or "closing it" in out.lower()

    def test_aborts_when_close_fails(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=True):
                with patch.object(manager, "close_qbittorrent", return_value=False):
                    with patch.object(manager, "save_rules") as mock_save:
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        mock_save.assert_not_called()
        out = capsys.readouterr().out
        assert "Failed to close" in out

    def test_aborts_when_still_running_after_close(self, manager, capsys):
        shows = [_make_show("New Show")]
        # close_qbittorrent returns True (signal sent), but is_qbittorrent_running
        # still returns True on the double-check immediately after.
        side_effects = [True, True]  # initial check → was_running; double-check → still running
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", side_effect=side_effects):
                with patch.object(manager, "close_qbittorrent", return_value=True):
                    with patch.object(manager, "save_rules") as mock_save:
                        manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        mock_save.assert_not_called()
        out = capsys.readouterr().out
        assert "still running" in out

    def test_restarts_qbt_after_successful_write(self, manager, capsys):
        shows = [_make_show("New Show")]
        # Sequence: initial "is running?" → True (was_running=True); double-check after
        # close_qbittorrent → False (confirmed closed); any further calls → False.
        running_seq = [True, False]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", side_effect=running_seq):
                with patch.object(manager, "close_qbittorrent", return_value=True):
                    with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                        with patch.object(manager, "save_rules"):
                            with patch.object(manager, "start_qbittorrent", return_value=True) as mock_start:
                                manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        mock_start.assert_called_once()

    def test_no_restart_when_qbt_was_not_running(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "save_rules"):
                        with patch.object(manager, "start_qbittorrent") as mock_start:
                            manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        mock_start.assert_not_called()

    def test_restart_attempted_after_write_exception(self, manager, capsys):
        shows = [_make_show("New Show")]
        # Same sequence: was_running=True, then confirmed closed, then exception during save.
        running_seq = [True, False]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", side_effect=running_seq):
                with patch.object(manager, "close_qbittorrent", return_value=True):
                    with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                        with patch.object(manager, "save_rules", side_effect=OSError("disk full")):
                            with patch.object(manager, "start_qbittorrent") as mock_start:
                                manager.create_missing_rules(dry_run=False, auto_manage_qbt=True)
        mock_start.assert_called_once()


# ---------------------------------------------------------------------------
# get_missing_categories
# ---------------------------------------------------------------------------

class TestGetMissingCategories:
    """Tests for the get_missing_categories helper."""

    def _make_rules(self, *categories: str) -> dict:
        """Build a minimal rules dict with one rule per category name."""
        return {
            f"Show {i}": {"assignedCategory": cat, "torrentParams": {"category": cat}}
            for i, cat in enumerate(categories)
        }

    def test_no_missing_when_all_present(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{"AlexTV": {"save_path": "/tmp"}, "Films": {"save_path": "/tmp"}}')
        rules = self._make_rules("AlexTV", "Films")
        assert manager.get_missing_categories(rules, categories_file=cats_file) == set()

    def test_returns_missing_category(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{"AlexTV": {"save_path": "/tmp"}}')
        rules = self._make_rules("AlexTV", "Films")
        missing = manager.get_missing_categories(rules, categories_file=cats_file)
        assert missing == {"Films"}

    def test_returns_all_missing_when_file_absent(self, manager, tmp_path):
        cats_file = tmp_path / "does_not_exist.json"
        rules = self._make_rules("AlexTV", "Films")
        missing = manager.get_missing_categories(rules, categories_file=cats_file)
        assert missing == {"AlexTV", "Films"}

    def test_returns_all_missing_when_file_unreadable(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text("not valid json {{{")
        rules = self._make_rules("AlexTV")
        missing = manager.get_missing_categories(rules, categories_file=cats_file)
        assert missing == {"AlexTV"}

    def test_empty_rules_returns_empty_set(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{"AlexTV": {"save_path": "/tmp"}}')
        assert manager.get_missing_categories({}, categories_file=cats_file) == set()

    def test_rule_without_assigned_category_is_ignored(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{}')
        rules = {"Bare Rule": {"mustContain": "something"}}
        assert manager.get_missing_categories(rules, categories_file=cats_file) == set()

    def test_deduplicates_repeated_category(self, manager, tmp_path):
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{}')
        # Two rules both using "AlexTV" — should appear only once in the result.
        rules = self._make_rules("AlexTV", "AlexTV")
        missing = manager.get_missing_categories(rules, categories_file=cats_file)
        assert missing == {"AlexTV"}


# ---------------------------------------------------------------------------
# create_missing_rules — category guard (live run)
# ---------------------------------------------------------------------------

class TestCreateMissingRulesCategoryGuard:
    """The live run must abort before save_rules when a required category is absent."""

    def test_aborts_when_category_missing(self, manager, tmp_path, capsys):
        shows = [_make_show("New Show")]
        # Point the manager at a categories file that does not contain AlexTV.
        cats_file = tmp_path / "categories.json"
        cats_file.write_text('{"Films": {"save_path": "/tmp"}}')

        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "save_rules") as mock_save:
                        # Bypass the real filesystem lookup by patching get_missing_categories
                        with patch.object(manager, "get_missing_categories", return_value={"AlexTV"}):
                            manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        mock_save.assert_not_called()
        out = capsys.readouterr().out
        assert "AlexTV" in out
        assert "categories.json" in out

    def test_does_not_abort_when_all_categories_present(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "get_missing_categories", return_value=set()):
                        with patch.object(manager, "save_rules") as mock_save:
                            manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        mock_save.assert_called_once()

    def test_category_guard_not_checked_in_dry_run(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "get_missing_categories") as mock_check:
                manager.create_missing_rules(dry_run=True)
        mock_check.assert_not_called()

    def test_error_message_lists_all_missing_categories(self, manager, capsys):
        shows = [_make_show("New Show")]
        with patch.object(manager, "get_guardian_shows", return_value=shows):
            with patch.object(manager, "is_qbittorrent_running", return_value=False):
                with patch.object(manager, "backup_rules", return_value=Path("/tmp/snap")):
                    with patch.object(manager, "save_rules"):
                        with patch.object(manager, "get_missing_categories", return_value={"AlexTV", "Films"}):
                            manager.create_missing_rules(dry_run=False, auto_manage_qbt=False)
        out = capsys.readouterr().out
        assert "AlexTV" in out
        assert "Films" in out
