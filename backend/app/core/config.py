from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_version: str = "dev"
    app_secret: str = "development-only-secret-change-me"
    event_hmac_secret: str = "development-only-hmac-change-me"
    database_url: str = "sqlite+aiosqlite:///./kbreturn.db"
    redis_url: str = "redis://localhost:6379/0"
    public_app_url: str = "http://localhost:3000"
    allowed_hosts: str = "localhost,127.0.0.1,testserver"
    demo_mode: bool = True
    synthetic_activity_enabled: bool = False
    synthetic_activity_interval_seconds: int = Field(default=20, ge=5, le=3600)
    synthetic_activity_max_sessions: int = Field(default=20, ge=1, le=200)
    llm_enabled: bool = False
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout_seconds: float = 4.0
    komsco_api_base_url: str = "https://apis.data.go.kr/B190001/cardFranchisesV3"
    komsco_service_key: SecretStr = SecretStr("")
    komsco_sync_enabled: bool = False
    komsco_sync_provider_code: str = "I0000004"
    komsco_sync_criterion_date: str = "20230601"
    komsco_sync_emd_codes: str = "11680108"
    komsco_sync_per_page: int = 500
    komsco_sync_max_pages: int = 20
    naver_maps_client_id: str = ""
    naver_maps_client_secret: SecretStr = SecretStr("")

    @property
    def allowed_host_list(self) -> list[str]:
        return [part.strip() for part in self.allowed_hosts.split(",") if part.strip()]

    @property
    def komsco_emd_code_list(self) -> list[str]:
        return [part.strip() for part in self.komsco_sync_emd_codes.split(",") if part.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
