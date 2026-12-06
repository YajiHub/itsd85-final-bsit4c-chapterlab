from datetime import UTC, datetime, timedelta

import pytest

from app.generation import service as generation_service
from app.models import Attempt, AttemptItem, Lesson, Question, ReviewCard, StudyPack
from tests.factories import PARAGRAPHS

LEARNING_URL = "/api/v1/learning"
EXAMS_URL = "/api/v1/exams"


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


def _make_blueprint_pack(
    db,
    owner,
    *,
    lesson: Lesson | None = None,
    lesson_title: str = "Database Systems",
    pack_title: str = "Transactions Pack",
    notes: str = (
        "ACID ensures Atomicity, Consistency, Isolation, and Durability.\n\n"
        "Normalization reduces redundancy."
    ),
    concepts: list[dict],
) -> tuple[Lesson, StudyPack]:
    if lesson is None:
        lesson = Lesson(owner_id=owner.id, title=lesson_title, notes=notes)
        db.add(lesson)
        db.flush()
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=owner.id,
        title=pack_title,
        source_paragraphs=PARAGRAPHS,
        guide=[{"label": "ACID", "description": "Transaction guarantees"}],
        blueprint={
            "version": 1,
            "domainType": "programming",
            "overview": "Core database principles",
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
    prompt: str | None = None,
    concept_id: str | None = None,
    dimension: str | None = None,
    question_type: str = "standard",
    choices: list[str] | None = None,
    accepted_answers: list[str] | None = None,
    interactive_data: dict | None = None,
) -> Question:
    q = Question(
        pack_id=pack.id,
        position=position,
        prompt=prompt
        or f"Unique question {position} ({concept_id or 'legacy'}/{dimension or 'none'})",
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


def test_adaptive_practice_prioritizes_due_then_missing_dimension_before_proficient(
    db, owner, student
):
    now = datetime.now(UTC)
    lesson, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "acid-properties",
                "name": "ACID Properties",
                "corePrinciple": (
                    "Transactions satisfy Atomicity, Consistency, Isolation, and Durability."
                ),
                "applicableDimensions": ["recall", "enumeration"],
            },
            {
                "conceptId": "indexing",
                "name": "B-Tree Indexing",
                "corePrinciple": "Balanced trees speed up range and point lookups.",
                "applicableDimensions": ["recall"],
            },
        ],
    )

    # Already proficient on acid-properties/recall (answered correctly recently)
    q_proficient_recent = _add_question(
        db, pack, position=1, concept_id="acid-properties", dimension="recall"
    )
    # Missing applicable dimension: acid-properties/enumeration (not_assessed)
    q_missing_enum = _add_question(
        db,
        pack,
        position=2,
        concept_id="acid-properties",
        dimension="enumeration",
        question_type="enumeration",
        choices=[],
        interactive_data={
            "enumerationItems": [
                {"label": "Atomicity", "aliases": []},
                {"label": "Consistency", "aliases": []},
                {"label": "Isolation", "aliases": []},
                {"label": "Durability", "aliases": []},
            ],
            "requiredCount": 4,
            "ordered": False,
        },
    )
    # Due ReviewCard on indexing/recall (even though indexing/recall was answered earlier)
    q_due = _add_question(db, pack, position=3, concept_id="indexing", dimension="recall")
    # Proficient on indexing/recall answered earlier (before recently answered proficient)
    q_proficient_older = _add_question(
        db, pack, position=4, concept_id="indexing", dimension="recall"
    )

    _record_attempt(
        db,
        owner,
        pack,
        [(q_proficient_older, True, 1.0), (q_due, True, 1.0)],
        answered_at=now - timedelta(days=2),
    )
    _record_attempt(
        db,
        owner,
        pack,
        [(q_proficient_recent, True, 1.0)],
        answered_at=now - timedelta(minutes=5),
    )
    db.add(
        ReviewCard(
            user_id=owner.id,
            question_id=q_due.id,
            pack_id=pack.id,
            box=1,
            due_at=now - timedelta(hours=1),
            lapses=1,
        )
    )
    db.commit()

    r = student.post(
        f"{LEARNING_URL}/adaptive-practice",
        json={"lessonId": str(lesson.id), "limit": 5},
    )
    assert r.status_code == 201, r.text
    ordered_ids = [item["questionId"] for item in r.json()["items"]]
    assert ordered_ids == [
        str(q_due.id),
        str(q_missing_enum.id),
        str(q_proficient_older.id),
        str(q_proficient_recent.id),
    ]


