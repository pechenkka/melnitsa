from collections.abc import Generator

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.transaction import TransactionManager

def get_session(request: Request) -> Generator[Session, None, None]:
    transaction_manager: TransactionManager | None = getattr(
        request.app.state, "transaction_manager", None
    )
    if not transaction_manager:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not available. Check DATABASE_URL configuration.",
        )


    with transaction_manager.session_scope() as session:
        yield session

def get_optional_session(request: Request) -> Generator[Session | None, None, None]:
    transaction_manager: TransactionManager | None = getattr(
        request.app.state, "transaction_manager", None
    )
    if not transaction_manager:
        yield None
        return

    with transaction_manager.session_scope() as session:
        yield session
