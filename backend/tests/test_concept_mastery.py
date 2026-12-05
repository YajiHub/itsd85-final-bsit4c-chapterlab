from datetime import UTC, datetime, timedelta

import pytest

from app.models import Attempt, AttemptItem, Lesson, Question, ReviewCard, StudyPack
from tests.factories import PARAGRAPHS

URL = "/api/v1/learning/mastery"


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


def _make_blueprint_pack(
    db,
    owner,
    *,
    lesson: Lesson | None = None,
    lesson_title: str = "Contract Law",
    pack_title: str = "Elements Pack",
    concepts: list[dict],
) -> tuple[Lesson, StudyPack]:
    if lesson is None:
        lesson = Lesson(owner_id=owner.id, title=lesson_title, notes="Notes")
        db.add(lesson)
        db.flush()
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=owner.id,
        title=pack_title,
        source_paragraphs=PARAGRAPHS,
        guide=[{"label": "Offer", "description": "Proposal to contract"}],
        blueprint={
            "version": 1,
            "domainType": "legal_case",
            "overview": "Core contract rules",
            "concepts": concepts,
        },
        ai_generated=True,
        provider="stub",
        model="stub-model",
    )
    db.add(pack)
    db.flush()
    return lesson, pack


def _add_question(
    db,
    pack: StudyPack,
    *,
    position: int,
    concept_id: str,
    dimension: str,
    question_type: str = "standard",
    choices: list[str] | None = None,
    accepted_answers: list[str] | None = None,
    interactive_data: dict | None = None,
) -> Question:
    q = Question(
        pack_id=pack.id,
        position=position,
        prompt=f"Prompt {position}",
        choices=choices
        if choices is not None
        else (["A", "B", "C", "D"] if question_type == "standard" and not accepted_answers else []),
        accepted_answers=accepted_answers or [],
        question_type=question_type,
        interactive_data=interactive_data,
        correct_choice=0,
        explanation="Explanation",
        paragraph_id=1,
        quote="Mitochondria",
        concept_id=concept_id,
        dimension=dimension,
    )
    db.add(q)
    db.flush()
    return q


def _record_attempt(
    db,
    user,
    pack: StudyPack,
    items: list[tuple[Question, bool, float]],
    *,
    answered_at: datetime | None = None,
) -> Attempt:
    ts = answered_at or datetime.now(UTC)
    attempt = Attempt(
        user_id=user.id,
        pack_id=pack.id,
        mode="practice",
        status="completed",
        score=sum(1 for _, ok, _ in items if ok),
        total=len(items),
        completed_at=ts,
    )
    db.add(attempt)
    db.flush()
    for pos, (q, is_correct, score_fraction) in enumerate(items, start=1):
        db.add(
            AttemptItem(
                attempt_id=attempt.id,
                question_id=q.id,
                source_pack_id=pack.id,
                position=pos,
                prompt=q.prompt,
                choices=q.choices,
                accepted_answers=q.accepted_answers,
                question_type=q.question_type,
                interactive_data=q.interactive_data,
                correct_choice=q.correct_choice,
                explanation=q.explanation,
                paragraph_id=q.paragraph_id,
                quote=q.quote,
                passage_text=PARAGRAPHS[0]["text"],
                concept_id=q.concept_id,
                dimension=q.dimension,
                chosen_choice=0 if q.choices else None,
                score_fraction=score_fraction,
                is_correct=is_correct,
                answered_at=ts,
            )
        )
    db.commit()
    return attempt


def test_unassessed_blueprint_concept_distinguishes_missing_evidence(db, owner, student):
    lesson, _ = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "contract-formation",
                "name": "Contract Formation",
                "corePrinciple": "Agreement + consideration",
                "applicableDimensions": ["recall", "enumeration", "application"],
            }
        ],
    )
    db.commit()

    r = student.get(URL)
    assert r.status_code == 200, r.text
    concepts = r.json()["concepts"]
    assert len(concepts) == 1
    c = concepts[0]
    assert c["conceptId"] == "contract-formation"
    assert c["conceptName"] == "Contract Formation"
    assert c["lessonId"] == str(lesson.id)
    assert c["status"] == "not_assessed"
    assert c["applicableDimensions"] == ["recall", "enumeration", "application"]
    assert c["assessedDimensions"] == []
    assert c["missingDimensions"] == ["recall", "enumeration", "application"]
    assert c["unaidedRecallPct"] is None
    assert c["enumerationCompletenessPct"] is None
    assert c["lastSuccessAt"] is None
    assert c["nextReviewAt"] is None
    assert len(c["dimensions"]) == 3
    for dim in c["dimensions"]:
        assert dim["applicable"] is True
        assert dim["status"] == "not_assessed"
        assert dim["attempted"] == 0
        assert dim["accuracyPct"] is None


def test_perfect_recall_with_missing_enumeration_never_grants_mastered(db, owner, student):
    _, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "essential-elements",
                "name": "Essential Elements",
                "corePrinciple": "Four elements required",
                "applicableDimensions": ["recall", "enumeration"],
            }
        ],
    )
    q_recall = _add_question(
        db, pack, position=1, concept_id="essential-elements", dimension="recall"
    )
    now = datetime.now(UTC)
    # Even across 2 distinct attempts with 100% MCQ recall, missing enumeration blocks "mastered"
    _record_attempt(db, owner, pack, [(q_recall, True, 1.0)], answered_at=now - timedelta(days=1))
    _record_attempt(db, owner, pack, [(q_recall, True, 1.0)], answered_at=now)

    r = student.get(URL)
    assert r.status_code == 200, r.text
    c = r.json()["concepts"][0]
    assert c["status"] == "proficient"
    assert c["status"] != "mastered"
    assert c["assessedDimensions"] == ["recall"]
    assert c["missingDimensions"] == ["enumeration"]
    dims = {d["dimension"]: d for d in c["dimensions"]}
    assert dims["recall"]["status"] == "mastered"
    assert dims["recall"]["accuracyPct"] == 100.0
    assert dims["enumeration"]["status"] == "not_assessed"
    assert dims["enumeration"]["accuracyPct"] is None


