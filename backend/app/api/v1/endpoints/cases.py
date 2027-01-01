from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.schemas.case import (
    AnalysisRun,
    CaseCreate,
    CaseIntake,
    CaseState,
    ExtractionUpdate,
    IntakeResult,
    NextQuestion,
    QuestionAnswer,
)
from app.schemas.report import GroundedSecondOpinionBrief
from app.services import cases
from app.services.case_extraction import CaseExtractor, get_case_extractor
from app.services.case_reports import CaseReportService, get_case_report_service

router = APIRouter()


@router.post("/cases", response_model=CaseState, status_code=status.HTTP_201_CREATED)
def create_case(_: CaseCreate) -> CaseState:
    return cases.create_case()


@router.patch("/cases/{case_id}/intake", response_model=IntakeResult)
def save_intake(
    case_id: UUID,
    intake: CaseIntake,
    extractor: Annotated[CaseExtractor, Depends(get_case_extractor)],
) -> IntakeResult:
    return cases.save_intake(case_id, intake, extractor)


@router.put("/cases/{case_id}/extraction", response_model=CaseState)
def confirm_findings(case_id: UUID, update: ExtractionUpdate) -> CaseState:
    return cases.confirm_findings(case_id, update.findings)


@router.post("/cases/{case_id}/questions/next", response_model=NextQuestion)
def next_question(case_id: UUID) -> NextQuestion:
    return cases.next_question(case_id)


@router.post("/cases/{case_id}/questions/{question_id}/answer", response_model=CaseState)
def answer_question(case_id: UUID, question_id: UUID, body: QuestionAnswer) -> CaseState:
    return cases.answer_question(case_id, question_id, body.answer)


@router.post(
    "/cases/{case_id}/analysis-runs",
    response_model=AnalysisRun,
    status_code=status.HTTP_201_CREATED,
)
def run_analysis(case_id: UUID) -> AnalysisRun:
    return cases.run_analysis(case_id)


@router.get("/cases/{case_id}/second-opinion-brief", response_model=GroundedSecondOpinionBrief)
def second_opinion_brief(
    case_id: UUID,
    report_service: Annotated[CaseReportService, Depends(get_case_report_service)],
) -> GroundedSecondOpinionBrief:
    return cases.second_opinion_brief(case_id, report_service)
