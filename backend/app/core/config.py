"""환경변수를 타입이 있는 실행 설정으로 변환한다.

개발·테스트·운영의 차이는 코드 분기가 아니라 이 설정 객체로 표현한다. API 키와
서명 비밀값은 ``SecretStr``로 유지해 객체를 로그로 출력해도 원문이 새지 않게 한다.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """프로세스 전체에서 공유하는 검증된 환경 설정."""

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
    # 지도 탐색에서만 사용하는 별도 가맹점 DB 읽기 API다. 결제·정책 원장이나
    # 합성 활동 워커는 이 연계를 참조하지 않는다.
    map_merchant_ledger_enabled: bool = False
    map_merchant_ledger_base_url: str = "http://merchant-ledger-api:8100"
    map_merchant_ledger_source_system: str = "SBDC_COMMERCIAL_DISTRICT"
    map_merchant_ledger_timeout_seconds: float = Field(default=2.5, ge=0.5, le=10)
    naver_maps_client_id: str = ""
    naver_maps_client_secret: SecretStr = SecretStr("")

    @property
    def allowed_host_list(self) -> list[str]:
        """쉼표 설정을 TrustedHostMiddleware가 요구하는 목록으로 바꾼다."""

        return [part.strip() for part in self.allowed_hosts.split(",") if part.strip()]

    @property
    def komsco_emd_code_list(self) -> list[str]:
        """공공데이터 동기화 대상 법정동 코드를 빈 값 없이 분리한다."""

        return [part.strip() for part in self.komsco_sync_emd_codes.split(",") if part.strip()]

    @property
    def is_production(self) -> bool:
        """운영에서만 허용하거나 금지할 동작의 명시적 판정값."""

        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """환경변수 해석을 프로세스 시작 후 한 번만 수행한다."""

    return Settings()
