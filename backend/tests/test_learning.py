import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Attempt, AttemptItem, Lesson, Question, ReviewCard, StudyPack
from app.review import MASTERED
from app.security import CSRF_HEADER
from tests.factories import PARAGRAPHS, make_pack

URL = "/api/v1/learning"


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


@pytest.fixture
def other_user(make_user):
    return make_user()


@pytest.fixture
def other(other_user, login_as):
    return login_as(other_user)


@pytest.fixture
def admin(make_user, login_as):
    return login_as(make_user(role="admin"))


def _questions_for(db, pack_id) -> list[Question]:
    return list(
        db.scalars(
            select(Question).where(Question.pack_id == pack_id).order_by(Question.position)
        ).all()
    )


def _record_attempt_items(
    db,
    user,
    pack: StudyPack,
    outcomes: list[tuple[Question, bool, str | None]],
) -> Attempt:
    now = datetime.now(UTC)
    attempt = Attempt(
        user_id=user.id,
        pack_id=pack.id,
        mode="practice",
        status="completed",
        score=sum(1 for _, ok, _ in outcomes if ok),
        total=len(outcomes),
        completed_at=now,
    )
    db.add(attempt)
    db.flush()
    for pos, (q, is_correct, kind) in enumerate(outcomes, 1):
        db.add(
            AttemptItem(
                attempt_id=attempt.id,
                question_id=q.id,
                source_pack_id=pack.id,
                position=pos,
                prompt=q.prompt,
                choices=q.choices,
                accepted_answers=q.accepted_answers,
                correct_choice=q.correct_choice,
                explanation=q.explanation,
                paragraph_id=q.paragraph_id,
                quote=q.quote,
                passage_text=PARAGRAPHS[0]["text"],
                kind=kind,
                chosen_choice=0 if is_correct else 1,
                is_correct=is_correct,
                answered_at=now,
            )
        )
    db.commit()
    return attempt


# ---------- auth, role & csrf ----------


def test_unauthenticated_401(client):
    assert client.get(f"{URL}/mastery").status_code == 401
    assert client.post(f"{URL}/adaptive-practice", json={}).status_code == 401
    assert client.get(f"{URL}/flashcards").status_code == 401
    assert client.get(f"{URL}/bookmarks").status_code == 401
    assert client.get(f"{URL}/planner").status_code == 401


def test_admin_forbidden_403(admin):
    assert admin.get(f"{URL}/mastery").status_code == 403
    assert admin.post(f"{URL}/adaptive-practice", json={}).status_code == 403
    assert admin.get(f"{URL}/flashcards").status_code == 403
    assert admin.get(f"{URL}/bookmarks").status_code == 403
    assert admin.get(f"{URL}/planner").status_code == 403


def test_write_endpoints_require_csrf(db, owner, student):
    pack = make_pack(db, owner)
    q = _questions_for(db, pack.id)[0]
    bad = {CSRF_HEADER: "wrong-token"}

    r1 = student.post(f"{URL}/adaptive-practice", json={}, headers=bad)
    assert r1.status_code == 403 and r1.json()["error"]["code"] == "csrf_failed"

    r2 = student.post(f"{URL}/bookmarks", json={"questionId": str(q.id)}, headers=bad)
    assert r2.status_code == 403 and r2.json()["error"]["code"] == "csrf_failed"

    r3 = student.delete(f"{URL}/bookmarks/{q.id}", headers=bad)
    assert r3.status_code == 403 and r3.json()["error"]["code"] == "csrf_failed"

    r4 = student.put(
        f"{URL}/planner/{pack.lesson_id}",
        json={"targetDate": str(date.today() + timedelta(days=5)), "dailyGoal": 10},
        headers=bad,
    )
    assert r4.status_code == 403 and r4.json()["error"]["code"] == "csrf_failed"

    r5 = student.delete(f"{URL}/planner/{pack.lesson_id}", headers=bad)
    assert r5.status_code == 403 and r5.json()["error"]["code"] == "csrf_failed"


# ---------- mastery ----------


def test_mastery_empty_state(student):
    r = student.get(f"{URL}/mastery")
    assert r.status_code == 200
    body = r.json()
    assert body == {
        "overallAccuracyPct": None,
        "totalAnswered": 0,
        "totalCorrect": 0,
        "lessons": [],
        "weakKinds": [],
        "weakQuestions": [],
        "concepts": [],
    }


