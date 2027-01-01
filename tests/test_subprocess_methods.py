"""Unit tests for QBittorrentRulesManager subprocess methods.

Covers is_qbittorrent_running, close_qbittorrent, and start_qbittorrent
with all subprocess calls mocked so no real processes are touched.
"""

import subprocess
from unittest.mock import MagicMock, call, patch

import pytest


@pytest.fixture
def manager(tmp_path):
    """Manager pointed at a temporary (non-existent) rules file."""
    from app.qbittorrent_rules import QBittorrentRulesManager

    rules_file = tmp_path / "download_rules.json"
    rules_file.write_text("{}")
    return QBittorrentRulesManager(rules_file_path=str(rules_file))


# ---------------------------------------------------------------------------
# is_qbittorrent_running
# ---------------------------------------------------------------------------

class TestIsQbittorrentRunning:
    def _make_result(self, returncode: int) -> MagicMock:
        r = MagicMock()
        r.returncode = returncode
        return r

    def test_returns_true_when_qbittorrent_found(self, manager):
        with patch("subprocess.run", return_value=self._make_result(0)) as mock_run:
            assert manager.is_qbittorrent_running() is True
            mock_run.assert_called_once_with(
                ["pgrep", "-x", "qbittorrent"],
                capture_output=True,
                text=True,
            )

    def test_returns_true_when_qbittorrent_nox_found(self, manager):
        # First pgrep (qbittorrent) misses, second (qbittorrent-nox) hits.
        results = [self._make_result(1), self._make_result(0)]
        with patch("subprocess.run", side_effect=results):
            assert manager.is_qbittorrent_running() is True

    def test_returns_false_when_neither_found(self, manager):
        with patch("subprocess.run", return_value=self._make_result(1)):
            assert manager.is_qbittorrent_running() is False

    def test_returns_false_on_exception(self, manager):
        with patch("subprocess.run", side_effect=OSError("pgrep not found")):
            assert manager.is_qbittorrent_running() is False


# ---------------------------------------------------------------------------
# close_qbittorrent
# ---------------------------------------------------------------------------

class TestCloseQbittorrent:
    def test_returns_true_immediately_when_not_running(self, manager):
        with patch.object(manager, "is_qbittorrent_running", return_value=False):
            with patch("subprocess.run") as mock_run:
                assert manager.close_qbittorrent() is True
                mock_run.assert_not_called()

    def test_graceful_shutdown_succeeds(self, manager):
        # Running at first check, gone after SIGTERM.
        running_sequence = [True, False]
        with patch.object(manager, "is_qbittorrent_running", side_effect=running_sequence):
            with patch("subprocess.run") as mock_run:
                with patch("time.sleep"):
                    result = manager.close_qbittorrent()

        assert result is True
        mock_run.assert_called_once_with(
            ["pkill", "-TERM", "qbittorrent"], check=False
        )

    def test_force_kill_used_after_graceful_timeout(self, manager):
        # Still running through graceful wait (10 polls), gone after SIGKILL.
        running_sequence = [True] + [True] * 10 + [False]
        with patch.object(manager, "is_qbittorrent_running", side_effect=running_sequence):
            with patch("subprocess.run") as mock_run:
                with patch("time.sleep"):
                    result = manager.close_qbittorrent()

        assert result is True
        calls = mock_run.call_args_list
        assert call(["pkill", "-TERM", "qbittorrent"], check=False) in calls
        assert call(["pkill", "-KILL", "qbittorrent"], check=False) in calls

    def test_returns_false_when_unkillable(self, manager):
        # Still running after both SIGTERM and SIGKILL.
        with patch.object(manager, "is_qbittorrent_running", return_value=True):
            with patch("subprocess.run"):
                with patch("time.sleep"):
                    assert manager.close_qbittorrent() is False

    def test_returns_false_on_exception(self, manager):
        with patch.object(manager, "is_qbittorrent_running", return_value=True):
            with patch("subprocess.run", side_effect=OSError("pkill missing")):
                with patch("time.sleep"):
                    assert manager.close_qbittorrent() is False


# ---------------------------------------------------------------------------
# start_qbittorrent
# ---------------------------------------------------------------------------

class TestStartQbittorrent:
    def test_returns_true_immediately_when_already_running(self, manager):
        with patch.object(manager, "is_qbittorrent_running", return_value=True):
            with patch("subprocess.Popen") as mock_popen:
                assert manager.start_qbittorrent() is True
                mock_popen.assert_not_called()

    def test_starts_and_returns_true_when_process_appears(self, manager):
        # Not running at the initial check, running after first poll.
        running_sequence = [False, True]
        with patch.object(manager, "is_qbittorrent_running", side_effect=running_sequence):
            with patch("subprocess.Popen") as mock_popen:
                with patch("time.sleep"):
                    result = manager.start_qbittorrent()

        assert result is True
        mock_popen.assert_called_once_with(
            ["qbittorrent"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def test_returns_false_when_process_never_appears(self, manager):
        # Never running even after all 15 polls.
        with patch.object(manager, "is_qbittorrent_running", return_value=False):
            with patch("subprocess.Popen"):
                with patch("time.sleep"):
                    assert manager.start_qbittorrent() is False

    def test_returns_false_on_exception(self, manager):
        with patch.object(manager, "is_qbittorrent_running", return_value=False):
            with patch("subprocess.Popen", side_effect=OSError("qbittorrent not found")):
                with patch("time.sleep"):
                    assert manager.start_qbittorrent() is False
