from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DXCLINIC_",
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "DxClinic API"
    version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://dxclinic:dxclinic_local@localhost:5432/dxclinic"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8080"])
    llm_provider: str = "qwen"
    llm_model: str = "Qwen/Qwen4-35B-A3B"
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 3
    llm_retry_backoff_seconds: float = 0.5
    baseline_model_path: str = "artifacts/models/naive-bayes-v1/model.joblib"
    uncertainty_gate_path: str = "artifacts/models/uncertainty-gate-v1/uncertainty_gate.joblib"
    dual_pass_active_model_path: str = "artifacts/models/dual-pass-active-v1/active_learning.joblib"
    corpus_manifest_path: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
