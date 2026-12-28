"""
Tests for GuardianMonitor.check_for_new_shows and _save_shows_data.

Covers:
- Happy path: new article is scraped, saved, Discord notified, qBt rules created
- Already-processed articles are skipped
- Articles with no parseable shows are skipped (no save, no notification)
- _save_shows_data returns False when any storage call fails, halting that article
- Discord is not called when _save_shows_data fails
- qBittorrent step is skipped for annual_film articles
"""

from unittest.mock import MagicMock, call, patch
from typing import cast

import pytest


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_monitor():
    """Return a GuardianMonitor with all external I/O mocked out."""
    with (
        patch("app.main.config") as mock_config,
        patch("app.main.GuardianScraper"),
        patch("app.main.ShowDataStorage"),
        patch("app.main.GuardianDiscordBot"),
        patch("app.main.QBittorrentRulesManager"),
        patch("app.main.QBITTORRENT_AVAILABLE", True),
    ):
        mock_config.setup_logging.return_value = None
        mock_config.get_summary.return_value = {}
        mock_config.guardian_series_urls = [
            "https://www.theguardian.com/tv-and-radio/series/the-seven-best-shows-to-stream-this-week"
        ]
        mock_config.request_timeout = 10
        mock_config.user_agent = "test-agent"
        mock_config.retry_attempts = 3
        mock_config.retry_delay = 5
        mock_config.get_data_directory_path.return_value = "/tmp/test-data"
        mock_config.is_discord_configured.return_value = True
        mock_config.send_error_notifications = False

        from app.main import GuardianMonitor

        monitor = GuardianMonitor()

    # Replace all component instances with clean mocks for each test
    monitor.scraper = cast(MagicMock, MagicMock())
    monitor.storage = cast(MagicMock, MagicMock())
    monitor.discord_bot = cast(MagicMock, MagicMock())
    monitor.qbt_manager = cast(MagicMock, MagicMock())
    return monitor


def _weekly_article(**overrides):
    base = {
        "url": "https://www.theguardian.com/tv-and-radio/2026/may/29/seven-best-shows",
        "title": "Seven best shows this week",
        "date": "2026-05-29",
        "path": "tv-and-radio/2026/may/29/seven-best-shows",
        "body_html": "<h2>Show One</h2><p>On Netflix.</p>",
        "series_tag": "tv-and-radio/series/the-seven-best-shows-to-stream-this-week",
        "series_type": "weekly",
    }
    base.update(overrides)
    return base


def _sample_shows():
    return [
        {"title": "Show One", "platform": "Netflix", "description": "Great.", "pick_of_the_week": True},
        {"title": "Show Two", "platform": "Disney+", "description": "Fun.", "pick_of_the_week": False},
    ]


# ── check_for_new_shows ───────────────────────────────────────────────────────

