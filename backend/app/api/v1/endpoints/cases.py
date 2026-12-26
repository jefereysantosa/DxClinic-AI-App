from uuid import UUID

from fastapi import APIRouter, status

from app.schemas.case import CaseCreate, CaseIntake, CaseState, ExtractionUpdate, IntakeResult
from app.services import cases

router = APIRouter()


@router.post("/cases", response_model=CaseState, status_code=status.HTTP_201_CREATED)
def create_case(_: CaseCreate) -> CaseState:
    return cases.create_case()


@router.patch("/cases/{case_id}/intake", response_model=IntakeResult)
def save_intake(case_id: UUID, intake: CaseIntake) -> IntakeResult:
    return cases.save_intake(case_id, intake)


@router.put("/cases/{case_id}/extraction", response_model=CaseState)
def confirm_findings(case_id: UUID, update: ExtractionUpdate) -> CaseState:
    return cases.confirm_findings(case_id, update.findings)
