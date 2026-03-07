from __future__ import annotations

from fastapi import HTTPException, status

class AppException(HTTPException):
    def __init__(
        self,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail: str = "Internal server error",
        *,
        log_message: str | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.log_message = log_message or detail

class NotFoundError(AppException):
    def __init__(self, entity: str = "Resource", *, log_message: str | None = None):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{entity} not found",
            log_message=log_message,
        )

class ConflictError(AppException):
    def __init__(self, detail: str = "Conflict", *, log_message: str | None = None):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
            log_message=log_message,
        )

class ValidationError(AppException):
    def __init__(
        self, detail: str = "Validation error", *, log_message: str | None = None
    ):
        super().__init__(
            status_code=422,
            detail=detail,
            log_message=log_message,
        )

class DatabaseError(AppException):
    def __init__(self, *, log_message: str | None = None):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
            log_message=log_message or "Database operation failed",
        )

class RateLimitError(AppException):
    def __init__(self, *, log_message: str | None = None):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests",
            log_message=log_message,
        )
