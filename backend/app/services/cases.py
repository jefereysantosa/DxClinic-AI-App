from uuid import UUID, uuid4

from app.core.errors import ApiError
from app.schemas.case import (
    AnalysisRun,
    Answer,
    AnsweredQuestion,
    CaseIntake,
    CaseState,
    Finding,
    IntakeResult,
    NextQuestion,
    Question,
)
from app.schemas.report import GroundedReportContext, GroundedSecondOpinionBrief
from app.services.case_extraction import CaseExtractor
from app.services.case_reports import CaseReportService
from app.services.learning_core import get_learning_core
from app.services.question_selection import next_sample_question

# shortcut: kasus hilang saat server berhenti, ganti dengan PostgreSQL saat model database dibuat.
_cases: dict[UUID, CaseState] = {}
_intakes: dict[UUID, CaseIntake] = {}
_findings: dict[UUID, list[Finding]] = {}
_questions: dict[UUID, list[Question]] = {}
_answers: dict[UUID, dict[UUID, Answer]] = {}


def create_case() -> CaseState:
    case = CaseState(case_id=uuid4(), status="intake")
    _cases[case.case_id] = case
    return case


def _get_case(case_id: UUID) -> CaseState:
    if case_id not in _cases:
        raise ApiError(404, "CASE_NOT_FOUND", "Kasus tidak ditemukan.")
    return _cases[case_id]


def _clear_questions(case_id: UUID) -> None:
    # Pertanyaan dipilih dari gejala, jadi harus diulang saat gejalanya berubah.
    _questions[case_id] = []
    _answers[case_id] = {}


def save_intake(case_id: UUID, intake: CaseIntake, extractor: CaseExtractor) -> IntakeResult:
    _get_case(case_id)
    findings = [] if intake.red_flags else extractor.extract(intake)
    _intakes[case_id] = intake
    _findings[case_id] = findings
    _clear_questions(case_id)
    status = "safety_exit" if intake.red_flags else "review"
    _cases[case_id] = CaseState(case_id=case_id, status=status)
    return IntakeResult(case_id=case_id, status=status, findings=_findings[case_id])


def confirm_findings(case_id: UUID, findings: list[Finding]) -> CaseState:
    # Tanda bahaya dari jawaban boleh diperbaiki lewat gejala, karena pertanyaannya diulang.
    if _get_case(case_id).status == "intake" or _intakes[case_id].red_flags:
        raise ApiError(409, "INVALID_STATE", "Keluhan dan tanda bahaya belum selesai diperiksa.")
    _findings[case_id] = findings
    _clear_questions(case_id)
    _cases[case_id] = CaseState(case_id=case_id, status="analysis")
    return _cases[case_id]


def next_question(case_id: UUID) -> NextQuestion:
    if _get_case(case_id).status not in ("analysis", "question"):
        raise ApiError(409, "INVALID_STATE", "Gejala belum dikonfirmasi.")
    asked = _questions[case_id]
    if asked and asked[-1].question_id not in _answers[case_id]:
        question = asked[-1]
    else:
        known = {item.feature_code for item in [*_findings[case_id], *asked]}
        question = None
        if selected := next_sample_question(known):
            code, text = selected
            question = Question(
                question_id=uuid4(), order_no=len(asked) + 1, feature_code=code, text=text
            )
            asked.append(question)
    status = "question" if question else "analysis"
    _cases[case_id] = CaseState(case_id=case_id, status=status)
    return NextQuestion(case_id=case_id, status=status, question=question)


def answer_question(case_id: UUID, question_id: UUID, answer: Answer) -> CaseState:
    _get_case(case_id)
    if not any(item.question_id == question_id for item in _questions.get(case_id, [])):
        raise ApiError(404, "QUESTION_NOT_FOUND", "Pertanyaan tidak ditemukan.")
    _answers[case_id][question_id] = answer
    is_emergency = any(
        item.red_flag and _answers[case_id].get(item.question_id) == "yes"
        for item in _questions[case_id]
    )
    status = "safety_exit" if is_emergency else "question"
    _cases[case_id] = CaseState(case_id=case_id, status=status)
    return _cases[case_id]


def run_analysis(case_id: UUID) -> AnalysisRun:
    if _get_case(case_id).status not in ("analysis", "done", "abstained"):
        raise ApiError(409, "INVALID_STATE", "Pertanyaan lanjutan belum selesai.")
    answers = {
        item.feature_code: _answers[case_id][item.question_id] for item in _questions[case_id]
    }
    result = get_learning_core().analyse(
        age=_intakes[case_id].age,
        sex=_intakes[case_id].sex,
        findings=_findings[case_id],
        answers=answers,
        initial_diagnosis=_intakes[case_id].initial_diagnosis,
    )
    if result.uncertainty is not None:
        status = "abstained" if result.uncertainty.abstained else "done"
    else:
        status = "done" if result.differentials else "abstained"
    _cases[case_id] = CaseState(case_id=case_id, status=status)
    return AnalysisRun(case_id=case_id, status=status, **dict(result))


def second_opinion_brief(
    case_id: UUID, report_service: CaseReportService
) -> GroundedSecondOpinionBrief:
    # Dihitung ulang dari data yang sama, jadi isinya selalu cocok dengan layar hasil.
    analysis = run_analysis(case_id)
    answers = [
        AnsweredQuestion(text=item.text, answer=_answers[case_id][item.question_id])
        for item in _questions[case_id]
    ]
    context = GroundedReportContext(
        intake=_intakes[case_id],
        findings=_findings[case_id],
        answers=answers,
        analysis=analysis,
    )
    grounded_report = report_service.generate(context)
    return GroundedSecondOpinionBrief(
        case_id=case_id,
        status=analysis.status,
        intake=_intakes[case_id],
        findings=_findings[case_id],
        answers=answers,
        analysis=analysis.model_dump(exclude={"case_id", "status"}),
        grounded_report_status="ready" if grounded_report else "not_configured",
        grounded_report=grounded_report,
    )
