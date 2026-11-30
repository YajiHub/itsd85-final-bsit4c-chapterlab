"""Reading order: materials follow their chapter numbers, not the order they were uploaded."""

import pytest

from app.generation.order import chapter_key
from app.generation.trial import DEMO_LESSON, demo_lesson_body

LESSONS = "/api/v1/lessons"


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("CHAPTER-5_-FREEDOM-OF-EXPRESSION.pdf", (5,)),
        ("Chapter-2-Ethics-for-IT-Workers-and-IT-Users.pdf", (2,)),
        ("chapter_10_networks.pdf", (10,)),
        ("Ch 3 Contracts.docx", (3,)),
        ("Ch.4 Torts.pdf", (4,)),
        ("Module 2 - Databases.pdf", (2,)),
        ("Lesson3.pdf", (3,)),
        ("Unit IV Review.pdf", (4,)),
        ("Part IX.pdf", (9,)),
        ("Week 7 slides.pdf", (7,)),
        ("Part Two.pdf", (2,)),
        ("Topic 1.2 Sets.pdf", (1, 2)),
        ("02 - Normalization.pdf", (2,)),
        ("3. Indexes.pdf", (3,)),
        ("CHAPTER-1-OVERWIEW-ON-ETHICS.pdf (2)", (1,)),  # duplicate-name suffix is not a chapter
    ],
)
def test_chapter_key_reads_the_file_name(name, key):
    assert chapter_key(name, []) == key


@pytest.mark.parametrize(
    "name",
    [
        "casebook.pdf",
        "2024 syllabus.pdf",  # a year, not a chapter
        "casebook.pdf (2)",
        "Part-time work rules.pdf",
        "checklist.pdf",
        "Lesson plan.docx",
        "Topic Civil Law.pdf",  # words made of roman letters are not numerals
        "Unit Civic Duty.pdf",
        "Part C.pdf",  # a lettered set, not part 100
        "Part IIII.pdf",  # not a canonical numeral
    ],
)
def test_chapter_key_ignores_names_without_a_chapter(name):
    assert chapter_key(name, []) is None


def test_chapter_key_falls_back_to_the_first_headings():
    assert chapter_key("ethics.pdf", ["## CHAPTER 3\nComputer and internet crime"]) == (3,)
    assert chapter_key("ethics.pdf", ["Cover page", "Module 6: Privacy\nBody text"]) == (6,)


def test_chapter_key_ignores_chapters_mentioned_in_prose():
    assert chapter_key("ethics.pdf", ["As we saw in chapter 2, privacy matters."]) is None
    late = ["intro", "more", "still more", "Chapter 9"]  # only the first pages count
    assert chapter_key("ethics.pdf", late) is None


def test_a_contents_page_is_not_a_chapter():
    contents = ["## Contents\nChapter 1 Ethics\nChapter 2 Privacy\nChapter 3 Crime"]
    assert chapter_key("textbook.pdf", contents) is None


def test_the_file_name_wins_over_the_content():
    assert chapter_key("Chapter 4.pdf", ["Chapter 1 recap"]) == (4,)


# ---------- lessons ----------


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def lesson(student):
    r = student.post(LESSONS, json={"title": "Ethics", "notes": "My own notes."})
    assert r.status_code == 201
    return r.json()


def add(c, lesson_id, name, text="Plain body text."):
    body = {"name": name, "kind": "pdf", "sections": [{"label": "Page 1", "text": text}]}
    r = c.post(f"{LESSONS}/{lesson_id}/materials", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def names(student, lesson_id):
    return [m["name"] for m in student.get(f"{LESSONS}/{lesson_id}").json()["materials"]]


def part_labels(student, lesson_id):
    return [p["label"] for p in student.get(f"{LESSONS}/{lesson_id}/parts").json()["parts"]]


def test_materials_follow_chapter_numbers(student, lesson):
    for n in (5, 4, 3, 2, 1, 10):
        add(student, lesson["id"], f"CHAPTER-{n}-TOPIC.pdf")
    expected = [f"CHAPTER-{n}-TOPIC.pdf" for n in (1, 2, 3, 4, 5, 10)]
    assert names(student, lesson["id"]) == expected
    labels = part_labels(student, lesson["id"])
    assert labels[0].startswith("Your notes")  # notes stay first
    assert [label.split(" ·")[0] for label in labels[1:]] == expected


def test_chapter_found_in_the_content_orders_the_material(student, lesson):
    add(student, lesson["id"], "privacy.pdf", "## CHAPTER 2\nPrivacy")
    add(student, lesson["id"], "ethics.pdf", "## CHAPTER 1\nEthics")
    assert names(student, lesson["id"]) == ["ethics.pdf", "privacy.pdf"]


def test_upload_order_stays_without_chapter_numbers(student, lesson):
    for name in ("zeta.pdf", "alpha.pdf", "mid.pdf"):
        add(student, lesson["id"], name)
    assert names(student, lesson["id"]) == ["zeta.pdf", "alpha.pdf", "mid.pdf"]


def test_one_numbered_material_does_not_reorder(student, lesson):
    add(student, lesson["id"], "syllabus.pdf")
    add(student, lesson["id"], "Chapter 1.pdf")
    assert names(student, lesson["id"]) == ["syllabus.pdf", "Chapter 1.pdf"]


def test_unnumbered_materials_come_after_the_chapters(student, lesson):
    add(student, lesson["id"], "glossary.pdf")
    add(student, lesson["id"], "Chapter 2.pdf")
    add(student, lesson["id"], "Chapter 1.pdf")
    assert names(student, lesson["id"]) == ["Chapter 1.pdf", "Chapter 2.pdf", "glossary.pdf"]


def test_a_pack_stays_on_its_part_when_an_earlier_chapter_arrives(student, lesson):
    add(student, lesson["id"], "Chapter 2.pdf")
    # The stub provider cites the demo lesson, so this chapter carries its text.
    add(student, lesson["id"], "Chapter 3.pdf", demo_lesson_body(DEMO_LESSON.read_text("utf-8")))
    parts = student.get(f"{LESSONS}/{lesson['id']}/parts").json()["parts"]
    target = next(p for p in parts if p["label"].startswith("Chapter 3.pdf"))
    r = student.post(f"{LESSONS}/{lesson['id']}/generate", json={"part": target["index"]})
    assert r.status_code == 201, r.text
    pack_id = r.json()["packId"]

    add(student, lesson["id"], "Chapter 1.pdf")
    parts = student.get(f"{LESSONS}/{lesson['id']}/parts").json()["parts"]
    moved = next(p for p in parts if p["label"] == target["label"])
    assert moved["index"] == target["index"] + 1
    assert moved["packId"] == pack_id
    assert all(p["packId"] is None for p in parts if p["label"] != target["label"])