def test_adaptive_practice_interleaves_distinct_concepts(db, owner, student):
    lesson, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "concept-a",
                "name": "Concept A",
                "corePrinciple": "Principle A",
                "applicableDimensions": ["recall"],
            },
            {
                "conceptId": "concept-b",
                "name": "Concept B",
                "corePrinciple": "Principle B",
                "applicableDimensions": ["recall"],
            },
            {
                "conceptId": "concept-c",
                "name": "Concept C",
                "corePrinciple": "Principle C",
                "applicableDimensions": ["recall"],
            },
        ],
    )
    # Insert 3 questions for concept-a in a row, then 3 for concept-b, then 3 for concept-c
    q_to_concept: dict[str, str] = {}
    pos = 1
    for cid in ("concept-a", "concept-b", "concept-c"):
        for _ in range(3):
            q = _add_question(db, pack, position=pos, concept_id=cid, dimension="recall")
            q_to_concept[str(q.id)] = cid
            pos += 1
    db.commit()

    r = student.post(
        f"{LEARNING_URL}/adaptive-practice",
        json={"lessonId": str(lesson.id), "limit": 9},
    )
    assert r.status_code == 201, r.text
    picked_concepts = [q_to_concept[item["questionId"]] for item in r.json()["items"]]
    # Round-robin interleaving: first 3 cover all 3 concepts, and no two adjacent items match
    assert set(picked_concepts[:3]) == {"concept-a", "concept-b", "concept-c"}
    assert all(
        picked_concepts[i] != picked_concepts[i + 1] for i in range(len(picked_concepts) - 1)
    )


def test_saved_bank_exam_balances_across_blueprint_concepts_and_dimensions(db, owner, student):
    lesson, pack = _make_blueprint_pack(
        db,
        owner,
        concepts=[
            {
                "conceptId": "acid",
                "name": "ACID",
                "corePrinciple": "Transaction guarantees",
                "applicableDimensions": ["recall"],
            },
            {
                "conceptId": "isolation",
                "name": "Isolation Levels",
                "corePrinciple": "Concurrency anomalies",
                "applicableDimensions": ["recall", "application"],
            },
            {
                "conceptId": "normalization",
                "name": "Normalization",
                "corePrinciple": "Normal forms",
                "applicableDimensions": ["enumeration", "differentiation"],
            },
        ],
    )

    q_meta: dict[str, tuple[str, str]] = {}
    pos = 1
    # Heavily skewed bank: 10 questions on (acid, recall) vs 1 each on 4 other (concept, dimension)
    for _ in range(10):
        q = _add_question(db, pack, position=pos, concept_id="acid", dimension="recall")
        q_meta[str(q.id)] = ("acid", "recall")
        pos += 1
    for cid, dim in [
        ("isolation", "recall"),
        ("isolation", "application"),
        ("normalization", "enumeration"),
        ("normalization", "differentiation"),
    ]:
        q = _add_question(db, pack, position=pos, concept_id=cid, dimension=dim)
        q_meta[str(q.id)] = (cid, dim)
        pos += 1
    db.commit()

    r = student.post(
        EXAMS_URL,
        json={"lessonIds": [str(lesson.id)], "questionCount": 5, "minutes": 15},
    )
    assert r.status_code == 201, r.text
    items = r.json()["items"]
    assert len(items) == 5
    covered_pairs = {q_meta[item["questionId"]] for item in items}
    # All 5 distinct (concept_id, dimension) buckets must be covered before any bucket repeats
    assert covered_pairs == {
        ("acid", "recall"),
        ("isolation", "recall"),
        ("isolation", "application"),
        ("normalization", "enumeration"),
        ("normalization", "differentiation"),
    }


