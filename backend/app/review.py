"""Spaced review schedule (Leitner boxes).

A question gets a review card the first time the student misses it. A miss (in any mode) puts the
card in box 1, due tomorrow. A correct answer on a due card moves it up one box, and each box waits
longer before the question comes back. Past box 5 the card counts as mastered.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import ReviewCard

# Days until the next review after landing in a box.
INTERVAL_DAYS = {1: 1, 2: 3, 3: 7, 4: 16, 5: 35}
MASTERED = 6
# A correct answer counts as a review when the card is due within this window,
# so answering in the evening still counts for a card due the next morning.
EARLY_WINDOW = timedelta(hours=12)


def record_answer(
    db: Session,
    *,
    user_id: uuid.UUID,
    question_id: uuid.UUID | None,
    pack_id: uuid.UUID | None,
    correct: bool,
    now: datetime | None = None,
) -> None:
    """Update the schedule for one graded answer. Call inside the answer transaction."""
    if question_id is None or pack_id is None:
        return  # question deleted or pack gone: nothing to schedule
    now = now or datetime.now(UTC)
    card = db.scalar(
        select(ReviewCard)
        .where(ReviewCard.user_id == user_id, ReviewCard.question_id == question_id)
        .with_for_update()
    )
    if not correct:
        if card is None:
            # Insert-or-ignore so two simultaneous misses cannot collide on the unique key.
            db.execute(
                insert(ReviewCard)
                .values(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    question_id=question_id,
                    pack_id=pack_id,
                    box=1,
                    lapses=1,
                    due_at=now + timedelta(days=INTERVAL_DAYS[1]),
                    last_reviewed_at=now,
                )
                .on_conflict_do_nothing(constraint="uq_review_cards_user_question")
            )
            return
        card.box = 1
        card.lapses += 1
        card.due_at = now + timedelta(days=INTERVAL_DAYS[1])
        card.last_reviewed_at = now
        return
    if card is None or card.box >= MASTERED or card.due_at > now + EARLY_WINDOW:
        return  # never missed, already mastered, or not due yet: schedule unchanged
    card.box += 1
    card.last_reviewed_at = now
    if card.box < MASTERED:
        card.due_at = now + timedelta(days=INTERVAL_DAYS[card.box])
