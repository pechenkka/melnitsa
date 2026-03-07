from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TypeVar, Generic, Any

from fastapi import HTTPException, Query, status
from sqlalchemy.orm import Query as SQLQuery

logger = logging.getLogger(__name__)

T = TypeVar("T")

@dataclass
class PaginationParams:
    page: int = Query(1, ge=1)
    per_page: int = Query(50, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per_page

class PaginatedResponse(Generic[T]):
    @staticmethod
    def build(
        items: list[T],
        total: int,
        page: int,
        per_page: int,
        **extra_fields: Any,
    ) -> dict:
        total_pages = (total + per_page - 1) // per_page

        response = {
            "ok": True,
            "items": items,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": total_pages,
            },
        }


        if extra_fields:
            response.update(extra_fields)

        return response

class AdminErrors:
    @staticmethod
    def not_found(resource_type: str) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_NOT_FOUND,
            detail=f"{resource_type} not found",
        )

    @staticmethod
    def conflict(message: str) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_CONFLICT,
            detail=message,
        )

    @staticmethod
    def bad_request(message: str) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_BAD_REQUEST,
            detail=message,
        )

    @staticmethod
    def forbidden(message: str = "Permission denied") -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_FORBIDDEN,
            detail=message,
        )

    @staticmethod
    def server_error(operation: str, exc: Exception | None = None) -> HTTPException:
        if exc:
            logger.exception("Server error during %s: %s", operation, exc)
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {operation}",
        )

class PaginatedQuery:
    @staticmethod
    def paginate(
        query: SQLQuery,
        page: int,
        per_page: int,
    ) -> tuple[list, int]:
        total = query.count()
        offset = (page - 1) * per_page
        items = query.offset(offset).limit(per_page).all()
        return items, total

    @staticmethod
    def get_count(query: SQLQuery) -> int:
        return query.count()
