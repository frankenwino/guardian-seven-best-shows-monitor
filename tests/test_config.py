"""Unit tests for Config secret loading and startup validation."""

import logging
import os
from pathlib import Path

from app.config import Config

REPO_ROOT = Path(__file__).parent.parent
CONFIG_INI = REPO_ROOT / "config.ini"

SECRET_KEYS = ("DISCORD_WEBHOOK_URL", "GUARDIAN_API_KEY")


def _scrub_secret_env():
    """Remove secret env vars set by dotenv during a test (keeps runs isolated)."""
    for key in SECRET_KEYS:
        os.environ.pop(key, None)


class TestGuardianApiKey:
    def test_loads_key_from_env_file(self, tmp_path, monkeypatch):
        env_file = tmp_path / ".env"
        env_file.write_text("GUARDIAN_API_KEY=config-loaded-key\n")
        _scrub_secret_env()
        try:
            cfg = Config(config_path=str(CONFIG_INI), env_path=str(env_file))
            assert cfg.guardian_api_key == "config-loaded-key"
            assert cfg.is_guardian_api_configured() is True
            assert cfg.get_summary()["guardian_api_configured"] is True
            assert "api_configured" in str(cfg)
        finally:
            _scrub_secret_env()

    def test_missing_key_warns_and_reports_unconfigured(self, tmp_path, caplog):
        env_file = tmp_path / ".env"
        env_file.write_text("DISCORD_WEBHOOK_URL=https://discord.example/hook\n")
        _scrub_secret_env()
        try:
            with caplog.at_level(logging.WARNING):
                cfg = Config(config_path=str(CONFIG_INI), env_path=str(env_file))
            assert cfg.guardian_api_key is None
            assert cfg.is_guardian_api_configured() is False
            assert cfg.get_summary()["guardian_api_configured"] is False
            assert any(
                "GUARDIAN_API_KEY" in record.message for record in caplog.records
            )
        finally:
            _scrub_secret_env()
