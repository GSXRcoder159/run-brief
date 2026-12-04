import pytest

from payhook.settings import BANK_PRODUCTION_URL, BANK_SANDBOX_URL, Settings, load_settings


def test_defaults_use_production_bank():
    assert Settings().bank_base_url == BANK_PRODUCTION_URL


def test_sandbox_env():
    assert Settings(bank_env="sandbox").bank_base_url == BANK_SANDBOX_URL


def test_override_wins():
    settings = Settings(bank_env="sandbox", bank_base_url_override="http://localhost:9999")
    assert settings.bank_base_url == "http://localhost:9999"


def test_unknown_env_is_an_error():
    with pytest.raises(ValueError, match="unknown bank environment"):
        Settings(bank_env="staging").bank_base_url


def test_load_from_environment(monkeypatch):
    monkeypatch.setenv("PAYHOOK_DATABASE_PATH", "/var/lib/payhook/payhook.db")
    monkeypatch.setenv("PAYHOOK_BANK_ENV", "sandbox")
    monkeypatch.setenv("PAYHOOK_SIGNATURE_TOLERANCE_SECONDS", "60")
    monkeypatch.setenv("PAYHOOK_BANK_TIMEOUT_SECONDS", "2.5")
    settings = load_settings()
    assert settings.database_path == "/var/lib/payhook/payhook.db"
    assert settings.bank_base_url == BANK_SANDBOX_URL
    assert settings.signature_tolerance_seconds == 60
    assert settings.bank_timeout_seconds == 2.5


def test_empty_base_url_env_is_ignored(monkeypatch):
    monkeypatch.setenv("PAYHOOK_BANK_BASE_URL", "")
    monkeypatch.delenv("PAYHOOK_BANK_ENV", raising=False)
    assert load_settings().bank_base_url == BANK_PRODUCTION_URL


def test_secrets_not_in_repr():
    text = repr(Settings(bank_api_key="sk_live_secret", admin_token="tok_secret"))
    assert "sk_live_secret" not in text
    assert "tok_secret" not in text
