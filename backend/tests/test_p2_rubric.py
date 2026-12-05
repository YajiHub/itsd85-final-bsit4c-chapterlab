"""Stage P2-B tests: fill-in-the-blank deterministic grading and open-ended rubric grading."""

import json
from pathlib import Path

import pytest

from app.config import Settings
from app.generation.providers import ProviderUnavailable, StubProvider
from app.generation.rubric import grade_open_response
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import Question
from tests.factories import make_pack

LESSONS_URL = "/api/v1/lessons"
ATTEMPTS_URL = "/api/v1/attempts"

WEB_NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


def _create_lesson(client) -> str:
    r = client.post(LESSONS_URL, json={"title": "Web rendering strategies", "notes": WEB_NOTES})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _generate_pack(client, lesson_id: str, **payload) -> str:
    r = client.post(f"{LESSONS_URL}/{lesson_id}/generate", json={"part": 1, **payload})
    assert r.status_code == 201, r.text
    return r.json()["packId"]


def _start_attempt(client, pack_id: str) -> dict:
    r = client.post(ATTEMPTS_URL, json={"packId": pack_id})
    assert r.status_code == 201, r.text
    return r.json()


def _submit_text(client, attempt_id: str, item_id: str, text: str):
    return client.post(
        f"{ATTEMPTS_URL}/{attempt_id}/answers",
        json={"questionId": item_id, "answerText": text},
    )


def test_fill_in_the_blank_generation_and_deterministic_grading(student, db, owner):
    lesson_id = _create_lesson(student)
    pack_id = _generate_pack(student, lesson_id, questionFormat="fill_in_the_blank")
    attempt = _start_attempt(student, pack_id)

    items = attempt["items"]
    assert len(items) == 5
    for item in items:
        assert item["questionType"] == "fill_in_the_blank"
        assert item["choices"] == []
        assert "___" in item["prompt"]
        # No answer leak before answering
        assert item.get("feedback") is None
        assert "acceptedAnswers" not in item

    # Custom FIB question with alias: test exact, alias, case/whitespace insensitive, and wrong
    pack = make_pack(db, owner, title="Custom FIB pack")
    q = db.query(Question).filter(Question.pack_id == pack.id).order_by(Question.position).first()
    assert q is not None
    q.question_type = "fill_in_the_blank"
    q.prompt = "Fill in the blank: The powerhouse organelle is the ___."
    q.choices = []
    q.correct_choice = 0
    q.accepted_answers = ["Mitochondria", "Mitochondrion"]
    db.commit()

    custom_attempt = _start_attempt(student, str(pack.id))
    fib_item = custom_attempt["items"][0]
    assert fib_item["questionType"] == "fill_in_the_blank"
    assert fib_item.get("feedback") is None

    # Alias + mixed case + extra whitespace -> deterministic exact match
    resp = _submit_text(student, custom_attempt["id"], fib_item["id"], "  mItOcHoNdRiOn  ")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["item"]["isCorrect"] is True
    assert body["item"]["scoreFraction"] == 1.0
    assert body["item"]["feedback"]["acceptedAnswers"] == ["Mitochondria", "Mitochondrion"]

    # Wrong answer on generated pack item
    wrong_resp = _submit_text(student, attempt["id"], items[0]["id"], "totally unrelated term")
    assert wrong_resp.status_code == 200, wrong_resp.text
    wrong_body = wrong_resp.json()
    assert wrong_body["item"]["isCorrect"] is False
    assert wrong_body["item"]["scoreFraction"] == 0.0
    assert wrong_body["item"]["feedback"]["acceptedAnswers"]


@pytest.mark.parametrize("fmt", ["short_explanation", "worked_problem", "case_analysis"])
def test_rubric_formats_stub_generation_and_no_leak_before_answer(student, fmt):
    lesson_id = _create_lesson(student)
    pack_id = _generate_pack(student, lesson_id, questionFormat=fmt)
    attempt = _start_attempt(student, pack_id)

    items = attempt["items"]
    assert len(items) == 5
    for item in items:
        assert item["questionType"] == fmt
        assert item["choices"] == []
        assert item.get("feedback") is None
        assert item.get("rubricFeedback") is None
        assert item.get("aiGradingUncertain") is None
        assert "rubricPoints" not in item


