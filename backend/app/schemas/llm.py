from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LLMMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=20000)


class LLMRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = Field(min_length=1, max_length=200)
    messages: list[LLMMessage] = Field(min_length=1)
    prompt_version: str = Field(min_length=1, max_length=100)
    response_schema: Literal["case_extraction", "grounded_report"] = "case_extraction"
    temperature: float = Field(default=0.0, ge=0, le=2)
    max_tokens: int = Field(default=2048, ge=1, le=8192)
    reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"] | None = (
        "none"
    )


class ExtractedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    feature_code: str = Field(pattern=r"^E_\d+(?:_@_.+)?$")
    label: str = Field(min_length=1, max_length=150)
    value: Literal["yes", "no", "unknown"]
    duration: str | None = Field(default=None, max_length=100)


class CaseExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    schema_version: Literal["1.0"] = "1.0"
    findings: list[ExtractedFinding] = Field(default_factory=list, max_length=100)
    initial_diagnosis: str | None = Field(default=None, max_length=150)
    red_flags: list[str] = Field(default_factory=list, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("findings")
    @classmethod
    def reject_duplicates(cls, findings: list[ExtractedFinding]) -> list[ExtractedFinding]:
        if len({item.feature_code for item in findings}) != len(findings):
            raise ValueError("Satu evidence hanya boleh muncul sekali.")
        return findings


class LLMResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_version: str = Field(min_length=1, max_length=100)
    prompt_version: str = Field(min_length=1, max_length=100)
    extraction: CaseExtraction
    provider_request_id: str | None = Field(default=None, max_length=200)
