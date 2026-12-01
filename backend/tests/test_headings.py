import json
import uuid

import pytest

from app.generation import headings
from app.generation.providers import ProviderUnavailable, StubProvider
from app.models import LessonMaterial
from tests.factories import make_pack

PAGE_1 = (
    "Chapter 2 Contracts\nA contract is a meeting of minds.\n"
    "Essential Requisites\nConsent, object and cause."
)
PAGE_2 = (
    "Kinds of Obligations\nPure obligations are demandable at once.\n"
    "This line is long enough that no heading would ever be written like this one, surely."
)


def _lesson_with_material(student, sections=(PAGE_1, PAGE_2)) -> tuple[str, str]:
    lesson = student.post("/api/v1/lessons", json={"title": "Law", "notes": ""}).json()["id"]
    body = {
        "name": "Contracts.pdf",
        "kind": "pdf",
        "sections": [{"label": f"Page {i}", "text": t} for i, t in enumerate(sections, 1)],
    }
    r = student.post(f"/api/v1/lessons/{lesson}/materials", json=body)
    assert r.status_code == 201, r.text
    return lesson, r.json()["id"]


def _url(lesson: str, material: str) -> str:
    return f"/api/v1/lessons/{lesson}/materials/{material}/headings"


@pytest.fixture
def agent(monkeypatch):
    """Replace the providers with one stub whose reply each test sets."""
    stub = StubProvider(name="agent", model="gemini-4-hydrogen-medium")
    monkeypatch.setattr(headings, "heading_providers", lambda settings: [stub])
    return stub


def _reply(*pairs) -> str:
    return json.dumps({"headings": [{"page": p, "line": line} for p, line in pairs]})


def test_marks_verified_headings_and_parts_follow_them(make_user, login_as, db, agent):
    student = login_as(make_user())
    lesson, material = _lesson_with_material(student)
    agent.output = _reply(
        (1, "Chapter 2 Contracts"),
        (1, "Essential Requisites"),
        (2, "Kinds of Obligations"),
        (2, "Made Up Heading"),  # not on the page: dropped
        (9, "Essential Requisites"),  # no such page: dropped
    )
    r = student.post(_url(lesson, material))
    assert r.status_code == 200
    assert r.json() == {"added": 3}
    stored = db.get(LessonMaterial, uuid.UUID(material))
    db.refresh(stored)
    texts = [s["text"] for s in stored.sections]
    assert texts[0].split("\n") == [
        "## Chapter 2 Contracts",
        "A contract is a meeting of minds.",
        "## Essential Requisites",
        "Consent, object and cause.",
    ]
    assert texts[1].startswith("## Kinds of Obligations\nPure obligations")
    # Apart from the markers, the text is unchanged.
    assert [t.replace("## ", "") for t in texts] == [PAGE_1, PAGE_2]
    labels = [p["label"] for p in student.get(f"/api/v1/lessons/{lesson}/parts").json()["parts"]]
    assert any("Chapter 2 Contracts" in label for label in labels)


def test_agent_only_sees_short_lines(make_user, login_as, agent, monkeypatch):
    seen: list = []
    agent.complete = lambda messages: seen.append(messages) or _reply()
    student = login_as(make_user())
    lesson, material = _lesson_with_material(student)
    r = student.post(_url(lesson, material))
    assert r.status_code == 200
    assert r.json() == {"added": 0}
    prompt = seen[0][-1]["content"]
    assert "Kinds of Obligations" in prompt
    assert "no heading would ever be written" not in prompt


def test_no_headings_leaves_material_unchanged(make_user, login_as, db, agent):
    student = login_as(make_user())
    lesson, material = _lesson_with_material(student)
    agent.output = _reply((1, "Not a line here"))
    r = student.post(_url(lesson, material))
    assert r.json() == {"added": 0}
    stored = db.get(LessonMaterial, uuid.UUID(material))
    db.refresh(stored)
    assert [s["text"] for s in stored.sections] == [PAGE_1, PAGE_2]


def test_material_with_markup_already_409(make_user, login_as, agent):
    student = login_as(make_user())
    lesson, material = _lesson_with_material(student, ("## Intro\nText here.",))
    r = student.post(_url(lesson, material))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


def test_material_with_packs_409(make_user, login_as, db, agent):
    user = make_user()
    student = login_as(user)
    lesson, material = _lesson_with_material(student)
    pack = make_pack(db, user)
    pack.material_id = uuid.UUID(material)
    db.commit()
    r = student.post(_url(lesson, material))
    assert r.status_code == 409


def test_bad_json_or_no_provider_503(make_user, login_as, agent, monkeypatch):
    student = login_as(make_user())
    lesson, material = _lesson_with_material(student)
    agent.output = "not json at all"
    r = student.post(_url(lesson, material))
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "provider_unavailable"
    assert "not json at all" not in r.text
    agent.output = ProviderUnavailable("http_503")
    assert student.post(_url(lesson, material)).status_code == 503
    monkeypatch.setattr(headings, "heading_providers", lambda settings: [])
    assert student.post(_url(lesson, material)).status_code == 503


def test_other_students_material_404(make_user, login_as, agent):
    owner = login_as(make_user())
    lesson, material = _lesson_with_material(owner)
    other = login_as(make_user())
    r = other.post(_url(lesson, material))
    assert r.status_code == 404
    assert owner.post(_url(lesson, str(uuid.uuid4()))).status_code == 404


def test_needs_sign_in_student_and_csrf(make_user, login_as, client, agent):
    owner = login_as(make_user())
    lesson, material = _lesson_with_material(owner)
    assert client.post(_url(lesson, material)).status_code == 401
    assert login_as(make_user("admin")).post(_url(lesson, material)).status_code == 403
    del owner.headers["X-CSRF-Token"]
    r = owner.post(_url(lesson, material))
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


def test_heading_providers_prefers_agent_then_gemini():
    class S:
        provider_mode = "live"
        agent_bridge_url, agent_bridge_token = "http://agent:8787/v1", "t"
        agent_models = "gemini-4-hydrogen-medium, gemini-4-neon-medium"
        agent_timeout = 170.0
        gemini_api_key, gemini_model = "k", "gemini-2.5-flash"

    names = [(p.name, p.model) for p in headings.heading_providers(S())]
    assert names == [
        ("agent", "gemini-4-hydrogen-medium"),
        ("agent", "gemini-4-neon-medium"),
        ("gemini", "gemini-2.5-flash"),
    ]
    S.provider_mode = "stub"
    assert headings.heading_providers(S()) == []
