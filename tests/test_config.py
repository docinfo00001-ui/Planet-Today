import pytest

from planet_today.config import Settings


def test_defaults_are_safe(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    settings = Settings.from_env()

    assert settings.app_env == "development"
    assert settings.log_level == "INFO"


def test_valid_values_are_normalized(monkeypatch):
    monkeypatch.setenv("APP_ENV", "TESTING")
    monkeypatch.setenv("LOG_LEVEL", "warning")

    settings = Settings.from_env()

    assert settings.app_env == "testing"
    assert settings.log_level == "WARNING"


def test_invalid_environment_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "public")
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    with pytest.raises(ValueError, match="APP_ENV"):
        Settings.from_env()


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("LOG_LEVEL", "TRACE")

    with pytest.raises(ValueError, match="LOG_LEVEL"):
        Settings.from_env()