def test_mastery_levels_kinds_and_weak_questions(db, owner, other_user, student):
    now = datetime.now(UTC)

    # 1. New lesson (no answers)
    pack_new = make_pack(db, owner, title="Pack New")
    db.get(Lesson, pack_new.lesson_id).title = "Lesson New"

    # 2. Developing lesson (40% accuracy: 2/5)
    pack_dev = make_pack(db, owner, title="Pack Dev")
    db.get(Lesson, pack_dev.lesson_id).title = "Lesson Dev"
    qs_dev = _questions_for(db, pack_dev.id)
    _record_attempt_items(
        db,
        owner,
        pack_dev,
        [
            (qs_dev[0], True, "recall"),
            (qs_dev[1], True, "recall"),
            (qs_dev[2], False, "scenario"),
            (qs_dev[3], False, "scenario"),
            (qs_dev[4], False, None),
        ],
    )
    # Two review cards: higher lapses first
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs_dev[2].id,
            pack_id=pack_dev.id,
            box=1,
            due_at=now - timedelta(hours=2),
            lapses=3,
        )
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs_dev[3].id,
            pack_id=pack_dev.id,
            box=2,
            due_at=now + timedelta(days=2),
            lapses=1,
        )
    )

    # 3. Proficient due to due card despite 100% accuracy
    pack_prof = make_pack(db, owner, title="Pack Prof")
    db.get(Lesson, pack_prof.lesson_id).title = "Lesson Prof"
    qs_prof = _questions_for(db, pack_prof.id)
    _record_attempt_items(
        db, owner, pack_prof, [(qs_prof[0], True, "distinction"), (qs_prof[1], True, "distinction")]
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs_prof[0].id,
            pack_id=pack_prof.id,
            box=2,
            due_at=now - timedelta(minutes=5),
            lapses=1,
        )
    )

    # 4. Mastered lesson (100% accuracy and 0 due cards, 1 mastered card)
    pack_mast = make_pack(db, owner, title="Pack Mastered")
    db.get(Lesson, pack_mast.lesson_id).title = "Lesson Mastered"
    qs_mast = _questions_for(db, pack_mast.id)
    _record_attempt_items(
        db, owner, pack_mast, [(qs_mast[0], True, "recall"), (qs_mast[1], True, "recall")]
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs_mast[0].id,
            pack_id=pack_mast.id,
            box=MASTERED,
            due_at=now - timedelta(days=1),
            lapses=0,
        )
    )

    # 5. Archived lesson and other user's lesson must be excluded
    pack_arch = make_pack(db, owner, title="Pack Archived")
    db.get(Lesson, pack_arch.lesson_id).archived_at = now
    make_pack(db, other_user, title="Other User Pack")
    db.commit()

    r = student.get(f"{URL}/mastery")
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["totalAnswered"] == 9
    assert body["totalCorrect"] == 6
    assert body["overallAccuracyPct"] == 67

    by_title = {item["title"]: item for item in body["lessons"]}
    assert set(by_title) == {"Lesson New", "Lesson Dev", "Lesson Prof", "Lesson Mastered"}

    assert by_title["Lesson New"]["level"] == "new"
    assert by_title["Lesson New"]["accuracyPct"] is None
    assert by_title["Lesson New"]["packCount"] == 1
    assert by_title["Lesson New"]["questionCount"] == 5

    assert by_title["Lesson Dev"]["level"] == "developing"
    assert by_title["Lesson Dev"]["accuracyPct"] == 40
    assert by_title["Lesson Dev"]["dueCards"] == 1

    assert by_title["Lesson Prof"]["level"] == "proficient"
    assert by_title["Lesson Prof"]["accuracyPct"] == 100
    assert by_title["Lesson Prof"]["dueCards"] == 1

    assert by_title["Lesson Mastered"]["level"] == "mastered"
    assert by_title["Lesson Mastered"]["accuracyPct"] == 100
    assert by_title["Lesson Mastered"]["dueCards"] == 0
    assert by_title["Lesson Mastered"]["masteredCards"] == 1

    # weak_kinds sorted ascending by accuracy: scenario (0%), distinction (100%), recall (100%)
    kinds = [k["kind"] for k in body["weakKinds"]]
    assert kinds[0] == "scenario"
    assert body["weakKinds"][0]["accuracyPct"] == 0
    assert len(kinds) == 3

    # weak_questions ordered by lapses desc, due_at asc (qs_dev[2] lapses=3 first)
    wq = body["weakQuestions"]
    assert len(wq) == 3
    assert wq[0]["questionId"] == str(qs_dev[2].id)
    assert wq[0]["lapses"] == 3
    # Next two both have lapses=1; qs_prof[0] is due earlier than qs_dev[3]
    assert wq[1]["questionId"] == str(qs_prof[0].id)
    assert wq[2]["questionId"] == str(qs_dev[3].id)


