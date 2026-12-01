import uuid

import pytest

from app.security import CSRF_HEADER
from tests.factories import make_pack

LESSONS_URL = "/api/v1/lessons"
PACKS_URL = "/api/v1/packs"
ATTEMPTS_URL = "/api/v1/attempts"


def _create_lesson(client, title: str = "Cell biology", notes: str = "Mitochondria make ATP."):
    r = client.post(LESSONS_URL, json={"title": title, "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()


def _complete_attempt(client, pack_id):
    started = client.post(ATTEMPTS_URL, json={"packId": str(pack_id)})
    assert started.status_code == 201, started.text
    attempt = started.json()
    for item in attempt["items"]:
        ans = client.post(
            f"{ATTEMPTS_URL}/{attempt['id']}/answers",
            json={"questionId": item["id"], "choice": 0},
        )
        assert ans.status_code == 200, ans.text
    finished = client.get(f"{ATTEMPTS_URL}/{attempt['id']}")
    assert finished.status_code == 200
    assert finished.json()["status"] == "completed"
    return finished.json()


@pytest.fixture
def student_user(make_user):
    return make_user()


@pytest.fixture
def student(student_user, login_as):
    return login_as(student_user)


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


# ---------- lessons archive & restore ----------


def test_lesson_archive_list_and_restore(student):
    active = _create_lesson(student, title="Active lesson")
    to_archive = _create_lesson(student, title="Archived lesson")

    r = student.delete(f"{LESSONS_URL}/{to_archive['id']}")
    assert r.status_code == 204

    # Default list only includes active lessons
    default_list = student.get(LESSONS_URL)
    assert default_list.status_code == 200
    assert [item["id"] for item in default_list.json()["data"]] == [active["id"]]

    # archived=false behaves like default
    explicit_active = student.get(f"{LESSONS_URL}?archived=false")
    assert explicit_active.status_code == 200
    assert [item["id"] for item in explicit_active.json()["data"]] == [active["id"]]

    # archived=true only includes archived lessons
    archived_list = student.get(f"{LESSONS_URL}?archived=true")
    assert archived_list.status_code == 200
    assert [item["id"] for item in archived_list.json()["data"]] == [to_archive["id"]]

    # Restore brings the lesson back to active
    restored = student.post(f"{LESSONS_URL}/{to_archive['id']}/restore")
    assert restored.status_code == 200
    assert restored.json()["id"] == to_archive["id"]
    assert restored.json()["title"] == "Archived lesson"

    # Now in active list and gone from archived list
    after_active = student.get(LESSONS_URL)
    assert {item["id"] for item in after_active.json()["data"]} == {active["id"], to_archive["id"]}

    after_archived = student.get(f"{LESSONS_URL}?archived=true")
    assert after_archived.json()["data"] == []


def test_restore_active_or_missing_lesson_returns_404(student):
    active = _create_lesson(student)
    r = student.post(f"{LESSONS_URL}/{active['id']}/restore")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"

    missing = student.post(f"{LESSONS_URL}/{uuid.uuid4()}/restore")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_lesson_archive_and_restore_ownership_isolation(student, other):
    lesson = _create_lesson(student, title="Private lesson")
    assert student.delete(f"{LESSONS_URL}/{lesson['id']}").status_code == 204

    # Other student cannot see it in archived list or restore it
    other_archived = other.get(f"{LESSONS_URL}?archived=true")
    assert other_archived.status_code == 200
    assert other_archived.json()["data"] == []

    r = other.post(f"{LESSONS_URL}/{lesson['id']}/restore")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_restore_lesson_requires_csrf(student):
    lesson = _create_lesson(student)
    assert student.delete(f"{LESSONS_URL}/{lesson['id']}").status_code == 204

    student.headers.pop(CSRF_HEADER, None)
    r = student.post(f"{LESSONS_URL}/{lesson['id']}/restore")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


def test_lesson_archive_and_restore_require_auth(client):
    assert client.get(f"{LESSONS_URL}?archived=true").status_code == 401
    assert client.post(f"{LESSONS_URL}/{uuid.uuid4()}/restore").status_code == 401


# ---------- packs archive & restore ----------


def test_pack_archive_list_and_restore(db, student_user, student):
    active_pack = make_pack(db, student_user, title="Active pack")
    archived_pack = make_pack(db, student_user, title="Archived pack")

    r = student.delete(f"{PACKS_URL}/{archived_pack.id}")
    assert r.status_code == 204

    # Default list only includes active packs
    default_list = student.get(PACKS_URL)
    assert default_list.status_code == 200
    assert [item["id"] for item in default_list.json()["data"]] == [str(active_pack.id)]

    # archived=true only includes archived packs
    archived_list = student.get(f"{PACKS_URL}?archived=true")
    assert archived_list.status_code == 200
    assert [item["id"] for item in archived_list.json()["data"]] == [str(archived_pack.id)]

    # Restore brings the pack back to active
    restored = student.post(f"{PACKS_URL}/{archived_pack.id}/restore")
    assert restored.status_code == 200
    assert restored.json()["id"] == str(archived_pack.id)
    assert restored.json()["title"] == "Archived pack"

    after_active = student.get(PACKS_URL)
    assert {item["id"] for item in after_active.json()["data"]} == {
        str(active_pack.id),
        str(archived_pack.id),
    }

    after_archived = student.get(f"{PACKS_URL}?archived=true")
    assert after_archived.json()["data"] == []


def test_restore_pack_conflict_when_parent_lesson_archived(db, student_user, student):
    pack = make_pack(db, student_user, title="Pack under archived lesson")

    # Archiving the parent lesson also archives the pack
    assert student.delete(f"{LESSONS_URL}/{pack.lesson_id}").status_code == 204

    # Pack appears in archived packs list
    archived_packs = student.get(f"{PACKS_URL}?archived=true")
    assert archived_packs.status_code == 200
    assert [item["id"] for item in archived_packs.json()["data"]] == [str(pack.id)]

    # Restoring pack while parent lesson is still archived returns 409 conflict
    conflict = student.post(f"{PACKS_URL}/{pack.id}/restore")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "conflict"

    # Restoring parent lesson first unblocks restoring the pack
    assert student.post(f"{LESSONS_URL}/{pack.lesson_id}/restore").status_code == 200
    restored = student.post(f"{PACKS_URL}/{pack.id}/restore")
    assert restored.status_code == 200
    assert restored.json()["id"] == str(pack.id)


def test_restore_active_or_missing_pack_returns_404(db, student_user, student):
    pack = make_pack(db, student_user)
    r = student.post(f"{PACKS_URL}/{pack.id}/restore")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"

    missing = student.post(f"{PACKS_URL}/{uuid.uuid4()}/restore")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_pack_archive_and_restore_ownership_isolation(db, student_user, other):
    pack = make_pack(db, student_user, title="Private archived pack", archived=True)

    other_archived = other.get(f"{PACKS_URL}?archived=true")
    assert other_archived.status_code == 200
    assert other_archived.json()["data"] == []

    r = other.post(f"{PACKS_URL}/{pack.id}/restore")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_restore_pack_requires_csrf(db, student_user, student):
    pack = make_pack(db, student_user, archived=True)

    student.headers.pop(CSRF_HEADER, None)
    r = student.post(f"{PACKS_URL}/{pack.id}/restore")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


def test_pack_archive_and_restore_require_auth(client):
    assert client.get(f"{PACKS_URL}?archived=true").status_code == 401
    assert client.post(f"{PACKS_URL}/{uuid.uuid4()}/restore").status_code == 401


# ---------- permanent delete ----------


def test_permanent_delete_archived_lesson_and_preserve_attempt_history(db, student_user, student):
    pack = make_pack(db, student_user, title="Thermodynamics pack")
    attempt = _complete_attempt(student, pack.id)

    # Archive lesson first
    assert student.delete(f"{LESSONS_URL}/{pack.lesson_id}").status_code == 204
    archived_lessons = student.get(f"{LESSONS_URL}?archived=true").json()["data"]
    assert [item["id"] for item in archived_lessons] == [str(pack.lesson_id)]

    # Permanently delete the archived lesson
    r = student.delete(f"{LESSONS_URL}/{pack.lesson_id}?permanent=true")
    assert r.status_code == 204

    # Gone from archived and active lists, and restore returns 404
    assert student.get(f"{LESSONS_URL}?archived=true").json()["data"] == []
    assert student.get(LESSONS_URL).json()["data"] == []
    assert student.get(f"{PACKS_URL}?archived=true").json()["data"] == []

    restore_resp = student.post(f"{LESSONS_URL}/{pack.lesson_id}/restore")
    assert restore_resp.status_code == 404
    assert restore_resp.json()["error"]["code"] == "not_found"

    # Repeating permanent delete returns 404
    again = student.delete(f"{LESSONS_URL}/{pack.lesson_id}?permanent=true")
    assert again.status_code == 404
    assert again.json()["error"]["code"] == "not_found"

    # Completed attempt history snapshot is preserved
    saved = student.get(f"{ATTEMPTS_URL}/{attempt['id']}")
    assert saved.status_code == 200
    body = saved.json()
    assert body["status"] == "completed"
    assert body["score"] == attempt["score"]
    assert body["total"] == attempt["total"]
    assert body["packId"] is None
    assert body["packTitle"] == "Thermodynamics pack"
    assert len(body["items"]) == 5
    assert body["items"][0]["prompt"] == "Question 1?"
    assert body["items"][0]["feedback"]["quote"] == "Mitochondria"


def test_permanent_delete_active_lesson_and_ownership_isolation(student, other):
    lesson = _create_lesson(student, title="Direct delete lesson")

    # Another student cannot permanently delete it
    forbidden = other.delete(f"{LESSONS_URL}/{lesson['id']}?permanent=true")
    assert forbidden.status_code == 404
    assert forbidden.json()["error"]["code"] == "not_found"

    # Owner still sees the lesson and can permanently delete it directly while active
    assert student.get(f"{LESSONS_URL}/{lesson['id']}").status_code == 200
    assert student.delete(f"{LESSONS_URL}/{lesson['id']}?permanent=true").status_code == 204
    assert student.get(f"{LESSONS_URL}/{lesson['id']}").status_code == 404
    assert student.get(f"{LESSONS_URL}?archived=true").json()["data"] == []


def test_permanent_delete_archived_pack_and_preserve_attempt_history(db, student_user, student):
    pack = make_pack(db, student_user, title="Genetics pack")
    attempt = _complete_attempt(student, pack.id)

    # Archive pack first
    assert student.delete(f"{PACKS_URL}/{pack.id}").status_code == 204
    archived_packs = student.get(f"{PACKS_URL}?archived=true").json()["data"]
    assert [item["id"] for item in archived_packs] == [str(pack.id)]

    # Permanently delete the archived pack
    r = student.delete(f"{PACKS_URL}/{pack.id}?permanent=true")
    assert r.status_code == 204

    # Gone from archived and active lists, and restore returns 404
    assert student.get(f"{PACKS_URL}?archived=true").json()["data"] == []
    assert student.get(PACKS_URL).json()["data"] == []

    restore_resp = student.post(f"{PACKS_URL}/{pack.id}/restore")
    assert restore_resp.status_code == 404
    assert restore_resp.json()["error"]["code"] == "not_found"

    # Repeating permanent delete returns 404
    again = student.delete(f"{PACKS_URL}/{pack.id}?permanent=true")
    assert again.status_code == 404
    assert again.json()["error"]["code"] == "not_found"

    # Completed attempt history snapshot is preserved
    saved = student.get(f"{ATTEMPTS_URL}/{attempt['id']}")
    assert saved.status_code == 200
    body = saved.json()
    assert body["status"] == "completed"
    assert body["score"] == attempt["score"]
    assert body["total"] == attempt["total"]
    assert body["packId"] is None
    assert body["packTitle"] == "Genetics pack"
    assert len(body["items"]) == 5
    assert body["items"][0]["prompt"] == "Question 1?"
    assert body["items"][0]["feedback"]["quote"] == "Mitochondria"


def test_permanent_delete_active_pack_and_ownership_isolation(db, student_user, student, other):
    pack = make_pack(db, student_user, title="Direct delete pack")

    # Another student cannot permanently delete it
    forbidden = other.delete(f"{PACKS_URL}/{pack.id}?permanent=true")
    assert forbidden.status_code == 404
    assert forbidden.json()["error"]["code"] == "not_found"

    # Owner still sees the pack and can permanently delete it directly while active
    assert student.get(f"{PACKS_URL}/{pack.id}").status_code == 200
    assert student.delete(f"{PACKS_URL}/{pack.id}?permanent=true").status_code == 204
    assert student.get(f"{PACKS_URL}/{pack.id}").status_code == 404
    assert student.get(f"{PACKS_URL}?archived=true").json()["data"] == []
