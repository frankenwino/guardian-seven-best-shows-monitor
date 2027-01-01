"""Unit tests for QBittorrentRulesManager."""

import gzip
import json
from pathlib import Path

import pytest


@pytest.fixture
def rules_file(tmp_path):
    """A temporary download_rules.json with a couple of sample rules."""
    data = {
        "Existing Show": {
            "assignedCategory": "AlexTV",
            "mustContain": "Existing Show 1080 265",
            "mustNotContain": ".exe|.zip|2160|4K|8K",
            "useRegex": False,
        },
        "Another Show": {
            "assignedCategory": "TV",
            "mustContain": "Another Show 1080 265",
            "mustNotContain": ".exe|.zip|2160|4K|8K",
            "useRegex": False,
        },
    }
    f = tmp_path / "download_rules.json"
    f.write_text(json.dumps(data, indent=4))
    return f


@pytest.fixture
def manager(rules_file):
    """QBittorrentRulesManager pointed at a temporary rules file."""
    from app.qbittorrent_rules import QBittorrentRulesManager
    return QBittorrentRulesManager(rules_file_path=str(rules_file))


class TestCleanTitleForSearch:
    def test_removes_punctuation(self, manager):
        assert manager.clean_title_for_search("It's a Test!") == "Its a Test"

    def test_removes_colons_keeps_hyphens(self, manager):
        assert manager.clean_title_for_search("Show: Sub-Title") == "Show Sub-Title"

    def test_apostrophe_glues_possessive(self, manager):
        assert manager.clean_title_for_search("Dad’s House") == "Dads House"

    def test_ampersand_and_colon_become_spaces(self, manager):
        assert manager.clean_title_for_search("Billy & Molly: An Otter Love Story") == (
            "Billy Molly An Otter Love Story"
        )

    def test_collapses_multiple_spaces(self, manager):
        assert manager.clean_title_for_search("Too  Many   Spaces") == "Too Many Spaces"

    def test_strips_leading_trailing_spaces(self, manager):
        assert manager.clean_title_for_search("  Padded  ") == "Padded"

    def test_plain_title_unchanged(self, manager):
        assert manager.clean_title_for_search("Normal Show Title") == "Normal Show Title"

    def test_apostrophe_removed(self, manager):
        assert manager.clean_title_for_search("Agatha Christie's Poirot") == "Agatha Christies Poirot"


