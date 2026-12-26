from uuid import UUID

from fastapi import APIRouter, status

from app.schemas.case import CaseCreate, CaseIntake, CaseState
from app.services import cases

router = APIRouter()


@router.post("/cases", response_model=CaseState, status_code=status.HTTP_201_CREATED)
def create_case(_: CaseCreate) -> CaseState:
    return cases.create_case()


@router.patch("/cases/{case_id}/intake", response_model=CaseState)
def save_intake(case_id: UUID, intake: CaseIntake) -> CaseState:
    return cases.save_intake(case_id, intake)
