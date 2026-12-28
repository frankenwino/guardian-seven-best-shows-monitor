"""
Tests for GuardianScraper.parse_show_recommendations with realistic Guardian HTML.

Covers:
- Pick-of-the-week detection and title stripping
- Skip patterns (Privacy notice, Related:)
- Multi-paragraph description assembly
- Platform extraction from description text
- body_html path (no HTTP request) vs fetch_page fallback
"""

from pathlib import Path
from unittest.mock import patch

import pytest
from bs4 import BeautifulSoup

from app.scraper import GuardianScraper

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def scraper():
    return GuardianScraper()


@pytest.fixture
def realistic_html():
    return (FIXTURES_DIR / "guardian_article_realistic.html").read_text()


class TestParseShowRecommendationsRealistic:
    def test_correct_number_of_shows_extracted(self, scraper, realistic_html):
        """Privacy notice and Related: headings must be skipped; 3 real shows remain."""
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        assert len(shows) == 3

    def test_pick_of_the_week_flag_set(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        pick = next(s for s in shows if s["pick_of_the_week"])
        assert pick["title"] == "Adolescence"

    def test_pick_of_the_week_prefix_stripped_from_title(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        titles = [s["title"] for s in shows]
        # The raw heading is "Pick of the week Adolescence" — prefix must be gone
        assert "Pick of the week Adolescence" not in titles
        assert "Adolescence" in titles

    def test_non_pick_shows_have_flag_false(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        non_picks = [s for s in shows if not s["pick_of_the_week"]]
        assert len(non_picks) == 2

    def test_privacy_notice_heading_skipped(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        titles = [s["title"] for s in shows]
        assert not any("privacy" in t.lower() for t in titles)

    def test_related_heading_skipped(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        titles = [s["title"] for s in shows]
        assert not any("related" in t.lower() for t in titles)

    def test_platform_extracted_from_description(self, scraper, realistic_html):
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        adolescence = next(s for s in shows if s["title"] == "Adolescence")
        assert adolescence["platform"] == "Netflix"

        say_nothing = next(s for s in shows if s["title"] == "Say Nothing")
        assert say_nothing["platform"] == "Disney+"

        the_pitt = next(s for s in shows if s["title"] == "The Pitt")
        assert the_pitt["platform"] == "HBO"

    def test_description_assembled_from_multiple_paragraphs(self, scraper, realistic_html):
        """Adolescence has two <p> tags — both should appear in its description."""
        shows = scraper.parse_show_recommendations(
            "https://example.com/article", body_html=realistic_html
        )
        adolescence = next(s for s in shows if s["title"] == "Adolescence")
        assert "13-year-old" in adolescence["description"]
        assert "single continuous takes" in adolescence["description"]

    def test_description_capped_at_500_chars(self, scraper):
        long_para = "A" * 600
        html = f"""
        <div data-gu-name="body">
          <h2>Long Show</h2>
          <p>{long_para}</p>
        </div>
        """
        shows = scraper.parse_show_recommendations("https://example.com/a", body_html=html)
        assert len(shows[0]["description"]) <= 500

    def test_body_html_skips_fetch_page(self, scraper, realistic_html):
        with patch.object(scraper, "fetch_page") as mock_fetch:
            scraper.parse_show_recommendations(
                "https://example.com/article", body_html=realistic_html
            )
        mock_fetch.assert_not_called()

    def test_empty_body_html_falls_back_to_fetch_page(self, scraper, realistic_html):
        soup = BeautifulSoup(realistic_html, "html.parser")
        with patch.object(scraper, "fetch_page", return_value=soup) as mock_fetch:
            shows = scraper.parse_show_recommendations("https://example.com/article", body_html="")
        mock_fetch.assert_called_once_with("https://example.com/article")
        assert len(shows) == 3
