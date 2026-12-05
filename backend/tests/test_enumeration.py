import pytest

from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import Lesson, Question, StudyPack
from app.routers.attempts import grade_enumeration

ACID_ITEMS = [
    {"label": "Atomicity", "aliases": ["Atomic", "All-or-nothing"]},
    {"label": "Consistency", "aliases": ["Consistent"]},
    {"label": "Isolation", "aliases": ["Isolated"]},
    {"label": "Durability", "aliases": ["Durable"]},
]

PARAGRAPHS = [
    {
        "id": 1,
        "text": (
            "ACID transactions guarantee Atomicity, Consistency, Isolation, and Durability "
            "across database operations."
        ),
    },
    {
        "id": 2,
        "text": (
            "The compilation pipeline runs lexical analysis, parsing, code generation, "
            "and linking in strict sequence."
        ),
    },
]

PIPELINE_ITEMS = [
    {"label": "Lexical analysis", "aliases": ["Lexing", "Tokenization"]},
    {"label": "Parsing", "aliases": ["Syntax analysis"]},
    {"label": "Code generation", "aliases": ["Codegen"]},
    {"label": "Linking", "aliases": ["Link"]},
]


def _make_enum_pack(db, owner) -> StudyPack:
    lesson = Lesson(owner_id=owner.id, title="Transactions", notes="ACID notes")
    db.add(lesson)
    db.flush()
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=owner.id,
        title="Enumeration pack",
        source_paragraphs=PARAGRAPHS,
        guide=[{"label": "ACID", "description": "Four database transaction properties."}],
        ai_generated=True,
        provider="stub",
        model="stub",
    )
    db.add(pack)
    db.flush()
    # Position 1: unordered 4-item ACID enumeration
    db.add(
        Question(
            pack_id=pack.id,
            position=1,
            prompt="List the four ACID transaction properties.",
            choices=[],
            accepted_answers=[],
            question_type="enumeration",
            interactive_data={
                "enumeration_items": ACID_ITEMS,
                "required_count": 4,
                "ordered": False,
            },
            correct_choice=0,
            explanation="ACID stands for Atomicity, Consistency, Isolation, and Durability.",
            paragraph_id=1,
            quote="ACID transactions guarantee Atomicity, Consistency, Isolation, and Durability",
            kind="recall",
            dimension="enumeration",
        )
    )
    # Position 2: ordered 4-item pipeline enumeration
    db.add(
        Question(
            pack_id=pack.id,
            position=2,
            prompt="List the four compilation pipeline stages in order.",
            choices=[],
            accepted_answers=[],
            question_type="enumeration",
            interactive_data={
                "enumeration_items": PIPELINE_ITEMS,
                "required_count": 4,
                "ordered": True,
            },
            correct_choice=0,
            explanation=(
                "Stages execute in order: lexical analysis, parsing, code generation, linking."
            ),
            paragraph_id=2,
            quote="lexical analysis, parsing, code generation, and linking in strict sequence",
            kind="recall",
            dimension="enumeration",
        )
    )
    db.commit()
    return pack


# ---------- unit tests for grade_enumeration ----------


def test_unordered_partial_credit_3_of_4():
    is_correct, fraction, matched, missing, extra = grade_enumeration(
        ["Atomicity", "Isolation", "Consistency"], ACID_ITEMS, ordered=False
    )
    assert is_correct is False
    assert fraction == 0.75
    assert matched == ["Atomicity", "Consistency", "Isolation"]
    assert missing == ["Durability"]
    assert extra == []


def test_unordered_duplicates_do_not_double_count():
    is_correct, fraction, matched, missing, extra = grade_enumeration(
        ["Atomicity", "atomicity", "  ATOMIC  ", "Consistency"], ACID_ITEMS, ordered=False
    )
    assert is_correct is False
    assert fraction == 0.5
    assert matched == ["Atomicity", "Consistency"]
    assert missing == ["Isolation", "Durability"]
    assert extra == ["atomicity", "ATOMIC"]


def test_unordered_alias_and_normalization():
    is_correct, fraction, matched, missing, extra = grade_enumeration(
        ["  all-or-nothing ", "CONSISTENT", "isolated", "  durable  "],
        ACID_ITEMS,
        ordered=False,
    )
    assert is_correct is True
    assert fraction == 1.0
    assert matched == ["Atomicity", "Consistency", "Isolation", "Durability"]
    assert missing == []
    assert extra == []


def test_ordered_validates_position():
    # Swap first two stages; last two stay in position -> 2 of 4 = 0.5
    is_correct, fraction, matched, missing, extra = grade_enumeration(
        ["Parsing", "Lexical analysis", "Codegen", "Linking"],
        PIPELINE_ITEMS,
        ordered=True,
    )
    assert is_correct is False
    assert fraction == 0.5
    assert matched == ["Code generation", "Linking"]
    assert missing == ["Lexical analysis", "Parsing"]
    assert extra == ["Parsing", "Lexical analysis"]

    # All reversed -> 0 of 4 = 0.0
    is_correct_rev, fraction_rev, matched_rev, missing_rev, _ = grade_enumeration(
        ["Linking", "Code generation", "Parsing", "Lexical analysis"],
        PIPELINE_ITEMS,
        ordered=True,
    )
    assert is_correct_rev is False
    assert fraction_rev == 0.0
    assert matched_rev == []
    assert len(missing_rev) == 4


