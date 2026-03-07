import logging
import smtplib
import time
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Campaign, Subscriber, CampaignEvent
from app.db.session import create_db_engine
from app.campaigns.service import track_event
from app.notifications.service import notify_campaign_sent
from app.settings import app_settings

logger = logging.getLogger(__name__)

_RETRY_DELAYS = (1, 4, 16)


_SMTP_CONNECTION_ERRORS = (
    smtplib.SMTPConnectError,
    smtplib.SMTPServerDisconnected,
    ConnectionRefusedError,
    OSError,
)

def send_email(
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str | None,
    tracking_pixel_url: str | None = None,
) -> bool:
    if not app_settings.mail_enabled:
        logger.warning("Mail is disabled, skipping email send")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = app_settings.mail_from
        msg["To"] = to_email
        msg["Subject"] = subject


        if text_body:
            msg.attach(MIMEText(text_body, "plain"))


        html_with_tracking = html_body
        if tracking_pixel_url:
            html_with_tracking += f'<img src="{tracking_pixel_url}" width="1" height="1" />'

        msg.attach(MIMEText(html_with_tracking, "html"))
    except Exception as e:
        logger.error("Failed to build email for %s: %s", to_email, e)
        return False

    last_exc: Exception | None = None
    for attempt in range(len(_RETRY_DELAYS) + 1):
        try:
            with smtplib.SMTP(app_settings.smtp_host, app_settings.smtp_port) as server:
                try:
                    server.starttls()
                except smtplib.SMTPNotSupportedError:

                    pass
                server.send_message(msg)
            logger.info("Email sent to %s: %s", to_email, subject)
            return True
        except Exception as exc:
            last_exc = exc
            if attempt < len(_RETRY_DELAYS):
                delay = _RETRY_DELAYS[attempt]
                logger.warning(
                    "Attempt %d/%d failed for %s, retrying in %ds: %s",
                    attempt + 1,
                    len(_RETRY_DELAYS) + 1,
                    to_email,
                    delay,
                    exc,
                )
                time.sleep(delay)


    logger.error(
        "Failed to send email to %s after %d attempts: %s",
        to_email,
        len(_RETRY_DELAYS) + 1,
        last_exc,
    )
    if isinstance(last_exc, _SMTP_CONNECTION_ERRORS):
        raise last_exc
    return False

def process_campaign(session: Session, campaign: Campaign):
    logger.info(f"Processing campaign: {campaign.name} (ID: {campaign.id})")


    stmt = select(Subscriber).where(
        Subscriber.opt_in_confirmed == True,
        Subscriber.is_active == True,
        Subscriber.unsubscribed_at.is_(None),
    )

    if campaign.target_topics:
        stmt = stmt.where(
            Subscriber.subscription_topics.contains(campaign.target_topics)
            | (Subscriber.subscription_topics.is_(None))
        )

    recipients = list(session.scalars(stmt).all())

    logger.info(f"Found {len(recipients)} recipients for campaign {campaign.id}")


    campaign.status = "sending"
    session.commit()

    sent_count = 0
    failed_count = 0

    for subscriber in recipients:

        base_url = app_settings.public_url or "http://localhost:8000"
        tracking_pixel_url = (
            f"{base_url}/api/campaigns/{campaign.id}/track/"
            f"{subscriber.id}/opened"
        )


        unsubscribe_url = (
            f"{base_url}/api/unsubscribe/{subscriber.unsubscribe_token}"
        )
        html_body = campaign.html_content.replace("{{unsubscribe_url}}", unsubscribe_url)
        text_body = (
            campaign.text_content.replace("{{unsubscribe_url}}", unsubscribe_url)
            if campaign.text_content
            else None
        )


        try:
            success = send_email(
                to_email=subscriber.email,
                subject=campaign.subject,
                html_body=html_body,
                text_body=text_body,
                tracking_pixel_url=tracking_pixel_url,
            )
        except _SMTP_CONNECTION_ERRORS as conn_exc:

            logger.error(
                "SMTP connection failure on campaign %s (subscriber %s): %s",
                campaign.id,
                subscriber.id,
                conn_exc,
            )
            campaign.status = "failed"
            error_event = CampaignEvent(
                campaign_id=campaign.id,
                subscriber_id=subscriber.id,
                event_type="error",

                link_url=str(conn_exc)[:500],
                created_at=datetime.utcnow(),
            )
            session.add(error_event)
            session.commit()
            return

        if success:

            track_event(
                session=session,
                campaign_id=campaign.id,
                subscriber_id=subscriber.id,
                event_type="sent",
            )
            sent_count += 1


            subscriber.emails_sent += 1
            subscriber.last_email_sent_at = datetime.utcnow()
        else:

            track_event(
                session=session,
                campaign_id=campaign.id,
                subscriber_id=subscriber.id,
                event_type="bounced",
            )
            failed_count += 1


        if (sent_count + failed_count) % 10 == 0:
            session.commit()


    campaign.status = "sent"
    campaign.sent_at = datetime.utcnow()
    campaign.sent_count = sent_count
    session.commit()


    notify_campaign_sent(
        session=session,
        campaign_id=campaign.id,
        campaign_name=campaign.name,
        recipients_count=sent_count,
        creator_id=campaign.created_by,
    )

    logger.info(
        f"Campaign {campaign.id} completed: {sent_count} sent, {failed_count} failed"
    )

def process_scheduled_campaigns():
    engine = create_db_engine(app_settings)

    try:
        with Session(engine) as session:
            now = datetime.utcnow()


            stmt = select(Campaign).where(
                Campaign.status == "scheduled",
                Campaign.scheduled_at <= now,
            )

            campaigns = list(session.scalars(stmt).all())

            logger.info(f"Found {len(campaigns)} campaigns to process")

            for campaign in campaigns:
                try:
                    process_campaign(session, campaign)
                except Exception as e:
                    logger.exception(f"Error processing campaign {campaign.id}: {e}")
                    campaign.status = "failed"
                    session.commit()

    except Exception as e:
        logger.exception(f"Error in campaign sender: {e}")
    finally:
        engine.dispose()

if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)
    logger.info("Running campaign sender...")
    process_scheduled_campaigns()
    logger.info("Campaign sender completed.")
