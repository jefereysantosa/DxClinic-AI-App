from fastapi import APIRouter, status

from app.schemas.case import CaseCreate, CaseCreated
from app.services import cases

router = APIRouter()


@router.post("/cases", response_model=CaseCreated, status_code=status.HTTP_201_CREATED)
def create_case(_: CaseCreate) -> CaseCreated:
    return cases.create_case()
