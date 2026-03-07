from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    Column,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser


admin_user_role = Table(
    "admin_user_roles",
    Base.metadata,
    Column("admin_user_id", ForeignKey("admin_users.id", ondelete="CASCADE")),
    Column("admin_role_id", ForeignKey("admin_roles.id", ondelete="CASCADE")),
    Index("ix_admin_user_roles_user", "admin_user_id"),
    Index("ix_admin_user_roles_role", "admin_role_id"),
    UniqueConstraint("admin_user_id", "admin_role_id", name="uq_admin_user_role"),
)

class AdminRole(Base):
    __tablename__ = "admin_roles"
    __table_args__ = (Index("ix_admin_roles_name", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(String(500))


    permissions: Mapped[str] = mapped_column(String(1000), server_default="")
    is_builtin: Mapped[bool] = mapped_column(
        default=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    users: Mapped[list["AdminUser"]] = relationship(
        "AdminUser", secondary=admin_user_role, back_populates="roles"
    )

class AdminPermission:
    NEWS_READ = "news.read"
    NEWS_CREATE = "news.create"
    NEWS_UPDATE = "news.update"
    NEWS_DELETE = "news.delete"


    LEADS_READ = "leads.read"
    LEADS_UPDATE = "leads.update"
    LEADS_DELETE = "leads.delete"
    EVENTS_READ = "events.read"
    EVENTS_DELETE = "events.delete"


    SUBSCRIBERS_READ = "subscribers.read"
    SUBSCRIBERS_UPDATE = "subscribers.update"
    SUBSCRIBERS_DELETE = "subscribers.delete"
    SUBSCRIBERS_EXPORT = "subscribers.export"


    AUDIT_READ = "audit.read"


    ADMIN_READ = "admin.read"
    ADMIN_CREATE = "admin.create"
    ADMIN_UPDATE = "admin.update"
    ADMIN_DELETE = "admin.delete"


    EXPORT_CSV = "export.csv"


    SETTINGS_READ = "settings.read"
    SETTINGS_UPDATE = "settings.update"


    DASHBOARD_READ = "dashboard.read"
    STATS_READ = "stats.read"


    TICKETS_VIEW = "tickets.view"
    TICKETS_VIEW_ALL = "tickets.view_all"
    TICKETS_CREATE = "tickets.create"
    TICKETS_UPDATE = "tickets.update"
    TICKETS_ASSIGN = "tickets.assign"
    TICKETS_DELETE = "tickets.delete"
    TICKETS_EXPORT = "tickets.export"


    SLA_VIEW = "sla.view"
    SLA_MANAGE = "sla.manage"


    MACROS_CREATE = "macros.create"
    MACROS_USE = "macros.use"


    CONTENT_DRAFT = "content.draft"
    CONTENT_SUBMIT_REVIEW = "content.submit_review"
    CONTENT_REVIEW = "content.review"
    CONTENT_APPROVE = "content.approve"
    CONTENT_PUBLISH = "content.publish"
    CONTENT_ROLLBACK = "content.rollback"


    MEDIA_UPLOAD = "media.upload"
    MEDIA_MANAGE = "media.manage"
    MEDIA_DELETE = "media.delete"


    CAMPAIGNS_VIEW = "campaigns.view"
    CAMPAIGNS_CREATE = "campaigns.create"
    CAMPAIGNS_SEND = "campaigns.send"


    NOTIFICATIONS_VIEW = "notifications.view"
    NOTIFICATIONS_MANAGE = "notifications.manage"


    CHATBOT_MANAGE = "chatbot.manage"


    SUPERUSER = "superuser"

    ALL_PERMISSIONS = [

        NEWS_READ,
        NEWS_CREATE,
        NEWS_UPDATE,
        NEWS_DELETE,
        LEADS_READ,
        LEADS_UPDATE,
        LEADS_DELETE,
        EVENTS_READ,
        EVENTS_DELETE,
        SUBSCRIBERS_READ,
        SUBSCRIBERS_UPDATE,
        SUBSCRIBERS_DELETE,
        SUBSCRIBERS_EXPORT,
        AUDIT_READ,
        ADMIN_READ,
        ADMIN_CREATE,
        ADMIN_UPDATE,
        ADMIN_DELETE,
        EXPORT_CSV,
        SETTINGS_READ,
        SETTINGS_UPDATE,
        DASHBOARD_READ,
        STATS_READ,

        TICKETS_VIEW,
        TICKETS_VIEW_ALL,
        TICKETS_CREATE,
        TICKETS_UPDATE,
        TICKETS_ASSIGN,
        TICKETS_DELETE,
        TICKETS_EXPORT,
        SLA_VIEW,
        SLA_MANAGE,
        MACROS_CREATE,
        MACROS_USE,
        CONTENT_DRAFT,
        CONTENT_SUBMIT_REVIEW,
        CONTENT_REVIEW,
        CONTENT_APPROVE,
        CONTENT_PUBLISH,
        CONTENT_ROLLBACK,
        MEDIA_UPLOAD,
        MEDIA_MANAGE,
        MEDIA_DELETE,
        CAMPAIGNS_VIEW,
        CAMPAIGNS_CREATE,
        CAMPAIGNS_SEND,
        NOTIFICATIONS_VIEW,
        NOTIFICATIONS_MANAGE,
        CHATBOT_MANAGE,
    ]

    @staticmethod
    def superuser_permissions() -> str:
        return ",".join(AdminPermission.ALL_PERMISSIONS)

    @staticmethod
    def editor_permissions() -> str:
        return ",".join(
            [
                AdminPermission.NEWS_READ,
                AdminPermission.NEWS_CREATE,
                AdminPermission.NEWS_UPDATE,
                AdminPermission.LEADS_READ,
                AdminPermission.EVENTS_READ,
                AdminPermission.SUBSCRIBERS_READ,
                AdminPermission.AUDIT_READ,
                AdminPermission.DASHBOARD_READ,
                AdminPermission.STATS_READ,

                AdminPermission.CONTENT_DRAFT,
                AdminPermission.CONTENT_SUBMIT_REVIEW,
                AdminPermission.MEDIA_UPLOAD,
                AdminPermission.MEDIA_MANAGE,
            ]
        )

    @staticmethod
    def viewer_permissions() -> str:
        return ",".join(
            [
                AdminPermission.NEWS_READ,
                AdminPermission.LEADS_READ,
                AdminPermission.EVENTS_READ,
                AdminPermission.SUBSCRIBERS_READ,
                AdminPermission.AUDIT_READ,
                AdminPermission.DASHBOARD_READ,
                AdminPermission.STATS_READ,
                AdminPermission.TICKETS_VIEW,
            ]
        )

    @staticmethod
    def operator_permissions() -> str:
        return ",".join(
            [
                AdminPermission.TICKETS_VIEW,
                AdminPermission.TICKETS_CREATE,
                AdminPermission.TICKETS_UPDATE,
                AdminPermission.MACROS_USE,
                AdminPermission.LEADS_READ,
                AdminPermission.NEWS_READ,
                AdminPermission.AUDIT_READ,
                AdminPermission.DASHBOARD_READ,
            ]
        )

    @staticmethod
    def analyst_permissions() -> str:
        return ",".join(
            [
                AdminPermission.LEADS_READ,
                AdminPermission.EVENTS_READ,
                AdminPermission.TICKETS_VIEW_ALL,
                AdminPermission.NEWS_READ,
                AdminPermission.CAMPAIGNS_VIEW,
                AdminPermission.AUDIT_READ,
                AdminPermission.SUBSCRIBERS_READ,
                AdminPermission.EXPORT_CSV,
                AdminPermission.TICKETS_EXPORT,
                AdminPermission.SUBSCRIBERS_EXPORT,
                AdminPermission.DASHBOARD_READ,
                AdminPermission.STATS_READ,
            ]
        )

    @staticmethod
    def admin_permissions() -> str:
        return ",".join(
            [

                AdminPermission.SETTINGS_READ,
                AdminPermission.SETTINGS_UPDATE,

                AdminPermission.CHATBOT_MANAGE,

                AdminPermission.ADMIN_READ,
                AdminPermission.ADMIN_CREATE,
                AdminPermission.ADMIN_UPDATE,
                AdminPermission.ADMIN_DELETE,

                AdminPermission.LEADS_READ,
                AdminPermission.LEADS_UPDATE,
                AdminPermission.LEADS_DELETE,
                AdminPermission.EVENTS_READ,
                AdminPermission.EVENTS_DELETE,

                AdminPermission.TICKETS_VIEW_ALL,
                AdminPermission.TICKETS_CREATE,
                AdminPermission.TICKETS_UPDATE,
                AdminPermission.TICKETS_ASSIGN,
                AdminPermission.TICKETS_DELETE,
                AdminPermission.TICKETS_EXPORT,

                AdminPermission.NEWS_READ,
                AdminPermission.NEWS_CREATE,
                AdminPermission.NEWS_UPDATE,
                AdminPermission.NEWS_DELETE,
                AdminPermission.CONTENT_DRAFT,
                AdminPermission.CONTENT_SUBMIT_REVIEW,
                AdminPermission.CONTENT_REVIEW,
                AdminPermission.CONTENT_APPROVE,
                AdminPermission.CONTENT_PUBLISH,
                AdminPermission.CONTENT_ROLLBACK,

                AdminPermission.MEDIA_UPLOAD,
                AdminPermission.MEDIA_MANAGE,
                AdminPermission.MEDIA_DELETE,

                AdminPermission.CAMPAIGNS_VIEW,
                AdminPermission.CAMPAIGNS_CREATE,
                AdminPermission.CAMPAIGNS_SEND,

                AdminPermission.SLA_VIEW,
                AdminPermission.SLA_MANAGE,

                AdminPermission.AUDIT_READ,
                AdminPermission.EXPORT_CSV,

                AdminPermission.DASHBOARD_READ,
                AdminPermission.STATS_READ,
            ]
        )