def test_fresh_mock_exam_uses_comprehensive_mixed_formats_and_blueprint_targets(
    db, owner, student, monkeypatch
):
    lesson, _ = _make_blueprint_pack(
        db,
        owner,
        lesson_title="Web Rendering",
        notes=(
            "Client-side rendering builds the DOM in the browser after downloading JavaScript.\n\n"
            "Server-side rendering generates HTML per request on the server.\n\n"
            "Static site generation pre-builds HTML pages at build time."
        ),
        concepts=[
            {
                "conceptId": "rendering-modes",
                "name": "Web Rendering Modes",
                "corePrinciple": "CSR, SSR, and SSG trade off build time, latency, and freshness.",
                "enumerations": [
                    {
                        "title": "Three Rendering Approaches",
                        "items": ["CSR", "SSR", "SSG"],
                        "ordered": False,
                        "isCompleteInSource": True,
                        "paragraphIds": [1],
                    }
                ],
                "applicableDimensions": ["recall", "enumeration", "differentiation"],
            }
        ],
    )
    db.commit()

    captured_messages: list[list[dict]] = []
    real_build_messages = generation_service.build_messages

    def _spy_build_messages(*args, **kwargs):
        msgs = real_build_messages(*args, **kwargs)
        captured_messages.append(msgs)
        return msgs

    monkeypatch.setattr(generation_service, "build_messages", _spy_build_messages)

    r = student.post(
        EXAMS_URL,
        json={
            "lessonIds": [str(lesson.id)],
            "questionCount": 6,
            "fresh": True,
            "questionFormat": "mixed",
        },
    )
    assert r.status_code == 201, r.text
    exam = r.json()
    assert exam["total"] == 6
    assert exam["mode"] == "exam"

    # Comprehensive mixed default includes enumeration (plus matching, sequencing, MC, T/F, ID)
    q_types = {item["questionType"] for item in exam["items"]}
    assert "enumeration" in q_types
    assert "matching" in q_types
    assert "sequencing" in q_types
    assert {len(item["choices"]) for item in exam["items"]} == {0, 2, 4}

    # Blueprint coverage targets were injected into the fresh-exam system prompt
    assert len(captured_messages) == 1
    system_prompt = captured_messages[0][0]["content"]
    assert "Blueprint coverage targets:" in system_prompt
    assert "Web Rendering Modes" in system_prompt
    assert "Three Rendering Approaches" in system_prompt


