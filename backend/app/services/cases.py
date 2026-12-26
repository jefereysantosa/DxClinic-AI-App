from uuid import uuid4

from app.schemas.case import CaseCreated

# shortcut: kasus hilang saat server berhenti, ganti dengan PostgreSQL saat model database dibuat.
_cases: dict[str, CaseCreated] = {}


def create_case() -> CaseCreated:
    case = CaseCreated(case_id=uuid4(), status="intake")
    _cases[str(case.case_id)] = case
    return case
