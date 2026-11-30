import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import func, update

from app.models import Question, StudyPack
from tests.factories import PARAGRAPHS, make_pack

URL = "/api/v1/attempts"
KEY_FIELDS = {"correctChoice", "explanation", "quote", "passage", "paragraphId", "feedback"}


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def pack(db, owner):
    return make_pack(db, owner)


def _start(c, pack_id):
    r = c.post(URL, json={"packId": str(pack_id)})
    assert r.status_code == 201, r.text
    return r.json()


def _answer(c, attempt, item, choice):
    return c.post(
        f"{URL}/{attempt['id']}/answers", json={"questionId": item["id"], "choice": choice}
    )


def _assert_hidden(item):
    assert item["answered"] is False
    for k in KEY_FIELDS:
        assert item.get(k) is None
    assert item.get("chosenChoice") is None and item.get("isCorrect") is None


# ---------- start ----------


def test_start_returns_five_items_without_keys(student, pack):
    body = _start(student, pack.id)
    assert body["packTitle"] == "Cell biology pack"
    assert body["status"] == "in_progress"
    assert (body["score"], body["total"]) == (0, 5)
    assert body["retryOfAttemptId"] is None
    assert [i["position"] for i in body["items"]] == [1, 2, 3, 4, 5]
    for item in body["items"]:
        _assert_hidden(item)
        assert item["prompt"] and len(item["choices"]) == 4 and item["questionId"]
    raw = student.get(f"{URL}/{body['id']}").text
    assert "Explanation" not in raw and "Mitochondria" not in raw


def test_start_other_students_pack_404(other, pack):
    r = other.post(URL, json={"packId": str(pack.id)})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_start_archived_pack_404(db, owner, student):
    archived = make_pack(db, owner, archived=True)
    assert student.post(URL, json={"packId": str(archived.id)}).status_code == 404


def test_start_unknown_pack_404(student):
    assert student.post(URL, json={"packId": str(uuid.uuid4())}).status_code == 404


def test_start_validation(student):
    r = student.post(URL, json={"packId": "nope"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_admin_cannot_start(make_user, login_as, pack):
    r = login_as(make_user(role="admin")).post(URL, json={"packId": str(pack.id)})
    assert r.status_code == 403


def test_no_session_401(client):
    assert client.get(URL).status_code == 401


# ---------- answer ----------


def test_answer_correct_feedback(student, pack):
    a = _start(student, pack.id)
    r = _answer(student, a, a["items"][0], 0)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["status"], body["score"], body["total"]) == ("in_progress", 1, 5)
    item = body["item"]
    assert item["answered"] is True and item["isCorrect"] is True and item["chosenChoice"] == 0
    assert item["feedback"] == {
        "correctChoice": 0,
        "explanation": "Explanation 1",
        "paragraphId": 1,
        "quote": "Mitochondria",
        "passage": PARAGRAPHS[0]["text"],
    }
    # other items still hidden in a fresh read
    got = student.get(f"{URL}/{a['id']}").json()
    assert got["items"][0]["feedback"]["passage"] == PARAGRAPHS[0]["text"]
    for i in got["items"][1:]:
        _assert_hidden(i)


def test_answer_incorrect_feedback(student, pack):
    a = _start(student, pack.id)
    body = _answer(student, a, a["items"][1], 3).json()
    assert body["score"] == 0
    assert body["item"]["isCorrect"] is False and body["item"]["chosenChoice"] == 3
    assert body["item"]["feedback"]["passage"] == PARAGRAPHS[1]["text"]
    assert body["item"]["feedback"]["correctChoice"] == 0


def test_duplicate_answer_409(student, pack):
    a = _start(student, pack.id)
    _answer(student, a, a["items"][0], 1)
    r = _answer(student, a, a["items"][0], 0)
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_answered"
    assert student.get(f"{URL}/{a['id']}").json()["score"] == 0


def test_simultaneous_duplicate_answers_grade_only_once(student, owner, login_as, pack):
    attempt = _start(student, pack.id)
    second_session = login_as(owner)
    ready = Barrier(2)

    def answer(client):
        ready.wait(timeout=5)
        return _answer(client, attempt, attempt["items"][0], 0)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(answer, client) for client in (student, second_session)]
        responses = [future.result(timeout=10) for future in futures]
    assert sorted(response.status_code for response in responses) == [200, 409]
    assert student.get(f"{URL}/{attempt['id']}").json()["score"] == 1