class TestCheckForNewShows:
    def test_happy_path_processes_new_article(self):
        """New article → shows parsed → saved → Discord notified → qBt rules created."""
        monitor = _make_monitor()
        article = _weekly_article()
        shows = _sample_shows()

        monitor.scraper.get_series_articles.return_value = [article]
        monitor.storage.is_article_processed.return_value = False
        monitor.scraper.parse_show_recommendations.return_value = shows
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = True
        monitor.storage.update_last_checked_article.return_value = True
        monitor.discord_bot.send_new_shows_alert.return_value = True
        monitor.qbt_manager.load_rules.return_value = {}
        monitor.qbt_manager.check_existing_rules.return_value = []
        monitor.qbt_manager.is_qbittorrent_running.return_value = False
        monitor.qbt_manager.backup_rules.return_value = "/tmp/backup.gz"
        monitor.qbt_manager.create_rule_template.return_value = {"enabled": True}

        result = monitor.check_for_new_shows()

        assert result is True
        monitor.storage.save_shows_data.assert_called_once()
        monitor.discord_bot.send_new_shows_alert.assert_called_once()
        monitor.qbt_manager.create_rule_template.assert_called()

    def test_already_processed_article_is_skipped(self):
        monitor = _make_monitor()
        article = _weekly_article()

        monitor.scraper.get_series_articles.return_value = [article]
        monitor.storage.is_article_processed.return_value = True

        result = monitor.check_for_new_shows()

        assert result is False
        monitor.scraper.parse_show_recommendations.assert_not_called()
        monitor.storage.save_shows_data.assert_not_called()
        monitor.discord_bot.send_new_shows_alert.assert_not_called()

    def test_article_with_no_shows_is_skipped(self):
        """parse_show_recommendations returns [] → save and Discord must not be called."""
        monitor = _make_monitor()
        article = _weekly_article()

        monitor.scraper.get_series_articles.return_value = [article]
        monitor.storage.is_article_processed.return_value = False
        monitor.scraper.parse_show_recommendations.return_value = []

        result = monitor.check_for_new_shows()

        assert result is False
        monitor.storage.save_shows_data.assert_not_called()
        monitor.discord_bot.send_new_shows_alert.assert_not_called()

    def test_no_articles_returns_false(self):
        monitor = _make_monitor()
        monitor.scraper.get_series_articles.return_value = []

        result = monitor.check_for_new_shows()

        assert result is False

    def test_multiple_articles_all_processed(self):
        """Two new articles → both saved and notified, returns True."""
        monitor = _make_monitor()
        article_a = _weekly_article(
            url="https://www.theguardian.com/tv-and-radio/2026/may/22/seven-best-shows",
            title="Week 1",
        )
        article_b = _weekly_article(title="Week 2")
        shows = _sample_shows()

        monitor.scraper.get_series_articles.return_value = [article_a, article_b]
        monitor.storage.is_article_processed.return_value = False
        monitor.scraper.parse_show_recommendations.return_value = shows
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = True
        monitor.storage.update_last_checked_article.return_value = True
        monitor.discord_bot.send_new_shows_alert.return_value = True
        monitor.qbt_manager.load_rules.return_value = {}
        monitor.qbt_manager.check_existing_rules.return_value = []
        monitor.qbt_manager.is_qbittorrent_running.return_value = False
        monitor.qbt_manager.backup_rules.return_value = "/tmp/backup.gz"
        monitor.qbt_manager.create_rule_template.return_value = {"enabled": True}

        result = monitor.check_for_new_shows()

        assert result is True
        assert monitor.discord_bot.send_new_shows_alert.call_count == 2

    def test_annual_film_article_skips_qbittorrent(self):
        monitor = _make_monitor()
        article = _weekly_article(
            url="https://www.theguardian.com/film/2025/dec/19/best-films",
            title="Best Films of 2025",
            series_type="annual_film",
            series_tag="film/series/best-films-of-2025",
        )
        shows = _sample_shows()

        monitor.scraper.get_series_articles.return_value = [article]
        monitor.storage.is_article_processed.return_value = False
        monitor.scraper.parse_show_recommendations.return_value = shows
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = True
        monitor.storage.update_last_checked_article.return_value = True
        monitor.discord_bot.send_annual_roundup_alert.return_value = True
        monitor.qbt_manager.load_rules.return_value = {}
        monitor.qbt_manager.check_existing_rules.return_value = []
        monitor.qbt_manager.is_qbittorrent_running.return_value = False
        monitor.qbt_manager.backup_rules.return_value = "/tmp/backup.json.gz"
        monitor.qbt_manager.create_film_rule_template.return_value = {"enabled": True}

        monitor.check_for_new_shows()

        # qBt load_rules is called — film articles now create film rules
        monitor.qbt_manager.load_rules.assert_called_once()


# ── _save_shows_data ──────────────────────────────────────────────────────────

class TestSaveShowsData:
    def test_returns_true_when_all_storage_calls_succeed(self):
        monitor = _make_monitor()
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = True
        monitor.storage.update_last_checked_article.return_value = True

        result = monitor._save_shows_data(_weekly_article(), _sample_shows())

        assert result is True

    def test_returns_false_when_save_shows_data_fails(self):
        monitor = _make_monitor()
        monitor.storage.save_shows_data.return_value = False

        result = monitor._save_shows_data(_weekly_article(), _sample_shows())

        assert result is False
        # Short-circuits: later calls should not have been made
        monitor.storage.add_processed_article.assert_not_called()
        monitor.storage.update_last_checked_article.assert_not_called()

    def test_returns_false_when_add_processed_article_fails(self):
        monitor = _make_monitor()
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = False

        result = monitor._save_shows_data(_weekly_article(), _sample_shows())

        assert result is False
        monitor.storage.update_last_checked_article.assert_not_called()

    def test_returns_false_when_update_last_checked_fails(self):
        monitor = _make_monitor()
        monitor.storage.save_shows_data.return_value = True
        monitor.storage.add_processed_article.return_value = True
        monitor.storage.update_last_checked_article.return_value = False

        result = monitor._save_shows_data(_weekly_article(), _sample_shows())

        assert result is False

    def test_discord_not_called_when_save_fails(self):
        """If _save_shows_data returns False, check_for_new_shows must not notify Discord."""
        monitor = _make_monitor()
        article = _weekly_article()
        shows = _sample_shows()

        monitor.scraper.get_series_articles.return_value = [article]
        monitor.storage.is_article_processed.return_value = False
        monitor.scraper.parse_show_recommendations.return_value = shows
        monitor.storage.save_shows_data.return_value = False  # fail here

        monitor.check_for_new_shows()

        monitor.discord_bot.send_new_shows_alert.assert_not_called()
        monitor.discord_bot.send_annual_roundup_alert.assert_not_called()
