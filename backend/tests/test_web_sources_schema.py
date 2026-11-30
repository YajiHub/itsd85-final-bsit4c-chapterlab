import os
from datetime import UTC, datetime

import pytest
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.models import Lesson, LessonMaterial

LESSONS = "/api/v1/lessons"


def _web_material(lesson: Lesson, source_id: str = "123") -> LessonMaterial:
    return LessonMaterial(
        lesson_id=lesson.id,
        owner_id=lesson.owner_id,
        name=f"Paper {source_id}",
        kind="web",
        sections=[{"label": "Part 1", "text": "Text."}],
        char_count=5,
        position=1,
        source_provider="core",
        source_id=source_id,
        source_url="https://core.ac.uk/works/123",
        source_authors="A. Reyes",
        source_year=2023,
        source_type="research",
        licence="cc-by",
        retrieved_at=datetime.now(UTC),
    )


def test_upload_route_rejects_web_kind(make_user, login_as):
    c = login_as(make_user())
    lesson = c.post(LESSONS, json={"title": "Privacy", "notes": ""}).json()
    body = {"name": "x", "kind": "web", "sections": [{"label": "Part 1", "text": "Text."}]}
    r = c.post(f"{LESSONS}/{lesson['id']}/materials", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_material_source_index_blocks_duplicates(db, make_user):
    user = make_user()
    lesson = Lesson(owner_id=user.id, title="Privacy", notes="")
    db.add(lesson)
    db.commit()
    db.add(_web_material(lesson))
    db.commit()
    db.add(_web_material(lesson))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_uploads_without_source_ids_are_not_unique_checked(db, make_user):
    user = make_user()
    lesson = Lesson(owner_id=user.id, title="Privacy", notes="")
    db.add(lesson)
    db.commit()
    for n in (1, 2):
        db.add(
            LessonMaterial(
                lesson_id=lesson.id,
                owner_id=user.id,
                name=f"f{n}.pdf",
                kind="pdf",
                sections=[{"label": "Page 1", "text": "Text."}],
                char_count=5,
                position=n,
            )
        )
    db.commit()


def test_migration_round_trips():
    here = os.path.dirname(__file__)
    cfg = Config(os.path.join(here, "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(here, "..", "alembic"))
    command.downgrade(cfg, "-1")
    command.upgrade(cfg, "head")
