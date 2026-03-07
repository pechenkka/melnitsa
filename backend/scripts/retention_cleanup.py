from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_SCRIPT_DIR)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.db.models.leads import Lead, LeadEvent, Subscriber

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("retention_cleanup")

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Delete database records older than the retention period.",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=None,
        help=(
            "Number of days to retain records. "
            "Defaults to RETENTION_DAYS env var, then 90."
        ),
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help=("SQLAlchemy database URL. "  "Defaults to DATABASE_URL env var."),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Show what would be deleted without actually deleting.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Maximum number of records to delete per batch (default: 1000).",
    )
    return parser.parse_args()

def _resolve_retention_days(cli_value: int | None) -> int:
    if cli_value is not None:
        return cli_value
    env_value = os.getenv("RETENTION_DAYS", "").strip()
    if env_value:
        try:
            return int(env_value)
        except ValueError:
            logger.warning(
                "Invalid RETENTION_DAYS env value '%s', falling back to 90.",
                env_value,
            )
    return 90

def _resolve_database_url(cli_value: str | None) -> str:
    url = cli_value or os.getenv("DATABASE_URL", "").strip()
    if not url:
        logger.error(
            "DATABASE_URL is not set. Provide --database-url or set the env var."
        )
        sys.exit(1)
    return url

def _delete_old_records(
    session: Session,
    model: type,
    cutoff: datetime,
    *,
    dry_run: bool,
    batch_size: int,
    timestamp_column: str = "created_at",
) -> int:
    table_name = getattr(model, "__tablename__", model.__name__)
    column = getattr(model, timestamp_column)


    count_query = select(func.count()).select_from(model).where(column < cutoff)
    total_count = session.execute(count_query).scalar() or 0

    if total_count == 0:
        logger.info("  %s: no records older than %s", table_name, cutoff.date())
        return 0

    if dry_run:
        logger.info(
            "  %s: would delete %d records older than %s (dry run)",
            table_name,
            total_count,
            cutoff.date(),
        )
        return total_count


    deleted_total = 0
    while deleted_total < total_count:

        id_query = select(model.id).where(column < cutoff).limit(batch_size)
        ids_to_delete = [row[0] for row in session.execute(id_query).all()]

        if not ids_to_delete:
            break

        session.query(model).filter(model.id.in_(ids_to_delete)).delete(
            synchronize_session=False
        )
        session.commit()
        deleted_total += len(ids_to_delete)
        logger.info(
            "  %s: deleted batch of %d (total so far: %d / %d)",
            table_name,
            len(ids_to_delete),
            deleted_total,
            total_count,
        )

    logger.info("  %s: deleted %d records total", table_name, deleted_total)
    return deleted_total

def main() -> int:
    args = _parse_args()

    retention_days = _resolve_retention_days(args.retention_days)
    database_url = _resolve_database_url(args.database_url)
    dry_run = args.dry_run
    batch_size = args.batch_size

    if retention_days <= 0:
        logger.error(
            "RETENTION_DAYS must be a positive integer, got %d.", retention_days
        )
        return 1

    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    mode_label = "DRY RUN" if dry_run else "LIVE"
    logger.info("=" * 60)
    logger.info("Retention cleanup [%s]", mode_label)
    logger.info("  Retention days : %d", retention_days)
    logger.info("  Cutoff date    : %s", cutoff.date())
    logger.info("  Batch size     : %d", batch_size)
    logger.info("=" * 60)

    engine = create_engine(database_url, pool_pre_ping=True)

    try:
        with Session(engine) as session:

            events_deleted = _delete_old_records(
                session,
                LeadEvent,
                cutoff,
                dry_run=dry_run,
                batch_size=batch_size,
            )

            leads_deleted = _delete_old_records(
                session,
                Lead,
                cutoff,
                dry_run=dry_run,
                batch_size=batch_size,
            )

            subscribers_deleted = _delete_old_records(
                session,
                Subscriber,
                cutoff,
                dry_run=dry_run,
                batch_size=batch_size,
            )
    except Exception as exc:
        logger.exception("Retention cleanup failed: %s", exc)
        return 1
    finally:
        engine.dispose()

    total = events_deleted + leads_deleted + subscribers_deleted
    logger.info("-" * 60)
    logger.info(
        "Summary: events=%d, leads=%d, subscribers=%d, total=%d%s",
        events_deleted,
        leads_deleted,
        subscribers_deleted,
        total,
        " (dry run)" if dry_run else "",
    )
    logger.info("Retention cleanup completed successfully.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
