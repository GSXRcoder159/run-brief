"""Runtime configuration, read from ``PAYHOOK_*`` environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

BANK_PRODUCTION_URL = "https://api.halyardbank.example"
BANK_SANDBOX_URL = "https://sandbox.bank.invalid"


@dataclass(frozen=True)
class Settings:
    database_path: str = "payhook.db"
    webhook_secret: str = "whsec_dev_only"
    signature_tolerance_seconds: int = 300
    bank_env: str = "production"
    bank_production_url: str = BANK_PRODUCTION_URL
    bank_sandbox_url: str = BANK_SANDBOX_URL
    bank_base_url_override: str | None = None
    bank_api_key: str = field(default="", repr=False)
    bank_timeout_seconds: float = 10.0
    admin_token: str = field(default="admin_dev_only", repr=False)

    @property
    def bank_base_url(self) -> str:
        if self.bank_base_url_override:
            return self.bank_base_url_override
        if self.bank_env == "sandbox":
            return self.bank_sandbox_url
        if self.bank_env == "production":
            return self.bank_production_url
        raise ValueError(f"unknown bank environment: {self.bank_env!r}")


def _env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(f"PAYHOOK_{name}", default)


def load_settings() -> Settings:
    defaults = Settings()
    return Settings(
        database_path=_env("DATABASE_PATH", defaults.database_path),
        webhook_secret=_env("WEBHOOK_SECRET", defaults.webhook_secret),
        signature_tolerance_seconds=int(
            _env("SIGNATURE_TOLERANCE_SECONDS", str(defaults.signature_tolerance_seconds))
        ),
        bank_env=_env("BANK_ENV", defaults.bank_env),
        bank_production_url=_env("BANK_PRODUCTION_URL", defaults.bank_production_url),
        bank_sandbox_url=_env("BANK_SANDBOX_URL", defaults.bank_sandbox_url),
        bank_base_url_override=_env("BANK_BASE_URL") or None,
        bank_api_key=_env("BANK_API_KEY", ""),
        bank_timeout_seconds=float(_env("BANK_TIMEOUT_SECONDS", str(defaults.bank_timeout_seconds))),
        admin_token=_env("ADMIN_TOKEN", defaults.admin_token),
    )
