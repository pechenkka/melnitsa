from __future__ import annotations

from collections.abc import Generator

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.settings import AppSettings

def create_db_engine(settings: AppSettings) -> Engine:
    database_url = settings.database_url
    if not database_url:
        raise ValueError("DATABASE_URL is not set.")
    is_sqlite = database_url.startswith("sqlite")
    connect_args: dict = {}
    if not is_sqlite and settings.database_connect_timeout_seconds > 0:
        connect_args["connect_timeout"] = settings.database_connect_timeout_seconds
    engine_kwargs: dict = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
    }
    if not is_sqlite:
        engine_kwargs["pool_size"] = settings.database_pool_size
        engine_kwargs["max_overflow"] = settings.database_max_overflow
        engine_kwargs["pool_timeout"] = settings.database_pool_timeout_seconds
        engine_kwargs["pool_recycle"] = settings.database_pool_recycle_seconds
    return create_engine(database_url, **engine_kwargs)

def get_db(request: Request) -> Generator[Session, None, None]:
    from app.api.dependencies import get_session

    yield from get_session(request)
