from uuid import UUID, uuid4

from test_extraction import COUGH, confirm, start_case
from test_intake import client

from app.services import cases, question_selection


def ask(case_id):
    return client.post(f"/api/v1/cases/{case_id}/questions/next")


def answer(case_id, question_id, value="yes"):
    url = f"/api/v1/cases/{case_id}/questions/{question_id}/answer"
    return client.post(url, json={"answer": value})


def confirmed_case(*findings):
    case_id, _ = start_case()
    confirm(case_id, [COUGH, *findings])
    return case_id


def test_questions_are_asked_one_by_one_until_finished():
    case_id = confirmed_case()
    codes = []
    while question := ask(case_id).json()["question"]:
        codes.append(question["feature_code"])
        assert question["order_no"] == len(codes)
        assert answer(case_id, question["question_id"], "unknown").json()["status"] == "question"

    assert codes == ["E_50", "E_41", "E_79"]
    assert ask(case_id).json()["status"] == "analysis"
    assert list(cases._answers[UUID(case_id)].values()) == ["unknown"] * 3


def test_unanswered_question_is_repeated_and_answer_can_be_corrected():
    case_id = confirmed_case()
    question = ask(case_id).json()["question"]
    assert ask(case_id).json()["question"] == question

    answer(case_id, question["question_id"], "yes")
    answer(case_id, question["question_id"], "no")
    assert cases._answers[UUID(case_id)] == {UUID(question["question_id"]): "no"}


def test_known_findings_are_not_asked_again():
    case_id = confirmed_case({"feature_code": "E_50", "label": "Berkeringat", "value": "yes"})

    assert ask(case_id).json()["question"]["feature_code"] == "E_41"


def test_changed_findings_restart_the_questions():
    case_id = confirmed_case()
    old = ask(case_id).json()["question"]["question_id"]
    answer(case_id, old)

    confirm(case_id, [COUGH])

    assert ask(case_id).json()["question"]["order_no"] == 1
    assert answer(case_id, old).json()["error"]["code"] == "QUESTION_NOT_FOUND"


def test_questions_need_confirmed_findings_and_a_valid_answer():
    case_id, _ = start_case()
    assert ask(case_id).status_code == 409
    assert ask(uuid4()).status_code == 404

    confirm(case_id, [COUGH])
    question_id = ask(case_id).json()["question"]["question_id"]
    assert answer(case_id, question_id, "maybe").status_code == 422


def test_red_flag_answer_stops_the_case_until_corrected(monkeypatch):
    monkeypatch.setattr(
        question_selection,
        "_SAMPLE_QUESTIONS",
        {"E_66": "Apakah Anda sesak napas berat?", "E_79": "Apakah Anda merokok?"},
    )
    case_id = confirmed_case()
    question = ask(case_id).json()["question"]
    assert question["red_flag"] is True

    assert answer(case_id, question["question_id"], "yes").json()["status"] == "safety_exit"
    assert ask(case_id).status_code == 409
    assert client.post(f"/api/v1/cases/{case_id}/analysis-runs").status_code == 409

    assert answer(case_id, question["question_id"], "no").json()["status"] == "question"
    assert ask(case_id).json()["question"]["red_flag"] is False


def test_findings_can_be_corrected_after_a_red_flag_answer(monkeypatch):
    monkeypatch.setattr(question_selection, "_SAMPLE_QUESTIONS", {"E_66": "Sesak napas berat?"})
    case_id = confirmed_case()
    answer(case_id, ask(case_id).json()["question"]["question_id"], "yes")

    assert confirm(case_id, [COUGH]).status_code == 200
    assert ask(case_id).json()["question"]["feature_code"] == "E_66"
