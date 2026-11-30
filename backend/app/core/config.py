from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    secret_key: str = "dev-only-insecure-key"
    database_url: str = "sqlite:///./floodwatch.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    open_meteo_base_url: str = "https://api.open-meteo.com/v1"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1"
    open_meteo_api_key: str = ""
    http_timeout_seconds: float = 30
    weather_cache_seconds: int = 600
    refresh_interval_minutes: int = 30
    scheduler_enabled: bool = True
    demo_mode: bool = False
    alert_cooldown_hours: int = 6
    default_lat: float = 12.9716
    default_lon: float = 77.5946
    upload_dir: str = "./uploads"
    max_upload_mb: int = 5
    access_token_minutes: int = 120
    admin_email: str = ""
    admin_password: str = ""
    public_base_url: str = "http://localhost:8000"
    official_source_hosts: str = "imd.gov.in,ksndmc.org,karnataka.gov.in,bbmp.gov.in"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    sms_provider_url: str = ""
    sms_provider_token: str = ""

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.app_env == "production" and (s.secret_key in ("replace-with-long-random-string", "dev-only-insecure-key") or s.secret_key.startswith("dev-only") or len(s.secret_key.encode()) < 32):
        raise RuntimeError("SECRET_KEY must be set in production.")
    if s.app_env == "production" and s.demo_mode:
        raise RuntimeError("DEMO_MODE must be false in production.")
    Path(s.upload_dir).mkdir(parents=True, exist_ok=True)
    return s