class TestCreateRuleTemplate:
    def test_save_path_includes_category_and_title(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["savePath"] == str(Path.home() / "Torrents/Complete/AlexTV/My New Show")

    def test_torrent_params_save_path_matches_save_path(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["torrentParams"]["save_path"] == rule["savePath"]

    def test_use_auto_tmm_is_false(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["torrentParams"]["use_auto_tmm"] is False

    def test_assigned_category_is_alextv(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["assignedCategory"] == "AlexTV"
        assert rule["torrentParams"]["category"] == "AlexTV"

    def test_must_contain_has_1080_and_265(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert "1080" in rule["mustContain"]
        assert "265" in rule["mustContain"]

    def test_must_contain_uses_cleaned_title(self, manager):
        rule = manager.create_rule_template("It's My Show!")
        assert "Its My Show" in rule["mustContain"]

    def test_must_not_contain_has_required_terms(self, manager):
        rule = manager.create_rule_template("My New Show")
        terms = rule["mustNotContain"].split("|")
        assert "4K" in terms
        assert "2160" in terms
        assert "8K" in terms
        assert ".zip" in terms
        assert ".exe" in terms

    def test_affected_feeds(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert "https://eztv.re/ezrss.xml" in rule["affectedFeeds"]
        assert "https://myrss.org/eztv" in rule["affectedFeeds"]
        assert "https://www.torrentfunk.com/television/rss.xml" in rule["affectedFeeds"]
        assert len(rule["affectedFeeds"]) == 3

    def test_episode_filter(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["episodeFilter"] == "1x1-;"

    def test_tag_is_cleaned_title(self, manager):
        rule = manager.create_rule_template("It's My Show!")
        assert rule["torrentParams"]["tags"] == ["Its My Show"]

    def test_enabled_by_default(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["enabled"] is True

    def test_use_regex_is_false(self, manager):
        rule = manager.create_rule_template("My New Show")
        assert rule["useRegex"] is False

    def test_title_with_special_chars_in_save_path(self, manager):
        # Punctuation never reaches the save path - only the rule key keeps it
        rule = manager.create_rule_template("Agatha Christie's Poirot")
        assert rule["savePath"].endswith("Agatha Christies Poirot")

    def test_hyphen_preserved_in_save_path_and_must_contain(self, manager):
        rule = manager.create_rule_template("X-Men: The Animated Series")
        assert rule["savePath"].endswith("X-Men The Animated Series")
        assert rule["mustContain"] == "X-Men The Animated Series 1080 265"
        assert rule["torrentParams"]["tags"] == ["X-Men The Animated Series"]


class TestCreateFilmRuleTemplate:
    def test_assigned_category_is_films(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["assignedCategory"] == "Films"
        assert rule["torrentParams"]["category"] == "Films"

    def test_save_path_includes_films_category_and_title(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["savePath"] == str(Path.home() / "Torrents/Complete/Films/Some Great Film")

    def test_torrent_params_save_path_matches_save_path(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["torrentParams"]["save_path"] == rule["savePath"]

    def test_use_auto_tmm_is_false(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["torrentParams"]["use_auto_tmm"] is False

    def test_must_contain_has_1080_and_265(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert "1080" in rule["mustContain"]
        assert "265" in rule["mustContain"]

    def test_must_contain_uses_cleaned_title(self, manager):
        rule = manager.create_film_rule_template("It's a Film!")
        assert "Its a Film" in rule["mustContain"]

    def test_must_not_contain_has_required_terms(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        terms = rule["mustNotContain"].split("|")
        assert "4K" in terms
        assert "2160" in terms
        assert "8K" in terms
        assert ".zip" in terms
        assert ".exe" in terms

    def test_affected_feeds_are_film_feeds(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert "https://www.torrentfunk.com/movies/rss.xml" in rule["affectedFeeds"]
        assert "https://yts.pw/rss/0/all/all/0/all" in rule["affectedFeeds"]
        assert len(rule["affectedFeeds"]) == 2

    def test_no_tv_feeds_in_film_rule(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert "eztv" not in " ".join(rule["affectedFeeds"])
        assert "television" not in " ".join(rule["affectedFeeds"])
        assert "horror" not in " ".join(rule["affectedFeeds"])

    def test_default_tag_is_guardian_annual_film(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["torrentParams"]["tags"] == ["Guardian Annual Film"]

    def test_custom_tag_is_applied(self, manager):
        rule = manager.create_film_rule_template("Some Great Film", tag="My Custom Tag")
        assert rule["torrentParams"]["tags"] == ["My Custom Tag"]

    def test_episode_filter_is_empty(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["episodeFilter"] == ""

    def test_enabled_by_default(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["enabled"] is True

    def test_use_regex_is_false(self, manager):
        rule = manager.create_film_rule_template("Some Great Film")
        assert rule["useRegex"] is False

    def test_title_with_special_chars_in_save_path(self, manager):
        rule = manager.create_film_rule_template("Schindler's List")
        assert rule["savePath"].endswith("Schindlers List")

    def test_hyphen_preserved_in_film_save_path(self, manager):
        rule = manager.create_film_rule_template("Spider-Man: Homecoming")
        assert rule["savePath"].endswith("Spider-Man Homecoming")
        assert rule["mustContain"] == "Spider-Man Homecoming 1080 265"


class TestCheckExistingRules:
    def test_exact_match_found(self, manager):
        rules = {"Existing Show": {}, "Other Show": {}}
        matches = manager.check_existing_rules("Existing Show", rules)
        assert len(matches) == 1
        assert "Exact" in matches[0]

    def test_no_match(self, manager):
        rules = {"Existing Show": {}}
        matches = manager.check_existing_rules("New Show", rules)
        assert matches == []

    def test_partial_match_not_returned(self, manager):
        rules = {"Existing Show Extended": {}}
        matches = manager.check_existing_rules("Existing Show", rules)
        assert matches == []

    def test_case_insensitive_match(self, manager):
        rules = {"existing show": {}}
        matches = manager.check_existing_rules("Existing Show", rules)
        assert len(matches) == 1


class TestLoadAndSaveRules:
    def test_load_returns_dict(self, manager):
        rules = manager.load_rules()
        assert isinstance(rules, dict)
        assert "Existing Show" in rules

    def test_save_and_reload(self, manager):
        rules = manager.load_rules()
        rules["Brand New Show"] = {"mustContain": "Brand New Show 1080"}
        manager.save_rules(rules)

        reloaded = manager.load_rules()
        assert "Brand New Show" in reloaded
        assert reloaded["Brand New Show"]["mustContain"] == "Brand New Show 1080"

    def test_save_preserves_existing_rules(self, manager):
        rules = manager.load_rules()
        rules["Extra Show"] = {}
        manager.save_rules(rules)

        reloaded = manager.load_rules()
        assert "Existing Show" in reloaded
        assert "Another Show" in reloaded
        assert "Extra Show" in reloaded

    def test_load_missing_file_raises(self, tmp_path):
        from app.qbittorrent_rules import QBittorrentRulesManager
        m = QBittorrentRulesManager(rules_file_path=str(tmp_path / "nonexistent.json"))
        with pytest.raises(Exception):
            m.load_rules()


class TestBackupRules:
    def test_backup_creates_snapshot_directory(self, manager):
        snapshot = manager.backup_rules()
        assert snapshot.exists()
        assert snapshot.is_dir()

    def test_backup_snapshot_contains_rules_gz(self, manager):
        snapshot = manager.backup_rules()
        rules_gz = snapshot / "download_rules.json.gz"
        assert rules_gz.exists()

    def test_backup_rules_gz_is_valid_gzip(self, manager):
        snapshot = manager.backup_rules()
        rules_gz = snapshot / "download_rules.json.gz"
        with gzip.open(rules_gz, "rb") as f:
            content = json.loads(f.read())
        assert "Existing Show" in content

    def test_backup_missing_rules_file_raises(self, tmp_path):
        from app.qbittorrent_rules import QBittorrentRulesManager
        m = QBittorrentRulesManager(rules_file_path=str(tmp_path / "nonexistent.json"))
        with pytest.raises(FileNotFoundError):
            m.backup_rules()

    def test_old_backups_cleaned_up(self, manager):
        # Create 12 snapshots — should keep only 10
        for _ in range(12):
            manager.backup_rules()
        snapshots = [d for d in manager.backup_dir.iterdir() if d.is_dir()]
        assert len(snapshots) <= 10
