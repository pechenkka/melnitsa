import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Ticket, SLAPolicy
from app.db.session import create_db_engine
from app.notifications.service import notify_sla_breach
from app.settings import app_settings

logger = logging.getLogger(__name__)

def check_sla_breaches():
    engine = create_db_engine(app_settings)

    try:
        with Session(engine) as session:

            now = datetime.utcnow()


            stmt_fr = select(Ticket).where(
                Ticket.status.in_(["new", "assigned", "in_progress"]),
                Ticket.first_response_due.isnot(None),
                Ticket.first_response_due < now,
                Ticket.first_response_at.is_(None),
            )

            breached_fr = list(session.scalars(stmt_fr).all())

            for ticket in breached_fr:
                logger.warning(
                    f"First Response SLA breach: Ticket #{ticket.ticket_number}"
                )

                if ticket.assigned_to:
                    notify_sla_breach(
                        session=session,
                        ticket_id=ticket.id,
                        ticket_number=ticket.ticket_number,
                        breach_type="first_response",
                        operator_id=ticket.assigned_to,
                    )


            stmt_res = select(Ticket).where(
                Ticket.status.in_(["new", "assigned", "in_progress", "waiting"]),
                Ticket.resolution_due.isnot(None),
                Ticket.resolution_due < now,
                Ticket.resolved_at.is_(None),
            )

            breached_res = list(session.scalars(stmt_res).all())

            for ticket in breached_res:
                logger.warning(
                    f"Resolution SLA breach: Ticket #{ticket.ticket_number}"
                )

                if ticket.assigned_to:
                    notify_sla_breach(
                        session=session,
                        ticket_id=ticket.id,
                        ticket_number=ticket.ticket_number,
                        breach_type="resolution",
                        operator_id=ticket.assigned_to,
                    )

            if breached_fr or breached_res:
                logger.info(
                    f"SLA monitor: {len(breached_fr)} FR breaches, "
                    f"{len(breached_res)} resolution breaches"
                )

    except Exception as e:
        logger.exception(f"Error in SLA monitor: {e}")
    finally:
        engine.dispose()

if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)
    logger.info("Running SLA monitor check...")
    check_sla_breaches()
    logger.info("SLA monitor check completed.")