def test_simultaneous_distinct_answers_preserve_score_and_completion(
    student, owner, login_as, pack
):
    attempt = _start(student, pack.id)
    sessions = [login_as(owner) for _ in attempt["items"]]
    ready = Barrier(len(sessions))

    def answer(client, item):
        ready.wait(timeout=5)
        return _answer(client, attempt, item, 0)

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [
            executor.submit(answer, client, item)
            for client, item in zip(sessions, attempt["items"], strict=True)
        ]
        responses = [future.result(timeout=10) for future in futures]
    assert all(response.status_code == 200 for response in responses)
    completed = student.get(f"{URL}/{attempt['id']}").json()
    assert completed["status"] == "completed" and completed["score"] == 5
    assert all(item["answered"] for item in completed["items"])


def test_answer_item_from_other_attempt_404(student, pack):
    a, b = _start(student, pack.id), _start(student, pack.id)
    r = _answer(student, a, b["items"][0], 0)
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_answer_validation(student, pack):
    a = _start(student, pack.id)
    r = _answer(student, a, a["items"][0], 4)
    assert r.status_code == 400


def test_answer_all_completes_with_score(student, pack):
    a = _start(student, pack.id)
    choices = [0, 1, 0, 2, 0]
    for item, ch in zip(a["items"], choices, strict=True):
        last = _answer(student, a, item, ch).json()
    assert (last["status"], last["score"], last["total"]) == ("completed", 3, 5)
    got = student.get(f"{URL}/{a['id']}").json()
    assert got["status"] == "completed" and got["completedAt"] is not None and got["score"] == 3


def test_answer_on_completed_attempt_409(student, pack):
    a = _start(student, pack.id)
    for item in a["items"]:
        _answer(student, a, item, 0)
    r = _answer(student, a, a["items"][0], 0)
    assert r.status_code == 409


def test_snapshot_survives_pack_edit(db, student, pack):
    a = _start(student, pack.id)
    db.execute(
        update(Question)
        .where(Question.pack_id == pack.id)
        .values(prompt="EDITED", correct_choice=3, explanation="EDITED")
    )
    db.execute(
        update(StudyPack)
        .where(StudyPack.id == pack.id)
        .values(source_paragraphs=[{"id": 1, "text": "REPLACED SOURCE"}])
    )
    db.commit()
    body = _answer(student, a, a["items"][0], 0).json()
    assert body["item"]["prompt"] == "Question 1?"
    assert body["item"]["isCorrect"] is True
    assert body["item"]["feedback"]["explanation"] == "Explanation 1"
    assert body["item"]["feedback"]["passage"] == PARAGRAPHS[0]["text"]


def test_pack_title_survives_archive(db, student, pack):
    a = _start(student, pack.id)
    db.execute(update(StudyPack).where(StudyPack.id == pack.id).values(archived_at=func.now()))
    db.commit()
    assert student.get(f"{URL}/{a['id']}").json()["packTitle"] == "Cell biology pack"


# ---------- retry ----------


def test_retry_not_completed_409(student, pack):
    a = _start(student, pack.id)
    r = student.post(f"{URL}/{a['id']}/retry")
    assert r.status_code == 409 and r.json()["error"]["code"] == "attempt_not_completed"


def test_retry_all_correct_409(student, pack):
    a = _start(student, pack.id)
    for item in a["items"]:
        _answer(student, a, item, 0)
    r = student.post(f"{URL}/{a['id']}/retry")
    assert r.status_code == 409 and r.json()["error"]["code"] == "nothing_to_retry"


def test_retry_has_only_missed_items(db, student, pack):
    a = _start(student, pack.id)
    for item, ch in zip(a["items"], [0, 1, 0, 2, 0], strict=True):
        _answer(student, a, item, ch)
    # pack edited after completion: retry must copy the old snapshot, not current questions
    db.execute(update(Question).where(Question.pack_id == pack.id).values(prompt="EDITED"))
    db.commit()
    r = student.post(f"{URL}/{a['id']}/retry")
    assert r.status_code == 201, r.text
    retry = r.json()
    assert retry["retryOfAttemptId"] == a["id"]
    assert retry["packId"] == str(pack.id)
    assert (retry["status"], retry["score"], retry["total"]) == ("in_progress", 0, 2)
    assert [i["position"] for i in retry["items"]] == [1, 2]
    assert [i["prompt"] for i in retry["items"]] == ["Question 2?", "Question 4?"]
    for i in retry["items"]:
        _assert_hidden(i)
    last = None
    for item in retry["items"]:
        last = _answer(student, retry, item, 0).json()
    assert (last["status"], last["score"], last["total"]) == ("completed", 2, 2)
    assert student.get(f"{URL}/{a['id']}").json()["score"] == 3


