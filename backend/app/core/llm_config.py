from dataclasses import dataclass
from urllib.parse import urlparse

from pydantic import SecretStr

from app.core.config import Settings


@dataclass(frozen=True)
class LLMProviderConfig:
    provider: str
    model: str
    base_url: str | None
    api_key: SecretStr | None
    timeout_seconds: float
    max_retries: int
    retry_backoff_seconds: float

    @classmethod
    def from_settings(cls, settings: Settings) -> "LLMProviderConfig":
        if settings.llm_provider != "qwen":
            raise ValueError("Provider LLM yang didukung saat ini hanya qwen.")
        if not settings.llm_model.strip():
            raise ValueError("Model LLM wajib diisi.")
        base_url = settings.llm_base_url.strip() if settings.llm_base_url else None
        if base_url == "":
            base_url = None
        if base_url is not None:
            parsed = urlparse(base_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("LLM base URL harus menggunakan HTTP atau HTTPS.")
        if settings.llm_timeout_seconds <= 0:
            raise ValueError("LLM timeout harus lebih besar dari nol.")
        if settings.llm_max_retries < 0:
            raise ValueError("LLM max retries tidak boleh negatif.")
        if settings.llm_retry_backoff_seconds <= 0:
            raise ValueError("LLM retry backoff harus lebih besar dari nol.")
        return cls(
            provider=settings.llm_provider,
            model=settings.llm_model,
            base_url=base_url,
            api_key=settings.llm_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            retry_backoff_seconds=settings.llm_retry_backoff_seconds,
        )

    @property
    def has_credentials(self) -> bool:
        return self.api_key is not None and bool(self.api_key.get_secret_value().strip())

    def to_public_dict(self) -> dict[str, str | int | float | None]:
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "retry_backoff_seconds": self.retry_backoff_seconds,
        }