def test_rubric_grading_high_partial_and_weak_scores(student):
    lesson_id = _create_lesson(student)
    pack_id = _generate_pack(
        student,
        lesson_id,
        questionFormats=["short_explanation", "worked_problem", "case_analysis"],
        questionCount=5,
    )
    attempt = _start_attempt(student, pack_id)
    items = attempt["items"]

    # Find one short_explanation item (3 rubric points in stub)
    se_item = next(i for i in items if i["questionType"] == "short_explanation")
    wp_item = next(i for i in items if i["questionType"] == "worked_problem")
    ca_item = next(i for i in items if i["questionType"] == "case_analysis")

    # 1. High score: covers all 3 rubric points (and > 300 chars to verify 2000-char limit!)
    strong_answer = (
        "First, HTML markup is delivered before client interactivity so the user sees content "
        "immediately. Next, JavaScript loads in the browser to attach event handlers to the "
        "existing DOM nodes. Finally, hydration makes server-rendered markup interactive without "
        "rebuilding the entire page from scratch, combining fast first paint with rich client "
        "behavior across subsequent navigations."
    )
    assert len(strong_answer) > 300
    r_high = _submit_text(student, attempt["id"], se_item["id"], strong_answer)
    assert r_high.status_code == 200, r_high.text
    high_item = r_high.json()["item"]
    assert high_item["isCorrect"] is True
    assert high_item["scoreFraction"] == 1.0
    assert high_item["aiGradingUncertain"] is False
    assert high_item["rubricFeedback"]
    assert high_item["feedback"]["rubricPoints"]
    assert len(high_item["feedback"]["rubricPoints"]) == 3
    assert high_item["feedback"]["aiGradingUncertain"] is False

    # 2. Partial credit (2 of 3 rubric points -> 0.6667 -> borderline -> uncertain=True)
    partial_answer = (
        "The marketing content changes infrequently, so we should select static site generation "
        "built at deploy time."
    )
    r_partial = _submit_text(student, attempt["id"], wp_item["id"], partial_answer)
    assert r_partial.status_code == 200, r_partial.text
    partial_item = r_partial.json()["item"]
    assert partial_item["isCorrect"] is False
    assert 0.4 <= partial_item["scoreFraction"] < 0.75
    assert partial_item["aiGradingUncertain"] is True
    assert partial_item["feedback"]["aiGradingUncertain"] is True
    assert partial_item["feedback"]["rubricFeedback"]
    assert len(partial_item["feedback"]["rubricPoints"]) == 3

    # 3. Weak response -> low score
    r_weak = _submit_text(student, attempt["id"], ca_item["id"], "I am not sure about this topic.")
    assert r_weak.status_code == 200, r_weak.text
    weak_item = r_weak.json()["item"]
    assert weak_item["isCorrect"] is False
    assert weak_item["scoreFraction"] == 0.0
    assert weak_item["feedback"]["rubricPoints"]


def test_rubric_grader_live_provider_and_offline_fallback():
    rubric = [
        "State that server-side rendering generates HTML per request",
        "Note that first paint is fast for users and crawlers",
    ]

    # Live provider returns valid JSON
    live_ok = StubProvider(
        output=json.dumps(
            {
                "scoreFraction": 0.9,
                "matchedPoints": rubric,
                "missingPoints": [],
                "feedback": "Accurate and complete explanation.",
                "uncertain": False,
            }
        ),
        name="mock-live",
        model="mock-model",
    )

    class FakeLiveProvider:
        name = "mock-live"
        model = "mock-model"

        def __init__(self, output):
            self._output = output

        def complete(self, messages):
            if isinstance(self._output, Exception):
                raise self._output
            return self._output

    live_settings = Settings(provider_mode="live")
    res_ok = grade_open_response(
        "Explain SSR.",
        WEB_NOTES,
        rubric,
        "SSR generates HTML per request for fast first paint.",
        settings=live_settings,
        providers=[FakeLiveProvider(live_ok.output)],
    )
    assert res_ok.is_correct is True
    assert res_ok.score_fraction == 0.9
    assert res_ok.uncertain is False
    assert res_ok.rubric_feedback == "Accurate and complete explanation."

    # Live provider fails -> falls back offline with uncertain=True
    res_fallback = grade_open_response(
        "Explain SSR.",
        WEB_NOTES,
        rubric,
        "Server-side rendering generates HTML per request and gives fast first paint for crawlers.",
        settings=live_settings,
        providers=[FakeLiveProvider(ProviderUnavailable("down"))],
    )
    assert res_fallback.is_correct is True
    assert res_fallback.score_fraction == 1.0
    assert res_fallback.uncertain is True
    assert "offline rubric matching" in res_fallback.rubric_feedback.lower()


def test_openapi_contains_p2_rubric_fields():
    spec_path = Path(__file__).resolve().parents[1] / "openapi.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    schemas = spec["components"]["schemas"]
    assert "rubricPoints" in schemas["InteractiveData"]["properties"]
    assert "rubricFeedback" in schemas["Feedback"]["properties"]
    assert "aiGradingUncertain" in schemas["Feedback"]["properties"]
    assert "rubricPoints" in schemas["Feedback"]["properties"]
    assert "rubricFeedback" in schemas["AttemptItemOut"]["properties"]
    assert "aiGradingUncertain" in schemas["AttemptItemOut"]["properties"]
    q_types = schemas["PackQuestion"]["properties"]["questionType"]["enum"]
    for expected in ("fill_in_the_blank", "short_explanation", "worked_problem", "case_analysis"):
        assert expected in q_types
