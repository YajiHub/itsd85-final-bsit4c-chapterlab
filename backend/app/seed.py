"""Idempotent seed: `python -m app.seed`. Creates accounts from env vars; skips any already present.

SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD
SEED_STUDENT_EMAIL / SEED_STUDENT_PASSWORD     (gets the demo lesson)
SEED_STUDENT2_EMAIL / SEED_STUDENT2_PASSWORD   (second account for owner-isolation demos)

Local testing only (never in production): seed student1@example.com, student2@example.com and
admin@example.com, all with the password "password". The dev sign-in page accepts the short
names student1, student2 and admin.
"""

import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.generation.paragraphs import split_paragraphs
from app.generation.validate import validate_output
from app.models import Lesson, Question, StudyPack, User
from app.security import hash_password

DEMO_LESSON = Path(__file__).parent / "seed_data" / "demo_lesson.md"
ACCOUNTS = [("ADMIN", "admin"), ("STUDENT", "student"), ("STUDENT2", "student")]


def seed(db: Session) -> list[str]:
    created = []
    for prefix, role in ACCOUNTS:
        email = os.environ.get(f"SEED_{prefix}_EMAIL", "").strip().lower()
        password = os.environ.get(f"SEED_{prefix}_PASSWORD", "")
        if not email or not password:
            continue
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, password_hash=hash_password(password), role=role)
            db.add(user)
            db.flush()
            created.append(f"{role}:{email}")
        if prefix == "STUDENT":
            _seed_demo(db, user)
    db.commit()
    return created


def _seed_demo(db: Session, user: User) -> None:
    notes = DEMO_LESSON.read_text(encoding="utf-8").strip()
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.owner_id == user.id,
            Lesson.title == "Web rendering approaches",
            Lesson.archived_at.is_(None),
        )
    )
    if lesson is None:
        lesson = Lesson(owner_id=user.id, title="Web rendering approaches", notes=notes)
        db.add(lesson)
        db.flush()
    if db.scalar(select(StudyPack.id).where(StudyPack.lesson_id == lesson.id)):
        return
    paragraphs = split_paragraphs(notes)
    fixture = Path(__file__).parent / "generation" / "stub_pack.json"
    content = validate_output(fixture.read_text(encoding="utf-8"), paragraphs)
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=user.id,
        title="Web rendering practice",
        source_paragraphs=paragraphs,
        guide=[concept.model_dump() for concept in content.guide],
        comparison=[concept.model_dump() for concept in content.comparison or []],
        ai_generated=False,
    )
    db.add(pack)
    db.flush()
    for position, question in enumerate(content.questions, 1):
        db.add(Question(pack_id=pack.id, position=position, **question.model_dump()))


if __name__ == "__main__":
    with SessionLocal() as session:
        made = seed(session)
    print("seed: created " + (", ".join(made) if made else "nothing (already seeded)"))
