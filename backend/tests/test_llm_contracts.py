import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.llm_config import LLMProviderConfig
from app.schemas.llm import CaseExtraction, LLMRequest, LLMResponse


def test_llm_request_validates_prompt_and_rejects_unknown_fields():
    request = LLMRequest(
        model="Qwen/Qwen4-35B-A3B",
        messages=[{"role": "user", "content": "Batuk dua hari."}],
        prompt_version="prompt-v1",
    )

    assert request.response_schema == "case_extraction"
    assert request.temperature == 0.0
    assert request.max_tokens == 2048
    assert request.reasoning_effort == "none"
    with pytest.raises(ValidationError):
        LLMRequest(
            model="Qwen/Qwen4-35B-A3B",
            messages=[{"role": "user", "content": "Batuk"}],
            prompt_version="prompt-v1",
            reasoning_effort="adaptive",
        )
    with pytest.raises(ValidationError):
        LLMRequest(
            model="Qwen/Qwen4-35B-A3B",
            messages=[{"role": "user", "content": "Batuk"}],
            prompt_version="prompt-v1",
            api_key="should-not-be-accepted",
        )


def test_case_extraction_accepts_structured_findings():
    extraction = CaseExtraction(
        findings=[
            {
                "feature_code": "E_54_@_V_161",
                "label": "Nyeri",
                "value": "yes",
                "duration": "2 hari",
            }
        ],
        initial_diagnosis="Bronchitis",
        red_flags=[],
        notes="Kasus sintetis",
    )

    assert extraction.schema_version == "1.0"
    assert extraction.findings[0].feature_code == "E_54_@_V_161"
    assert extraction.initial_diagnosis == "Bronchitis"


def test_case_extraction_rejects_duplicate_findings_and_invalid_code():
    finding = {
        "feature_code": "E_201",
        "label": "Batuk",
        "value": "yes",
    }
    with pytest.raises(ValidationError, match="hanya boleh muncul sekali"):
        CaseExtraction(findings=[finding, finding])
    with pytest.raises(ValidationError):
        CaseExtraction(findings=[{**finding, "feature_code": "X_1"}])


def test_llm_response_contains_versioned_extraction():
    response = LLMResponse(
        model_version="qwen-v1",
        prompt_version="prompt-v1",
        extraction=CaseExtraction(findings=[]),
        provider_request_id="request-1",
    )

    assert response.model_version == "qwen-v1"
    assert response.prompt_version == "prompt-v1"
    assert response.extraction.findings == []


def test_provider_config_validates_settings_and_does_not_expose_key():
    settings = Settings(
        _env_file=None,
        llm_base_url="https://example.test/v1",
        llm_api_key=SecretStr("test-secret"),
    )

    config = LLMProviderConfig.from_settings(settings)

    assert config.has_credentials is True
    assert config.provider == "qwen"
    assert config.to_public_dict()["model"] == "Qwen/Qwen4-35B-A3B"
    assert "api_key" not in config.to_public_dict()
    assert "test-secret" not in str(config.to_public_dict())


def test_blank_provider_base_url_is_treated_as_unconfigured():
    config = LLMProviderConfig.from_settings(Settings(_env_file=None, llm_base_url=""))

    assert config.base_url is None
    assert config.has_credentials is False


def test_provider_config_rejects_invalid_provider_timeout_and_url():
    with pytest.raises(ValueError, match="qwen"):
        LLMProviderConfig.from_settings(Settings(_env_file=None, llm_provider="other"))
    with pytest.raises(ValueError, match="timeout"):
        LLMProviderConfig.from_settings(Settings(_env_file=None, llm_timeout_seconds=0))
    with pytest.raises(ValueError, match="HTTP"):
        LLMProviderConfig.from_settings(Settings(_env_file=None, llm_base_url="ftp://example.test"))
    with pytest.raises(ValueError, match="max retries"):
        LLMProviderConfig.from_settings(Settings(_env_file=None, llm_max_retries=-1))
