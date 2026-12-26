from uuid import UUID, uuid4

from app.core.errors import ApiError
from app.schemas.case import CaseIntake, CaseState, Finding, IntakeResult
from app.services.extraction import sample_findings

# shortcut: kasus hilang saat server berhenti, ganti dengan PostgreSQL saat model database dibuat.
_cases: dict[UUID, CaseState] = {}
_intakes: dict[UUID, CaseIntake] = {}
_findings: dict[UUID, list[Finding]] = {}


def create_case() -> CaseState:
    case = CaseState(case_id=uuid4(), status="intake")
    _cases[case.case_id] = case
    return case


def _get_case(case_id: UUID) -> CaseState:
    if case_id not in _cases:
        raise ApiError(404, "CASE_NOT_FOUND", "Kasus tidak ditemukan.")
    return _cases[case_id]


def save_intake(case_id: UUID, intake: CaseIntake) -> IntakeResult:
    _get_case(case_id)
    _intakes[case_id] = intake
    _findings[case_id] = [] if intake.red_flags else sample_findings()
    status = "safety_exit" if intake.red_flags else "review"
    _cases[case_id] = CaseState(case_id=case_id, status=status)
    return IntakeResult(case_id=case_id, status=status, findings=_findings[case_id])


def confirm_findings(case_id: UUID, findings: list[Finding]) -> CaseState:
    if _get_case(case_id).status not in ("review", "analysis"):
        raise ApiError(409, "INVALID_STATE", "Keluhan dan tanda bahaya belum selesai diperiksa.")
    _findings[case_id] = findings
    _cases[case_id] = CaseState(case_id=case_id, status="analysis")
    return _cases[case_id]
