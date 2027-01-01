import re

from app.schemas.case import CaseIntake

_REDACTION_RULES = (
    (
        re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
        "[EMAIL]",
    ),
    (re.compile(r"(?<!\d)\d{16}(?!\d)"), "[ID]"),
    (
        re.compile(
            r"\b(?:no\.?\s*(?:rm|rekam\s+medis)|nomor\s+rekam\s+medis)"
            r"\s*[:\-]?\s*[A-Z0-9-]+",
            re.IGNORECASE,
        ),
        "[MEDICAL_RECORD]",
    ),
    (
        re.compile(r"(?<!\d)(?:\+62|62|0)\d[\d\s().-]{7,14}\d(?!\d)"),
        "[PHONE]",
    ),
    (
        re.compile(
            r"\b(?:nama\s+(?:saya|pasien)|atas\s+nama|drg?\.?)"
            r"\s*[:\-]?\s*[^,;\n;.!?]+",
            re.IGNORECASE,
        ),
        "[NAME]",
    ),
    (
        re.compile(r"\btanggal\s+lahir\s*[:\-]?\s*[^,;\n;.!?]+", re.IGNORECASE),
        "[BIRTH_DATE]",
    ),
    (
        re.compile(r"\balamat(?:\s+(?:saya|pasien))?\s*[:\-]?\s*[^,;\n;.!?]+", re.IGNORECASE),
        "[ADDRESS]",
    ),
)
_OPTIONAL_TEXT_FIELDS = (
    "medical_history",
    "medications",
    "exam_results",
    "initial_diagnosis",
    "initial_diagnosis_when",
)


def deidentify_text(text: str) -> str:
    result = text
    for pattern, replacement in _REDACTION_RULES:
        result = pattern.sub(replacement, result)
    return result


def deidentify_intake(intake: CaseIntake) -> CaseIntake:
    updates = {"story": deidentify_text(intake.story)}
    for name in _OPTIONAL_TEXT_FIELDS:
        value = getattr(intake, name)
        updates[name] = deidentify_text(value) if value is not None else None
    return intake.model_copy(update=updates)