def test_ordered_full_match_with_aliases():
    is_correct, fraction, matched, missing, extra = grade_enumeration(
        ["lexing", "Syntax Analysis", "codegen", "Link"],
        PIPELINE_ITEMS,
        ordered=True,
    )
    assert is_correct is True
    assert fraction == 1.0
    assert matched == ["Lexical analysis", "Parsing", "Code generation", "Linking"]
    assert missing == []
    assert extra == []


# ---------- API integration tests ----------


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


def test_pre_answer_payload_never_leaks_enumeration_items(db, owner, student):
    pack = _make_enum_pack(db, owner)
    r = student.post("/api/v1/attempts", json={"packId": str(pack.id)})
    assert r.status_code == 201, r.text
    raw_text = r.text
    for secret in ("Atomicity", "Consistency", "Isolation", "Durability", "Lexical analysis"):
        assert secret not in raw_text

    body = r.json()
    item1, item2 = body["items"]
    assert item1["questionType"] == "enumeration"
    assert item1["requiredCount"] == 4
    assert item1["enumerationOrdered"] is False
    assert item1["answered"] is False
    assert item1.get("feedback") is None
    assert "enumerationItems" not in item1

    assert item2["questionType"] == "enumeration"
    assert item2["requiredCount"] == 4
    assert item2["enumerationOrdered"] is True


def test_api_enumeration_partial_credit_and_full_credit(db, owner, student):
    pack = _make_enum_pack(db, owner)
    attempt = student.post("/api/v1/attempts", json={"packId": str(pack.id)}).json()
    item1, item2 = attempt["items"]

    # 3 of 4 unordered + duplicate -> 0.75, isCorrect False, missing Durability
    r1 = student.post(
        f"/api/v1/attempts/{attempt['id']}/answers",
        json={
            "questionId": item1["id"],
            "chosenItems": ["Atomicity", "atomicity", "consistent", "Isolation", ""],
        },
    )
    assert r1.status_code == 200, r1.text
    out1 = r1.json()
    assert out1["score"] == 0
    assert out1["item"]["isCorrect"] is False
    assert out1["item"]["scoreFraction"] == 0.75
    assert out1["item"]["chosenItems"] == ["Atomicity", "atomicity", "consistent", "Isolation"]
    fb1 = out1["item"]["feedback"]
    assert fb1["scoreFraction"] == 0.75
    assert fb1["matchedItems"] == ["Atomicity", "Consistency", "Isolation"]
    assert fb1["missingItems"] == ["Durability"]
    assert fb1["extraItems"] == ["atomicity"]
    assert fb1["expectedItems"] == ["Atomicity", "Consistency", "Isolation", "Durability"]

    # 4 of 4 ordered with aliases -> 1.0, isCorrect True, attempt completes with score 1
    r2 = student.post(
        f"/api/v1/attempts/{attempt['id']}/answers",
        json={
            "questionId": item2["id"],
            "chosenItems": ["Lexing", "Parsing", "Codegen", "Linking"],
        },
    )
    assert r2.status_code == 200, r2.text
    out2 = r2.json()
    assert out2["status"] == "completed"
    assert out2["score"] == 1
    assert out2["item"]["isCorrect"] is True
    assert out2["item"]["scoreFraction"] == 1.0
    assert out2["item"]["feedback"]["missingItems"] == []
    assert out2["item"]["feedback"]["expectedItems"] == [
        "Lexical analysis",
        "Parsing",
        "Code generation",
        "Linking",
    ]


def test_stub_generation_with_enumeration_format(student):
    lesson_r = student.post(
        "/api/v1/lessons",
        json={
            "title": "Rendering Strategies",
            "notes": demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8")),
        },
    )
    assert lesson_r.status_code == 201, lesson_r.text
    lesson_id = lesson_r.json()["id"]

    gen_r = student.post(
        f"/api/v1/lessons/{lesson_id}/generate",
        json={"questionFormats": ["enumeration"], "questionCount": 5},
    )
    assert gen_r.status_code == 201, gen_r.text
    pack_id = gen_r.json()["packId"]

    pack_r = student.get(f"/api/v1/packs/{pack_id}")
    assert pack_r.status_code == 200, pack_r.text
    pack = pack_r.json()
    assert len(pack["questions"]) == 5
    for q in pack["questions"]:
        assert q["questionType"] == "enumeration"
        assert q["dimension"] == "enumeration"
        assert q["choices"] == []
        assert q["acceptedAnswers"] == []
        assert q["correctChoice"] == 0
        idata = q["interactiveData"]
        assert idata["requiredCount"] == len(idata["enumerationItems"])
        assert len(idata["enumerationItems"]) >= 3
