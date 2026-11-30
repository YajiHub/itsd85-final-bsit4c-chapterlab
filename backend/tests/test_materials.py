import uuid

import pytest

from app.config import get_settings
from app.generation.parts import Source, build_parts, notes_source

LESSONS = "/api/v1/lessons"


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def lesson(student):
    r = student.post(LESSONS, json={"title": "Contracts", "notes": "Offer and acceptance."})
    assert r.status_code == 201
    return r.json()


def pdf(name="casebook.pdf", pages=3, text="Consideration is the price of a promise."):
    return {
        "name": name,
        "kind": "pdf",
        "sections": [{"label": f"Page {n}", "text": f"{text} ({n})"} for n in range(1, pages + 1)],
    }


def add(c, lesson_id, body):
    return c.post(f"{LESSONS}/{lesson_id}/materials", json=body)


# ---------- add ----------


def test_add_material(student, lesson):
    r = add(student, lesson["id"], pdf())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "casebook.pdf" and body["kind"] == "pdf"
    assert body["sectionCount"] == 3 and body["position"] == 1
    assert body["charCount"] == sum(len(s["text"]) for s in pdf()["sections"])
    detail = student.get(f"{LESSONS}/{lesson['id']}").json()
    assert detail["materialCount"] == 1
    assert detail["charCount"] == len("Offer and acceptance.") + body["charCount"]
    assert [m["id"] for m in detail["materials"]] == [body["id"]]


def test_duplicate_names_are_numbered(student, lesson):
    add(student, lesson["id"], pdf())
    second = add(student, lesson["id"], pdf()).json()
    assert second["name"] == "casebook.pdf (2)" and second["position"] == 2