# ---------- adaptive practice ----------


def test_adaptive_practice_requires_study_pack(student):
    r = student.post(f"{URL}/adaptive-practice", json={})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_adaptive_practice_ownership_and_archived_404(db, owner, other, student):
    pack = make_pack(db, owner)
    assert (
        other.post(f"{URL}/adaptive-practice", json={"lessonId": str(pack.lesson_id)}).status_code
        == 404
    )

    db.get(Lesson, pack.lesson_id).archived_at = datetime.now(UTC)
    db.commit()
    assert (
        student.post(f"{URL}/adaptive-practice", json={"lessonId": str(pack.lesson_id)}).status_code
        == 404
    )


def test_adaptive_practice_prioritizes_due_then_weak_then_unanswered(db, owner, student):
    now = datetime.now(UTC)
    pack = make_pack(db, owner)
    lesson = db.get(Lesson, pack.lesson_id)
    lesson.title = "Cell Biology"
    qs = _questions_for(db, pack.id)
    # q[0]: answered correctly (100% accuracy, lowest priority)
    # q[1]: unanswered
    # q[2]: weak (lapses=2, not due)
    # q[3]: due review card (box=1, due in past)
    # q[4]: answered incorrectly once (0% accuracy, no review card)
    _record_attempt_items(
        db,
        owner,
        pack,
        [
            (qs[0], True, "recall"),
            (qs[4], False, "recall"),
        ],
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs[2].id,
            pack_id=pack.id,
            box=2,
            due_at=now + timedelta(days=3),
            lapses=2,
        )
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs[3].id,
            pack_id=pack.id,
            box=1,
            due_at=now - timedelta(hours=1),
            lapses=1,
        )
    )
    db.commit()

    r = student.post(
        f"{URL}/adaptive-practice",
        json={"lessonId": str(pack.lesson_id), "limit": 5},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert r.headers["Location"] == f"/api/v1/attempts/{body['id']}"
    assert body["mode"] == "practice"
    assert body["packTitle"] == "Adaptive: Cell Biology"
    assert body["total"] == 5

    ordered_ids = [item["questionId"] for item in body["items"]]
    # Due card first, then weak (lapses=2 before 0% accuracy), then unanswered, then mastered
    assert ordered_ids[0] == str(qs[3].id)
    assert ordered_ids[1] == str(qs[2].id)
    assert ordered_ids[2] == str(qs[4].id)
    assert ordered_ids[3] == str(qs[1].id)
    assert ordered_ids[4] == str(qs[0].id)
    # Answer keys remain hidden until answered
    for item in body["items"]:
        assert item["answered"] is False
        assert item.get("feedback") is None


# ---------- flashcards ----------


def test_flashcards_builds_concept_and_question_cards_and_filters(db, owner, other, student):
    pack1 = make_pack(db, owner, title="Pack One")
    pack2 = make_pack(db, owner, title="Pack Two")
    archived_pack = make_pack(db, owner, title="Archived Pack", archived=True)

    # Customize one question in pack1 to test identification/matching/sequencing formatting
    qs1 = _questions_for(db, pack1.id)
    qs1[1].choices = []
    qs1[1].accepted_answers = ["Adenosine triphosphate", "ATP"]
    qs1[2].question_type = "matching"
    qs1[2].choices = []
    qs1[2].interactive_data = {"pairs": [{"left": "Mitochondria", "right": "ATP"}]}
    qs1[3].question_type = "sequencing"
    qs1[3].choices = []
    qs1[3].interactive_data = {"steps": ["Glycolysis", "Krebs cycle", "ETC"]}
    db.commit()

    # All active packs: 2 packs * (1 concept + 5 questions) = 12 cards
    r_all = student.get(f"{URL}/flashcards")
    assert r_all.status_code == 200
    all_cards = r_all.json()
    assert len(all_cards) == 12
    assert all(c["packId"] != str(archived_pack.id) for c in all_cards)

    # Filter by packId
    r_pack = student.get(f"{URL}/flashcards", params={"packId": str(pack1.id)})
    assert r_pack.status_code == 200
    cards = r_pack.json()
    assert len(cards) == 6
    by_id = {c["id"]: c for c in cards}

    assert by_id[f"c-{pack1.id}-0"]["kind"] == "concept"
    assert by_id[f"c-{pack1.id}-0"]["front"] == "ATP"
    assert by_id[f"c-{pack1.id}-0"]["back"] == "Energy currency"

    assert "right 1" in by_id[f"q-{qs1[0].id}"]["back"]
    assert "Explanation 1" in by_id[f"q-{qs1[0].id}"]["back"]
    assert "Adenosine triphosphate, ATP" in by_id[f"q-{qs1[1].id}"]["back"]
    assert "Mitochondria -> ATP" in by_id[f"q-{qs1[2].id}"]["back"]
    assert "1. Glycolysis -> 2. Krebs cycle -> 3. ETC" in by_id[f"q-{qs1[3].id}"]["back"]

    # Filter by lessonId
    r_lesson = student.get(f"{URL}/flashcards", params={"lessonId": str(pack2.lesson_id)})
    assert r_lesson.status_code == 200
    assert len(r_lesson.json()) == 6

    # Ownership & archived 404s
    assert (
        other.get(f"{URL}/flashcards", params={"lessonId": str(pack1.lesson_id)}).status_code == 404
    )
    assert other.get(f"{URL}/flashcards", params={"packId": str(pack1.id)}).status_code == 404
    assert (
        student.get(f"{URL}/flashcards", params={"packId": str(archived_pack.id)}).status_code
        == 404
    )


# ---------- bookmarks ----------


def test_bookmarks_crud_and_ownership(db, owner, other, student):
    pack = make_pack(db, owner)
    archived_pack = make_pack(db, owner, archived=True)
    q = _questions_for(db, pack.id)[0]
    q_arch = _questions_for(db, archived_pack.id)[0]

    # Initially empty
    assert student.get(f"{URL}/bookmarks").json() == []

    # Create
    r_create = student.post(
        f"{URL}/bookmarks", json={"questionId": str(q.id), "note": "Review before exam"}
    )
    assert r_create.status_code == 201, r_create.text
    created = r_create.json()
    assert created["questionId"] == str(q.id)
    assert created["packId"] == str(pack.id)
    assert created["lessonId"] == str(pack.lesson_id)
    assert created["note"] == "Review before exam"

    # Upsert updates note without duplicating
    r_update = student.post(
        f"{URL}/bookmarks", json={"questionId": str(q.id), "note": "Updated note"}
    )
    assert r_update.status_code == 201
    assert r_update.json()["id"] == created["id"]
    assert r_update.json()["note"] == "Updated note"

    listed = student.get(f"{URL}/bookmarks").json()
    assert len(listed) == 1
    assert listed[0]["note"] == "Updated note"

    # Other student gets 404 on create and delete
    assert other.post(f"{URL}/bookmarks", json={"questionId": str(q.id)}).status_code == 404
    assert other.delete(f"{URL}/bookmarks/{q.id}").status_code == 404

    # Archived question cannot be bookmarked
    assert student.post(f"{URL}/bookmarks", json={"questionId": str(q_arch.id)}).status_code == 404

    # Delete succeeds once, then 404
    assert student.delete(f"{URL}/bookmarks/{q.id}").status_code == 204
    assert student.delete(f"{URL}/bookmarks/{q.id}").status_code == 404
    assert student.get(f"{URL}/bookmarks").json() == []


# ---------- planner ----------


def test_planner_crud_ordering_and_ownership(db, owner, other, student):
    now = datetime.now(UTC)
    pack_late = make_pack(db, owner, title="Pack Late")
    db.get(Lesson, pack_late.lesson_id).title = "Late Exam"
    pack_soon = make_pack(db, owner, title="Pack Soon")
    db.get(Lesson, pack_soon.lesson_id).title = "Soon Exam"
    qs_soon = _questions_for(db, pack_soon.id)

    # Add 2 answered items (50% accuracy) and 12 due cards (> daily_goal=10) on soon lesson
    _record_attempt_items(
        db, owner, pack_soon, [(qs_soon[0], True, "recall"), (qs_soon[1], False, "recall")]
    )
    for q in qs_soon:
        db.add(
            ReviewCard(
                user_id=owner.id,
                question_id=q.id,
                pack_id=pack_soon.id,
                box=1,
                due_at=now - timedelta(hours=1),
                lapses=1,
            )
        )
    db.commit()

    soon_date = date.today() + timedelta(days=3)
    late_date = date.today() + timedelta(days=14)

    r_late = student.put(
        f"{URL}/planner/{pack_late.lesson_id}",
        json={"targetDate": str(late_date), "dailyGoal": 10},
    )
    assert r_late.status_code == 200, r_late.text
    assert r_late.json()["daysRemaining"] == 14
    assert r_late.json()["recommendedToday"] == 10
    assert r_late.json()["accuracyPct"] is None

    r_soon = student.put(
        f"{URL}/planner/{pack_soon.lesson_id}",
        json={"targetDate": str(soon_date), "dailyGoal": 3},
    )
    assert r_soon.status_code == 200
    soon_body = r_soon.json()
    assert soon_body["daysRemaining"] == 3
    assert soon_body["dueCards"] == 5
    assert soon_body["accuracyPct"] == 50
    assert soon_body["recommendedToday"] == 5  # max(daily_goal=3, due_cards=5)

    # Update existing plan
    r_upd = student.put(
        f"{URL}/planner/{pack_soon.lesson_id}",
        json={"targetDate": str(soon_date), "dailyGoal": 12},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["dailyGoal"] == 12
    assert r_upd.json()["recommendedToday"] == 12

    # List is ordered by targetDate ascending
    plans = student.get(f"{URL}/planner").json()
    assert [p["lessonTitle"] for p in plans] == ["Soon Exam", "Late Exam"]

    # Ownership 404s
    assert (
        other.put(
            f"{URL}/planner/{pack_soon.lesson_id}",
            json={"targetDate": str(soon_date), "dailyGoal": 5},
        ).status_code
        == 404
    )
    assert other.delete(f"{URL}/planner/{pack_soon.lesson_id}").status_code == 404
    assert student.delete(f"{URL}/planner/{uuid.uuid4()}").status_code == 404

    # Delete succeeds once, then 404
    assert student.delete(f"{URL}/planner/{pack_soon.lesson_id}").status_code == 204
    assert student.delete(f"{URL}/planner/{pack_soon.lesson_id}").status_code == 404

    # Archived lesson cannot be planned and disappears from list
    db.get(Lesson, pack_late.lesson_id).archived_at = now
    db.commit()
    assert student.get(f"{URL}/planner").json() == []
    assert (
        student.put(
            f"{URL}/planner/{pack_late.lesson_id}",
            json={"targetDate": str(late_date), "dailyGoal": 10},
        ).status_code
        == 404
    )


def test_master_reviewer_compiles_weak_areas_and_exports_pdf(db, owner, other, student):
    now = datetime.now(UTC)
    pack = make_pack(db, owner, title="Privacy Pack")
    lesson = db.get(Lesson, pack.lesson_id)
    lesson.title = "Privacy Law"
    pack.blueprint = {
        "version": 1,
        "domainType": "legal_case",
        "overview": "Key Philippine privacy rules.",
        "concepts": [
            {
                "conceptId": "anti-wiretapping",
                "name": "Anti-Wiretapping Law",
                "corePrinciple": (
                    "RA 4200 prohibits unauthorized recording of private communications."
                ),
                "essentialFacts": ["Requires court order for lawful interception."],
                "enumerations": [
                    {
                        "title": "Covered Devices",
                        "items": ["Dictaphone", "Wiretap", "Walkie-talkie"],
                        "ordered": False,
                        "isCompleteInSource": True,
                    }
                ],
                "commonConfusions": ["Extension phones are excluded under jurisprudence."],
                "applicableDimensions": ["recall", "enumeration"],
            }
        ],
        "rapidRevision": ["RA 4200 bars secret recording without all-party consent."],
    }
    qs = _questions_for(db, pack.id)
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=qs[0].id,
            pack_id=pack.id,
            box=1,
            due_at=now - timedelta(hours=1),
            lapses=3,
        )
    )
    db.commit()

    # All-lessons master reviewer
    res = student.get(f"{URL}/master-reviewer")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["weakConceptCount"] == 1
    assert body["weakQuestionCount"] == 1
    assert body["concepts"][0]["conceptName"] == "Anti-Wiretapping Law"
    assert body["concepts"][0]["corePrinciple"].startswith("RA 4200")
    assert body["concepts"][0]["enumerations"][0]["title"] == "Covered Devices"
    assert body["missedQuestions"][0]["lapses"] == 3
    assert body["missedQuestions"][0]["answer"]
    assert body["rapidRevision"] == ["RA 4200 bars secret recording without all-party consent."]

    # Lesson-scoped reviewer + ownership check
    scoped = student.get(f"{URL}/master-reviewer", params={"lessonId": str(lesson.id)})
    assert scoped.status_code == 200
    assert scoped.json()["title"] == "Master Reviewer — Privacy Law"
    assert (
        other.get(f"{URL}/master-reviewer", params={"lessonId": str(lesson.id)}).status_code == 404
    )

    # Printable PDF export
    pdf_res = student.get(f"{URL}/master-reviewer.pdf", params={"lessonId": str(lesson.id)})
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")
