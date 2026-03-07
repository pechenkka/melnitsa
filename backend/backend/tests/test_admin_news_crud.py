from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlalchemy.orm.exc import ObjectDeletedError

from app.admin.news_crud import get_news

class _DeletedQuery:
    def options(self, *_args, **_kwargs):
        return self

    def filter_by(self, **_kwargs):
        return self

    def first(self):
        raise ObjectDeletedError(state=None)

class _DeletedSession:
    def query(self, *_args, **_kwargs):
        return _DeletedQuery()

@pytest.mark.asyncio
async def test_get_news_returns_404_for_deleted_object_state() -> None:
    with pytest.raises(HTTPException) as exc_info:
        await get_news(
            request=object(),
            news_id=123,
            db=_DeletedSession(),
            admin_user=object(),
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "News not found"