def test_partial_credit_enumeration_records_completeness_and_unaided_recall(db, owner, student):
    _, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "mitosis-phases",
                "name": "Mitosis Phases",
                "corePrinciple": "PMAT",
                "applicableDimensions": ["enumeration"],
            }
        ],
    )
    q_enum = _add_question(
        db,
        pack,
        position=1,
        concept_id="mitosis-phases",
        dimension="enumeration",
        question_type="enumeration",
        choices=[],
        interactive_data={
            "enumerationItems": [
                {"label": "Prophase", "aliases": []},
                {"label": "Metaphase", "aliases": []},
                {"label": "Anaphase", "aliases": []},
                {"label": "Telophase", "aliases": []},
            ],
            "requiredCount": 4,
            "ordered": True,
        },
    )
    now = datetime.now(UTC)
    _record_attempt(db, owner, pack, [(q_enum, False, 0.75)], answered_at=now)
    due = now + timedelta(days=1)
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=q_enum.id,
            pack_id=pack.id,
            box=1,
            due_at=due,
            lapses=1,
        )
    )
    db.commit()

    r = student.get(URL)
    assert r.status_code == 200, r.text
    c = r.json()["concepts"][0]
    assert c["enumerationCompletenessPct"] == 75.0
    assert c["unaidedRecallPct"] == 75.0
    assert c["status"] == "developing"
    assert c["nextReviewAt"] is not None


def test_single_attempt_all_dimensions_is_proficient_and_second_attempt_upgrades_to_mastered(
    db, owner, student
):
    _, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "cellular-respiration",
                "name": "Cellular Respiration",
                "corePrinciple": "ATP generation",
                "applicableDimensions": ["recall", "enumeration"],
            }
        ],
    )
    q_recall = _add_question(
        db, pack, position=1, concept_id="cellular-respiration", dimension="recall"
    )
    q_enum = _add_question(
        db,
        pack,
        position=2,
        concept_id="cellular-respiration",
        dimension="enumeration",
        question_type="enumeration",
        choices=[],
        interactive_data={
            "enumerationItems": [
                {"label": "Glycolysis", "aliases": []},
                {"label": "Krebs cycle", "aliases": []},
            ],
            "requiredCount": 2,
            "ordered": False,
        },
    )
    now = datetime.now(UTC)
    # Attempt 1: 100% across all applicable dimensions -> proficient, not yet mastered
    _record_attempt(
        db,
        owner,
        pack,
        [(q_recall, True, 1.0), (q_enum, True, 1.0)],
        answered_at=now - timedelta(hours=6),
    )

    r1 = student.get(URL)
    assert r1.status_code == 200, r1.text
    c1 = r1.json()["concepts"][0]
    assert c1["status"] == "proficient"
    assert c1["missingDimensions"] == []
    assert c1["assessedDimensions"] == ["recall", "enumeration"]

    # Attempt 2: repeated successful retrieval -> upgrades to mastered
    _record_attempt(
        db,
        owner,
        pack,
        [(q_recall, True, 1.0), (q_enum, True, 1.0)],
        answered_at=now,
    )

    r2 = student.get(URL)
    assert r2.status_code == 200, r2.text
    c2 = r2.json()["concepts"][0]
    assert c2["status"] == "mastered"
    assert c2["missingDimensions"] == []
    assert c2["lastSuccessAt"] is not None
    for dim in c2["dimensions"]:
        assert dim["status"] == "mastered"
        assert dim["accuracyPct"] == 100.0


def test_concept_mastery_student_isolation(db, owner, other_user, student, other):
    _, owner_pack = _make_blueprint_pack(
        db,
        owner,
        lesson_title="Owner Lesson",
        concepts=[
            {
                "conceptId": "owner-concept",
                "name": "Owner Concept",
                "corePrinciple": "Private to owner",
                "applicableDimensions": ["recall"],
            }
        ],
    )
    q_owner = _add_question(
        db, owner_pack, position=1, concept_id="owner-concept", dimension="recall"
    )
    _record_attempt(db, owner, owner_pack, [(q_owner, True, 1.0)])

    _, other_pack = _make_blueprint_pack(
        db,
        other_user,
        lesson_title="Other Lesson",
        concepts=[
            {
                "conceptId": "other-concept",
                "name": "Other Concept",
                "corePrinciple": "Private to other",
                "applicableDimensions": ["understanding"],
            }
        ],
    )
    q_other = _add_question(
        db, other_pack, position=1, concept_id="other-concept", dimension="understanding"
    )
    _record_attempt(db, other_user, other_pack, [(q_other, True, 1.0)])

    r_owner = student.get(URL)
    assert r_owner.status_code == 200
    assert [c["conceptId"] for c in r_owner.json()["concepts"]] == ["owner-concept"]

    r_other = other.get(URL)
    assert r_other.status_code == 200
    assert [c["conceptId"] for c in r_other.json()["concepts"]] == ["other-concept"]
