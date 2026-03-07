from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.create_table(
        "admin_roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column(
            "permissions", sa.String(length=1000), server_default="", nullable=False
        ),
        sa.Column(
            "is_builtin", sa.Boolean(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("name", name="uq_admin_roles_name"),
    )
    op.create_index("ix_admin_roles_name", "admin_roles", ["name"], unique=False)


    op.create_table(
        "admin_user_roles",
        sa.Column("admin_user_id", sa.Integer(), nullable=False),
        sa.Column("admin_role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["admin_user_id"],
            ["admin_users.id"],
            name="fk_admin_user_roles_user_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["admin_role_id"],
            ["admin_roles.id"],
            name="fk_admin_user_roles_role_id",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_admin_user_roles_user", "admin_user_roles", ["admin_user_id"], unique=False
    )
    op.create_index(
        "ix_admin_user_roles_role", "admin_user_roles", ["admin_role_id"], unique=False
    )


    op.create_table(
        "admin_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("admin_user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["admin_user_id"],
            ["admin_users.id"],
            name="fk_admin_sessions_user_id",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("token_hash", name="uq_admin_sessions_token_hash"),
    )
    op.create_index(
        "ix_admin_sessions_admin_user_id",
        "admin_sessions",
        ["admin_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_admin_sessions_token_hash",
        "admin_sessions",
        ["token_hash"],
        unique=False,
    )
    op.create_index(
        "ix_admin_sessions_expires_at",
        "admin_sessions",
        ["expires_at"],
        unique=False,
    )

def downgrade() -> None:

    op.drop_index("ix_admin_sessions_expires_at", table_name="admin_sessions")
    op.drop_index("ix_admin_sessions_token_hash", table_name="admin_sessions")
    op.drop_index("ix_admin_sessions_admin_user_id", table_name="admin_sessions")
    op.drop_index("ix_admin_user_roles_role", table_name="admin_user_roles")
    op.drop_index("ix_admin_user_roles_user", table_name="admin_user_roles")
    op.drop_index("ix_admin_roles_name", table_name="admin_roles")


    op.drop_table("admin_sessions")
    op.drop_table("admin_user_roles")
    op.drop_table("admin_roles")
