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
    llm_model: str = "Qwen/Qwen4-35B-A3B"
    llm_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
