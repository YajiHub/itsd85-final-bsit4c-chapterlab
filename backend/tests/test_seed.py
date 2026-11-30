from sqlalchemy import func, select

from app.models import Lesson, Question, StudyPack, User
from app.seed import seed


def test_seed_is_idempotent_and_gives_student_the_demo_lesson(db, monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", "Admin@Example.com")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "admin-pass-123")
    monkeypatch.setenv("SEED_STUDENT_EMAIL", "student@example.com")
    monkeypatch.setenv("SEED_STUDENT_PASSWORD", "student-pass-123")
    monkeypatch.delenv("SEED_STUDENT2_EMAIL", raising=False)

    assert len(seed(db)) == 2
    assert seed(db) == []
    admin = db.scalar(select(User).where(User.email == "admin@example.com"))
    assert admin is not None and admin.role == "admin"
    assert db.scalar(select(func.count()).select_from(Lesson)) == 1
    assert db.scalar(select(func.count()).select_from(StudyPack)) == 1
    assert db.scalar(select(func.count()).select_from(Question)) == 5


def test_seed_adds_demo_pack_to_an_existing_student(db, monkeypatch, make_user):
    student = make_user(email="existing@example.com")
    monkeypatch.setenv("SEED_STUDENT_EMAIL", student.email)
    monkeypatch.setenv("SEED_STUDENT_PASSWORD", "student-pass-123")
    monkeypatch.delenv("SEED_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("SEED_STUDENT2_EMAIL", raising=False)

    assert seed(db) == []
    assert db.scalar(select(StudyPack.owner_id)) == student.id
    seed(db)
    assert db.scalar(select(func.count()).select_from(StudyPack)) == 1
