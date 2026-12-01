"""Integration tests that require network access and a valid GUARDIAN_API_KEY.

Run with:
    pytest -m integration

Skip with (default):
    pytest -m "not integration"
"""

import os
import pytest

from app.scraper import GuardianScraper


@pytest.mark.integration
class TestScraperIntegration:
    def test_get_series_articles_returns_results(self):
        scraper = GuardianScraper()
        articles = scraper.get_series_articles()
        assert len(articles) > 0

    def test_articles_have_required_keys(self):
        scraper = GuardianScraper()
        articles = scraper.get_series_articles()
        assert articles, "No articles returned — check GUARDIAN_API_KEY"
        article = articles[0]
        for key in ("url", "title", "date", "series_tag", "series_type", "body_html"):
            assert key in article, f"Missing key '{key}' in article dict"

    def test_articles_have_valid_series_type(self):
        scraper = GuardianScraper()
        articles = scraper.get_series_articles()
        valid_types = {"weekly", "annual_tv", "annual_film"}
        for article in articles:
            assert article["series_type"] in valid_types, (
                f"Unexpected series_type '{article['series_type']}' for {article['url']}"
            )

    def test_weekly_articles_present(self):
        scraper = GuardianScraper()
        articles = scraper.get_series_articles()
        weekly = [a for a in articles if a["series_type"] == "weekly"]
        assert len(weekly) > 0, "No weekly articles found"

    def test_parse_latest_article_uses_body_html(self):
        """Parsing should use the pre-fetched body_html from the API, not fetch the page."""
        scraper = GuardianScraper()
        articles = scraper.get_series_articles()
        assert articles, "No articles found"

        latest = articles[0]
        # body_html should be non-empty when the API returns it
        assert latest["body_html"], "body_html is empty — API may not be returning body field"

        # Parse using the body_html — no HTTP request to the article page
        shows = scraper.parse_show_recommendations(latest["url"], latest["body_html"])
        assert len(shows) > 0, f"No shows parsed from {latest['url']}"
        assert "title" in shows[0]
        assert "platform" in shows[0]
        assert "pick_of_the_week" in shows[0]
