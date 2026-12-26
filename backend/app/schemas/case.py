from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OptionalText = Annotated[str, Field(min_length=1, max_length=1000)] | None


class CaseCreate(BaseModel):
    consent: Literal[True]


class CaseState(BaseModel):
    case_id: UUID
    status: Literal["intake"]


class CaseIntake(BaseModel):
    # Field asing ditolak agar data penting tidak hilang diam-diam.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    age: int = Field(ge=0, le=120)
    sex: Literal["male", "female"]
    story: str = Field(min_length=1, max_length=5000)
    medical_history: OptionalText = None
    medications: OptionalText = None
    exam_results: OptionalText = None
    initial_diagnosis: Annotated[str, Field(min_length=1, max_length=150)] | None = None
    initial_diagnosis_when: Annotated[str, Field(min_length=1, max_length=100)] | None = None
