from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.schemas import Sort

PAGE_SIZE = 10


@dataclass
class PageParams:
    page: int
    limit: int
    q: str | None
    sort: str  # "newest" | "oldest"


def page_params(
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = PAGE_SIZE,
    q: Annotated[str | None, Query(max_length=100)] = None,
    sort: Annotated[
        Sort, Query(description="newest (or -created_at) / oldest (or created_at)")
    ] = "newest",
) -> PageParams:
    order = "oldest" if sort in ("oldest", "created_at") else "newest"
    return PageParams(page=page, limit=limit, q=(q or "").strip() or None, sort=order)


Paging = Annotated[PageParams, Depends(page_params)]


def paginate(db: Session, stmt: Select[Any], paging: PageParams) -> tuple[list[Any], int]:
    """Run `stmt` (already filtered + ordered) for one page; returns (rows, total)."""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    offset = (paging.page - 1) * paging.limit
    rows = db.execute(stmt.limit(paging.limit).offset(offset)).all()
    return [r[0] if len(r) == 1 else r for r in rows], total
