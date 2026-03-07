from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)

class TransactionManager:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.SessionLocal = sessionmaker(
            bind=engine,
            expire_on_commit=False,
            autoflush=True,
        )
        logger.debug("TransactionManager initialized with sessionmaker")

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        session = self.SessionLocal()
        try:
            logger.debug("Session created: %s", id(session))
            yield session
        except Exception as exc:
            logger.warning(
                "Transaction error, rolling back: %s (session=%s)",
                type(exc).__name__,
                id(session),
                exc_info=exc,
            )
            session.rollback()
            raise
        finally:
            session.close()
            logger.debug("Session closed: %s", id(session))

    def shutdown(self) -> None:
        logger.info("Shutting down connection pool")
        try:
            self.engine.dispose()
            logger.info("Connection pool disposed successfully")
        except Exception as exc:
            logger.error("Error disposing connection pool: %s", exc, exc_info=exc)