# ---------- ownership ----------


def test_other_students_attempt_404(student, other, pack):
    a = _start(student, pack.id)
    assert other.get(f"{URL}/{a['id']}").status_code == 404
    r = _answer(other, a, a["items"][0], 0)
    assert r.status_code == 404
    assert other.post(f"{URL}/{a['id']}/retry").status_code == 404
    assert student.get(f"{URL}/{a['id']}").json()["items"][0]["answered"] is False


def test_unknown_attempt_404(student):
    r = student.get(f"{URL}/{uuid.uuid4()}")
    assert r.status_code == 404 and r.json()["error"]["message"] == "Attempt not found."


# ---------- list ----------


def test_list_pagination_search_sort(db, owner, student, other, pack):
    second = make_pack(db, owner, title="Plant_cells 100%")
    ids = [_start(student, pack.id)["id"] for _ in range(11)]
    p2 = _start(student, second.id)["id"]
    page1 = student.get(URL).json()
    assert (page1["meta"]["total"], page1["meta"]["limit"], len(page1["data"])) == (12, 10, 10)
    assert page1["data"][0]["id"] == p2
    assert set(page1["data"][0]) == {
        "id",
        "packId",
        "packTitle",
        "mode",
        "retryOfAttemptId",
        "timeLimitSeconds",
        "deadlineAt",
        "status",
        "score",
        "total",
        "startedAt",
        "completedAt",
    }
    page2 = student.get(URL, params={"page": 2}).json()
    assert len(page2["data"]) == 2
    oldest = student.get(URL, params={"sort": "oldest"}).json()
    assert oldest["data"][0]["id"] == ids[0]
    hit = student.get(URL, params={"q": "_cells 100%"}).json()
    assert [i["id"] for i in hit["data"]] == [p2]
    assert student.get(URL, params={"q": "%"}).json()["meta"]["total"] == 1
    assert other.get(URL).json()["meta"]["total"] == 0


# ---------- question kinds ----------

KINDS = ["recall", "scenario", "calculation", "distinction", "recall"]


def _set_kinds(db, pack, kinds):
    for position, kind in enumerate(kinds, 1):
        db.execute(
            update(Question)
            .where(Question.pack_id == pack.id, Question.position == position)
            .values(kind=kind)
        )
    db.commit()


def test_attempt_items_carry_question_kind(db, student, pack):
    _set_kinds(db, pack, KINDS)
    attempt = _start(student, pack.id)
    assert [item["kind"] for item in attempt["items"]] == KINDS


def test_retry_items_keep_question_kind(db, student, pack):
    _set_kinds(db, pack, KINDS)
    attempt = _start(student, pack.id)
    for item in attempt["items"]:
        _answer(student, attempt, item, 1)
    student.post(f"{URL}/{attempt['id']}/finish")
    r = student.post(f"{URL}/{attempt['id']}/retry")
    assert r.status_code == 201, r.text
    assert [item["kind"] for item in r.json()["items"]] == KINDS


def test_old_question_kind_null_in_attempt(student, pack):
    attempt = _start(student, pack.id)
    assert all(item["kind"] is None for item in attempt["items"])


def test_list_hides_attempts_from_deleted_lessons(db, owner, student, pack):
    # Deleting a lesson must clear it from "Recent practice" and the dashboard's resume card;
    # the attempt itself stays reachable for history.
    kept = make_pack(db, owner)
    started = _start(student, pack.id)
    still_listed = _start(student, kept.id)
    assert student.delete(f"/api/v1/lessons/{pack.lesson_id}").status_code == 204
    listed = student.get(URL).json()
    assert [a["id"] for a in listed["data"]] == [still_listed["id"]]
    assert listed["meta"]["total"] == 1
    assert student.get(f"{URL}/{started['id']}").status_code == 200


def test_list_hides_attempts_from_deleted_packs(db, owner, student, pack):
    started = _start(student, pack.id)
    assert student.delete(f"/api/v1/packs/{pack.id}").status_code == 204
    assert started["id"] not in [a["id"] for a in student.get(URL).json()["data"]]
