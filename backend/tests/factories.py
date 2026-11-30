"""Direct DB inserts for tests that need a pack without going through the packs API."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Lesson, Question, StudyPack, User

PARAGRAPHS = [
    {"id": 1, "text": "Mitochondria make ATP through cellular respiration."},
    {"id": 2, "text": "Chloroplasts capture light energy in plant cells."},
]


def make_pack(
    db: Session, owner: User, title: str = "Cell biology pack", archived: bool = False
) -> StudyPack:
    """Lesson + pack + 5 questions. Question n: correct choice 0, paragraph 1 if n odd else 2."""
    lesson = Lesson(owner_id=owner.id, title="Cells", notes="SECRET-NOTES-TEXT")
    db.add(lesson)
    db.flush()
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=owner.id,
        title=title,
        source_paragraphs=PARAGRAPHS,
        guide=[{"label": "ATP", "description": "Energy currency"}],
        ai_generated=True,
        provider="stub",
        model="stub-model",
        archived_at=func.now() if archived else None,
    )
    db.add(pack)
    db.flush()
    for n in range(1, 6):
        para = PARAGRAPHS[(n - 1) % 2]
        db.add(
            Question(
                pack_id=pack.id,
                position=n,
                prompt=f"Question {n}?",
                choices=[f"right {n}", f"wrong a{n}", f"wrong b{n}", f"wrong c{n}"],
                correct_choice=0,
                explanation=f"Explanation {n}",
                paragraph_id=para["id"],
                quote=para["text"].split()[0],
            )
        )
    db.commit()
    return pack
