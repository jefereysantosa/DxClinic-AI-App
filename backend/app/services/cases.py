from uuid import UUID, uuid4

from app.core.errors import ApiError
from app.schemas.case import CaseIntake, CaseState

# shortcut: kasus hilang saat server berhenti, ganti dengan PostgreSQL saat model database dibuat.
_cases: dict[UUID, CaseState] = {}
_intakes: dict[UUID, CaseIntake] = {}


def create_case() -> CaseState:
    case = CaseState(case_id=uuid4(), status="intake")
    _cases[case.case_id] = case
    return case


def save_intake(case_id: UUID, intake: CaseIntake) -> CaseState:
    case = _cases.get(case_id)
    if case is None:
        raise ApiError(404, "CASE_NOT_FOUND", "Kasus tidak ditemukan.")
    _intakes[case_id] = intake
    return case
