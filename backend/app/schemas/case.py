from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class CaseCreate(BaseModel):
    consent: Literal[True]


class CaseCreated(BaseModel):
    case_id: UUID
    status: Literal["intake"]