def test_fresh_exam_supports_batched_generation_up_to_100(db, owner, student):
    lesson = Lesson(
        owner_id=owner.id,
        title="Comprehensive Networking",
        notes=(
            "TCP provides reliable ordered delivery with congestion control.\n\n"
            "UDP provides low-overhead connectionless datagrams.\n\n"
            "DNS translates domain names into IP addresses."
        ),
    )
    db.add(lesson)
    db.commit()

    # Reject > 100 items
    bad = student.post(
        EXAMS_URL,
        json={"lessonIds": [str(lesson.id)], "questionCount": 101, "minutes": 90, "fresh": True},
    )
    assert bad.status_code == 400

    # Generate 70 items in parallel batches of <= 15
    res = student.post(
        EXAMS_URL,
        json={"lessonIds": [str(lesson.id)], "questionCount": 70, "minutes": 90, "fresh": True},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["total"] == 70
    assert len(body["items"]) == 70


def test_validate_output_normalizes_cross_format_quirks_without_weakening_citations():
    import json
    from pathlib import Path

    from app.generation.paragraphs import split_paragraphs
    from app.generation.trial import DEMO_LESSON, demo_lesson_body
    from app.generation.validate import ValidationFailed, validate_output

    paragraphs = split_paragraphs(demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8")))
    fixture_path = Path(__file__).parent / "fixtures" / "generation" / "valid_pack.json"
    data = json.loads(fixture_path.read_text(encoding="utf-8"))

    # Mutate q0: identification with stray choices, duplicate answers, and empty interactiveData
    q0 = dict(data["questions"][0])
    q0["questionType"] = "identification"
    q0["choices"] = ["Stray A", "Stray B"]
    q0["correctChoice"] = 1
    q0["acceptedAnswers"] = ["Answer A", "answer a"]
    q0["interactiveData"] = {}

    # Mutate q1: enumeration with plain strings, wrong requiredCount, and stray sibling keys
    q1 = dict(data["questions"][1])
    q1["questionType"] = "enumeration"
    q1["choices"] = ["Stray A", "Stray B"]
    q1["acceptedAnswers"] = ["Stray"]
    q1["interactiveData"] = {
        "enumerationItems": ["Item One", "Item Two", "Item Three"],
        "requiredCount": 9,
        "pairs": [],
        "steps": [],
    }

    # Mutate q2 to use format alias "multiple_choice"
    q2 = dict(data["questions"][2])
    q2["questionType"] = "multiple_choice"

    data["questions"][0] = q0
    data["questions"][1] = q1
    data["questions"][2] = q2

    selected = ["multiple_choice", "identification", "enumeration"]
    pack = validate_output(
        json.dumps(data),
        paragraphs,
        question_count=5,
        question_format="mixed",
        selected_formats=selected,
    )
    out_id, out_enum, out_mc = pack.questions[0], pack.questions[1], pack.questions[2]
    assert out_id.question_type == "standard"
    assert out_id.choices == []
    assert out_id.correct_choice == 0
    assert out_id.accepted_answers == ["Answer A"]
    assert out_enum.question_type == "enumeration"
    assert out_enum.choices == []
    assert out_enum.accepted_answers == []
    assert out_enum.interactive_data is not None
    assert out_enum.interactive_data.required_count == 3
    assert [i.label for i in out_enum.interactive_data.enumeration_items] == [
        "Item One",
        "Item Two",
        "Item Three",
    ]
    assert out_mc.question_type == "standard"

    # Verbatim citation verification must still reject fabricated quotes
    bad_data = json.loads(json.dumps(data))
    bad_data["questions"][1]["quote"] = "This fabricated quote does not exist anywhere."
    with pytest.raises(ValidationFailed):
        validate_output(
            json.dumps(bad_data),
            paragraphs,
            question_count=5,
            question_format="mixed",
            selected_formats=selected,
        )


def test_fresh_exam_recovers_when_one_batch_fails(db, owner, student, monkeypatch):
    from app.generation.service import ChainFailed
    from app.routers import exams as exams_router

    lesson = Lesson(
        owner_id=owner.id,
        title="Resilient Batching",
        notes=(
            "TCP provides reliable ordered delivery with congestion control.\n\n"
            "UDP provides low-overhead connectionless datagrams.\n\n"
            "DNS translates domain names into IP addresses."
        ),
    )
    db.add(lesson)
    db.commit()

    real_run_chain = exams_router.run_chain
    failed_sizes: list[int] = []

    def _flaky_run_chain(*args, **kwargs):
        # Permanently fail the final 10-item batch (batches for 70 items are [15, 15, 15, 15, 10])
        if kwargs.get("question_count") == 10:
            failed_sizes.append(10)
            raise ChainFailed("invalid_output", [])
        return real_run_chain(*args, **kwargs)

    monkeypatch.setattr(exams_router, "run_chain", _flaky_run_chain)

    res = student.post(
        EXAMS_URL,
        json={"lessonIds": [str(lesson.id)], "questionCount": 70, "minutes": 90, "fresh": True},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    # The failing 10-item batch was retried once (2 attempts), and the top-up batch filled it to 70
    assert len(failed_sizes) == 2
    assert body["total"] == 70
    assert len(body["items"]) == 70


def test_fresh_batch_paragraphs_partitions_materials_disjointly(db, owner):
    from app.models import LessonMaterial
    from app.routers.exams import _fresh_batch_paragraphs

    lesson = Lesson(owner_id=owner.id, title="IT Ethics", notes="")
    db.add(lesson)
    db.flush()
    for i in range(1, 11):
        text = (
            f"Chapter {i} explains unique topic number {i} in detail.\n\n"
            f"More details for chapter {i}."
        )
        db.add(
            LessonMaterial(
                lesson_id=lesson.id,
                owner_id=owner.id,
                name=f"chapter-{i}.pdf",
                kind="pdf",
                sections=[{"label": "Page 1", "text": text}],
                char_count=len(text),
                position=i,
            )
        )
    db.commit()

    batches = _fresh_batch_paragraphs(db, [lesson], budget=12000, batch_count=5)
    assert len(batches) == 5
    seen_labels: set[str] = set()
    for batch in batches:
        batch_labels = {p["source_label"] for p in batch}
        assert batch_labels
        # No chapter/part label is repeated across batches
        assert seen_labels.isdisjoint(batch_labels)
        seen_labels.update(batch_labels)
    assert len(seen_labels) == 10


def test_near_duplicate_filter_catches_paraphrases_and_keeps_distinct():
    from app.routers.exams import _content_tokens, _is_near_duplicate

    kept = [
        (
            "which philippine law prohibits unauthorized wiretapping of private communications?",
            _content_tokens(
                "Which Philippine law prohibits unauthorized wiretapping of private communications?"
            ),
            "republic act 4200 prohibits unauthorized wiretapping.",
        )
    ]
    # Paraphrased duplicate -> caught
    assert _is_near_duplicate(
        "What Philippine law prohibits unauthorized wiretapping of private communications?",
        "Different quote text here.",
        kept,
    )
    # Same quote with moderate prompt overlap -> caught
    assert _is_near_duplicate(
        "Which statute bans wiretapping of private communications?",
        "Republic Act 4200 prohibits unauthorized wiretapping.",
        kept,
    )
    # Distinct question on another topic -> kept
    assert not _is_near_duplicate(
        "What are the four fair use factors under intellectual property law?",
        "Fair use considers purpose, nature, amount, and market effect.",
        kept,
    )