@pytest.mark.parametrize(
    "body",
    [
        {"name": "", "kind": "pdf", "sections": [{"label": "Page 1", "text": "x"}]},
        {"name": "a", "kind": "pptx", "sections": [{"label": "Page 1", "text": "x"}]},
        {"name": "a", "kind": "pdf", "sections": []},
        {"name": "a" * 201, "kind": "text", "sections": [{"label": "1", "text": "x"}]},
    ],
)
def test_add_validation(student, lesson, body):
    r = add(student, lesson["id"], body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_add_blank_text_is_a_business_rule_422(student, lesson):
    body = {"name": "a", "kind": "pdf", "sections": [{"label": "Page 1", "text": "   "}]}
    r = add(student, lesson["id"], body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_add_respects_size_limits(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_material_chars", 50)
    r = add(student, lesson["id"], pdf(pages=3))
    assert r.status_code == 422
    assert "50" in r.json()["error"]["message"]


def test_add_respects_lesson_total(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_lesson_chars", 200)
    assert add(student, lesson["id"], pdf(pages=2)).status_code == 201
    r = add(student, lesson["id"], pdf(pages=3))
    assert r.status_code == 422
    assert "new lesson" in r.json()["error"]["message"]


def test_add_respects_material_count(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_materials_per_lesson", 1)
    assert add(student, lesson["id"], pdf()).status_code == 201
    assert add(student, lesson["id"], pdf()).status_code == 422


def test_large_material_is_accepted(student, lesson):
    # Roughly 300 dense pages: storage must not be the bottleneck for long readings.
    body = pdf(pages=300, text="The court held that the promise was enforceable. " * 60)
    r = add(student, lesson["id"], body)
    assert r.status_code == 201
    assert r.json()["charCount"] > 800_000


def test_add_other_lesson_404(other, lesson):
    assert add(other, lesson["id"], pdf()).status_code == 404
    assert add(other, uuid.uuid4(), pdf()).status_code == 404


def test_add_requires_csrf(student, lesson):
    del student.headers["X-CSRF-Token"]
    assert add(student, lesson["id"], pdf()).status_code == 403


def test_add_requires_session(client, lesson):
    assert add(client, lesson["id"], pdf()).status_code == 401
    assert client.get(f"{LESSONS}/{lesson['id']}/parts").status_code == 401


def test_admin_forbidden(make_user, login_as, lesson):
    admin = login_as(make_user(role="admin"))
    assert add(admin, lesson["id"], pdf()).status_code == 403
    assert admin.get(f"{LESSONS}/{lesson['id']}/parts").status_code == 403


# ---------- read / delete ----------


def test_get_material_with_sections(student, lesson):
    material = add(student, lesson["id"], pdf()).json()
    r = student.get(f"{LESSONS}/{lesson['id']}/materials/{material['id']}")
    assert r.status_code == 200
    assert [s["label"] for s in r.json()["sections"]] == ["Page 1", "Page 2", "Page 3"]


def test_get_material_other_owner_404(student, other, lesson):
    material = add(student, lesson["id"], pdf()).json()
    assert other.get(f"{LESSONS}/{lesson['id']}/materials/{material['id']}").status_code == 404
    assert student.get(f"{LESSONS}/{lesson['id']}/materials/{uuid.uuid4()}").status_code == 404


def test_delete_material(student, lesson):
    material = add(student, lesson["id"], pdf()).json()
    url = f"{LESSONS}/{lesson['id']}/materials/{material['id']}"
    assert student.delete(url).status_code == 204
    assert student.get(url).status_code == 404
    assert student.get(f"{LESSONS}/{lesson['id']}").json()["materials"] == []


def test_delete_material_other_owner_404(student, other, lesson):
    material = add(student, lesson["id"], pdf()).json()
    url = f"{LESSONS}/{lesson['id']}/materials/{material['id']}"
    assert other.delete(url).status_code == 404
    assert student.get(url).status_code == 200


def test_delete_material_requires_csrf(student, lesson):
    material = add(student, lesson["id"], pdf()).json()
    del student.headers["X-CSRF-Token"]
    assert student.delete(f"{LESSONS}/{lesson['id']}/materials/{material['id']}").status_code == 403


def test_archived_lesson_hides_materials(student, lesson):
    material = add(student, lesson["id"], pdf()).json()
    student.delete(f"{LESSONS}/{lesson['id']}")
    assert student.get(f"{LESSONS}/{lesson['id']}/materials/{material['id']}").status_code == 404


# ---------- parts ----------


def test_parts_cover_notes_then_materials(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_notes_chars", 100)
    material = add(student, lesson["id"], pdf(pages=5)).json()
    r = student.get(f"{LESSONS}/{lesson['id']}/parts")
    assert r.status_code == 200
    parts = r.json()["parts"]
    assert parts[0]["label"] == "Your notes · paragraph 1" and parts[0]["materialId"] is None
    rest = parts[1:]
    assert all(p["materialId"] == material["id"] for p in rest)
    assert rest[0]["label"] == "casebook.pdf · pages 1-2"
    assert [p["index"] for p in parts] == list(range(1, len(parts) + 1))
    assert all(p["packId"] is None and p["generating"] is False for p in parts)


def test_parts_other_owner_404(other, lesson):
    assert other.get(f"{LESSONS}/{lesson['id']}/parts").status_code == 404


def test_generate_from_material_part(student, lesson):
    add(student, lesson["id"], pdf())
    # Part 2 is the material; the stub provider cites the demo lesson, so validation rejects it.
    r = student.post(f"{LESSONS}/{lesson['id']}/generate", json={"part": 2})
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "provider_invalid_output"


# ---------- splitting (unit) ----------


def test_build_parts_respects_page_boundaries():
    source = Source("book.pdf", "pdf", ["a" * 40, "b" * 40, "c" * 40, ""], None)
    parts = build_parts([source], budget=90)
    assert [p.label for p in parts] == ["book.pdf · pages 1-2", "book.pdf · page 3"]
    assert all(p.char_count <= 90 for p in parts)


def test_build_parts_splits_oversized_page():
    words = " ".join(["word"] * 60)  # 299 characters
    parts = build_parts([Source("big.pdf", "pdf", [words], None)], budget=100)
    assert len(parts) == 3
    assert parts[0].label == "big.pdf · page 1 (part 1 of 3)"
    assert all(p.char_count <= 100 for p in parts)
    assert " ".join(p.text for p in parts) == words


def test_notes_source_ignores_blank_notes():
    assert notes_source("  \n\n ") is None
    assert notes_source("One.\n\nTwo.").sections == ["One.", "Two."]


# ---------- heading-aware splitting (PDF pages carrying "## " heading markup) ----------


def _labels(pages: list[str], budget: int) -> list[str]:
    return [p.label for p in build_parts([Source("book.pdf", "pdf", pages, None)], budget)]


def test_build_parts_cuts_pdf_at_marked_headings():
    pages = ["## 1. Intro\n" + "a" * 30, "b" * 30 + "\n## 2. Methods\n" + "c" * 30, "d" * 30]
    parts = build_parts([Source("book.pdf", "pdf", pages, None)], budget=90)
    assert [p.label for p in parts] == [
        "book.pdf · pages 1-2 · 1. Intro",
        "book.pdf · pages 2-3 · 2. Methods",
    ]
    assert "b" * 30 in parts[0].text and "Methods" not in parts[0].text
    assert parts[1].text.startswith("## 2. Methods")
    assert all(p.char_count <= 90 for p in parts)


def test_build_parts_moves_cut_back_to_heading_instead_of_page_edge():
    # Without markup this would be pages 1-2 and page 3, splitting section "Two".
    assert _labels(["a" * 40, "## Two\n" + "b" * 30, "c" * 40], 100) == [
        "book.pdf · page 1",
        "book.pdf · pages 2-3 · Two",
    ]


def test_build_parts_merges_short_heading_sections():
    pages = ["## Art. 1\naaa\n## Art. 2\nbbb\n## Art. 3\nccc", "## Art. 4\nddd"]
    assert _labels(pages, 90) == ["book.pdf · pages 1-2 · Art. 1"]


def test_build_parts_continues_long_section_at_page_edges():
    pages = ["## Big\n" + "a" * 50, "b" * 50, "## Next\n" + "c" * 20]
    assert _labels(pages, 70) == [
        "book.pdf · page 1 · Big",
        "book.pdf · page 2 · Big (continued)",
        "book.pdf · page 3 · Next",
    ]


def test_build_parts_shortens_long_headings():
    [label] = _labels(["## " + "Long heading " * 10 + "\ntext"], 500)
    heading = label.split(" · ")[-1]
    assert len(heading) <= 60 and heading.endswith("…")


def test_heading_markup_only_changes_pdf_parts():
    # Notes and unmarked PDFs keep their old labels, so existing packs stay linked to their part.
    notes = notes_source("## A\n\nText")
    assert [p.label for p in build_parts([notes], 500)] == ["Your notes · paragraphs 1-2"]
    assert _labels(["a" * 40, "b" * 40], 500) == ["book.pdf · pages 1-2"]
