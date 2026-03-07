from __future__ import annotations

from typing import Any, Sequence, TypeVar

from sqlalchemy.orm import Query, Session

T = TypeVar("T")

def paginate_query(
    db: Session,
    query: Query,
    *,
    page: int = 1,
    per_page: int = 20,
) -> tuple[Sequence[Any], dict[str, int]]:
    total = query.count()
    offset = (page - 1) * per_page
    items = query.offset(offset).limit(per_page).all()
    pages = (total + per_page - 1) // per_page if per_page > 0 else 0
    return items, {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
    }
