from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

OptionalText = Annotated[str, Field(min_length=1, max_length=1000)] | None


RedFlag = Literal[
    "severe_breathlessness",
    "severe_chest_pain",
    "heavy_blood_cough",
    "confusion_or_fainting",
]

# Pertanyaan DDXPlus yang artinya sama dengan tanda bahaya. Dasarnya di docs/data-and-safety.md.
RED_FLAG_EVIDENCE = frozenset({"E_66", "E_75", "E_14", "E_159", "E_43", "E_39"})


class CaseCreate(BaseModel):
    consent: Literal[True]


class CaseState(BaseModel):
    case_id: UUID
    status: Literal["intake", "review", "analysis", "question", "done", "abstained", "safety_exit"]


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Kode evidence DDXPlus, supaya langsung dikenali model.
    feature_code: str = Field(pattern=r"^E_\d+$")
    label: str = Field(min_length=1, max_length=150)
    value: Literal["yes", "no"]
    duration: Annotated[str, Field(min_length=1, max_length=100)] | None = None


class IntakeResult(CaseState):
    findings: list[Finding]


class ExtractionUpdate(BaseModel):
    findings: list[Finding] = Field(min_length=1, max_length=100)

    @field_validator("findings")
    @classmethod
    def reject_duplicates(cls, findings: list[Finding]) -> list[Finding]:
        if len({item.feature_code for item in findings}) < len(findings):
            raise ValueError("Satu gejala hanya boleh muncul sekali.")
        return findings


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
    # Wajib dikirim, agar kasus tidak bisa lanjut tanpa pemeriksaan tanda bahaya.
    red_flags: list[RedFlag]


class Question(BaseModel):
    question_id: UUID
    order_no: int
    feature_code: str
    text: str

    @computed_field
    @property
    def red_flag(self) -> bool:
        return self.feature_code in RED_FLAG_EVIDENCE


class NextQuestion(CaseState):
    question: Question | None


Answer = Literal["yes", "no", "unknown"]


class QuestionAnswer(BaseModel):
    answer: Answer


class Differential(BaseModel):
    disease: str
    score: float
    evidence_for: list[str]
    evidence_against: list[str]


class Reflection(BaseModel):
    disease: str
    blinded: float
    anchored: float
    delta: float | None = None


class PredictionSetResult(BaseModel):
    labels: list[str]
    size: int
    alpha: float
    threshold: float


class OODResult(BaseModel):
    score: float
    threshold: float
    status: Literal["in_distribution", "out_of_distribution"]
    model_version: str | None = None
    calibration_version: str | None = None


class UncertaintyResult(BaseModel):
    prediction_set: PredictionSetResult | None
    ood: OODResult | None
    abstained: bool
    reason: (
        Literal[
            "out_of_distribution",
            "empty_prediction_set",
            "prediction_set_too_large",
        ]
        | None
    )
    model_version: str
    calibration_version: str


class Provenance(BaseModel):
    model_version: str


class AnalysisResult(BaseModel):
    differentials: list[Differential]
    reflection: list[Reflection] | None
    uncertainty: UncertaintyResult | None = None
    provenance: Provenance


class AnalysisRun(CaseState, AnalysisResult):
    pass


class AnsweredQuestion(BaseModel):
    text: str
    answer: Answer


class SecondOpinionBrief(CaseState):
    intake: CaseIntake
    findings: list[Finding]
    answers: list[AnsweredQuestion]
    analysis: AnalysisResult
