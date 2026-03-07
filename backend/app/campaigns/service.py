from __future__ import annotations

import secrets
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.models import Campaign, CampaignEvent, Subscriber

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType

def generate_tracking_token() -> str:
    return secrets.token_urlsafe(32)

def create_campaign(
    session: Session,
    name: str,
    subject: str,
    body_html: str,
    current_user: AdminUserType,
    body_text: str | None = None,
    topic_filter: str | None = None,
    send_at: datetime | None = None,
) -> Campaign:
    total_recipients = count_recipients(session, topic_filter)

    status = "scheduled" if send_at else "draft"

    campaign = Campaign(
        name=name,
        subject=subject,
        html_content=body_html,
        text_content=body_text,
        target_topics=[topic_filter] if topic_filter else None,
        status=status,
        scheduled_at=send_at,
        total_recipients=total_recipients,
        sent_count=0,
        opened_count=0,
        clicked_count=0,
        failed_count=0,
        created_by=current_user.id,
        created_at=datetime.utcnow(),
    )

    session.add(campaign)
    session.commit()
    session.refresh(campaign)

    return campaign

def count_recipients(session: Session, topic_filter: str | None = None) -> int:
    stmt = select(func.count()).select_from(Subscriber).where(
        Subscriber.opt_in_confirmed == True,
        Subscriber.unsubscribed_at.is_(None),
    )

    if topic_filter:

        stmt = stmt.where(
            Subscriber.subscription_topics.contains([topic_filter])
            | (Subscriber.subscription_topics.is_(None))
        )

    return session.scalar(stmt) or 0

def list_campaigns(
    session: Session,
    status: str | None = None,
    created_by: int | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Campaign], int]:
    stmt = select(Campaign)

    if status:
        stmt = stmt.where(Campaign.status == status)
    if created_by is not None:
        stmt = stmt.where(Campaign.created_by == created_by)


    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = session.scalar(count_stmt) or 0


    stmt = stmt.order_by(Campaign.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    campaigns = list(session.scalars(stmt).all())

    return campaigns, total

def get_campaign(session: Session, campaign_id: int) -> Campaign | None:
    return session.get(Campaign, campaign_id)

def update_campaign(
    session: Session,
    campaign_id: int,
    name: str | None = None,
    subject: str | None = None,
    body_html: str | None = None,
    body_text: str | None = None,
    topic_filter: str | None = None,
    send_at: datetime | None = None,
) -> Campaign:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")

    if campaign.status in ("sending", "sent"):
        raise ValueError("Cannot update campaign that is sending or already sent")

    if name is not None:
        campaign.name = name
    if subject is not None:
        campaign.subject = subject
    if body_html is not None:
        campaign.html_content = body_html
    if body_text is not None:
        campaign.text_content = body_text
    if topic_filter is not None:
        campaign.target_topics = [topic_filter] if topic_filter else None

        campaign.total_recipients = count_recipients(session, topic_filter)
    if send_at is not None:
        campaign.scheduled_at = send_at
        campaign.status = "scheduled"

    session.commit()
    session.refresh(campaign)

    return campaign

def schedule_campaign(
    session: Session,
    campaign_id: int,
    send_at: datetime | None = None,
) -> Campaign:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")

    if campaign.status in ("sending", "sent"):
        raise ValueError("Campaign is already sending or sent")

    if send_at:
        campaign.status = "scheduled"
        campaign.scheduled_at = send_at
    else:

        campaign.status = "scheduled"
        campaign.scheduled_at = datetime.utcnow()

    session.commit()
    session.refresh(campaign)

    return campaign

def delete_campaign(session: Session, campaign_id: int) -> bool:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        return False

    if campaign.status in ("sending", "sent"):
        raise ValueError("Cannot delete campaign that is sending or already sent")

    session.delete(campaign)
    session.commit()

    return True

def track_event(
    session: Session,
    campaign_id: int,
    subscriber_id: int,
    event_type: str,
    link_url: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> CampaignEvent:
    event = CampaignEvent(
        campaign_id=campaign_id,
        subscriber_id=subscriber_id,
        event_type=event_type,
        link_url=link_url,
        ip_address=ip_address,
        user_agent=user_agent,
        created_at=datetime.utcnow(),
    )

    session.add(event)


    campaign = session.get(Campaign, campaign_id)
    if campaign:
        if event_type == "sent":
            campaign.sent_count += 1
        elif event_type == "opened":
            campaign.opened_count += 1
        elif event_type == "clicked":
            campaign.clicked_count += 1
        elif event_type in ("bounced", "complained"):
            campaign.failed_count += 1

    session.commit()
    session.refresh(event)

    return event

def get_campaign_stats(session: Session, campaign_id: int) -> dict:
    campaign = session.get(Campaign, campaign_id)
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")


    open_rate = (
        (campaign.opened_count / campaign.sent_count * 100)
        if campaign.sent_count > 0
        else 0.0
    )
    click_rate = (
        (campaign.clicked_count / campaign.sent_count * 100)
        if campaign.sent_count > 0
        else 0.0
    )

    return {
        "campaign_id": campaign.id,
        "total_recipients": campaign.total_recipients,
        "sent_count": campaign.sent_count,
        "opened_count": campaign.opened_count,
        "clicked_count": campaign.clicked_count,
        "failed_count": campaign.failed_count,
        "open_rate": round(open_rate, 2),
        "click_rate": round(click_rate, 2),
    }

def list_campaign_events(
    session: Session,
    campaign_id: int,
    event_type: str | None = None,
    page: int = 1,
    page_size: int = 100,
) -> tuple[list[CampaignEvent], int]:
    stmt = select(CampaignEvent).where(CampaignEvent.campaign_id == campaign_id)

    if event_type:
        stmt = stmt.where(CampaignEvent.event_type == event_type)


    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = session.scalar(count_stmt) or 0


    stmt = stmt.order_by(CampaignEvent.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    events = list(session.scalars(stmt).all())

    return events, total
