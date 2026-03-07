from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.create_table(
        "site_settings",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
    )

    op.add_column(
        "news",
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.create_index("ix_news_is_demo", "news", ["is_demo"])

    op.create_table(
        "chatbot_qa",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("keywords", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("answer_ru", sa.Text(), nullable=False),
        sa.Column("translations", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
    )
    op.create_index("ix_chatbot_qa_category", "chatbot_qa", ["category"])
    op.create_index("ix_chatbot_qa_sort_order", "chatbot_qa", ["sort_order"])
    op.create_index("ix_chatbot_qa_is_active", "chatbot_qa", ["is_active"])

    op.create_table(
        "chatbot_suggestions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("text_ru", sa.String(500), nullable=False),
        sa.Column("translations", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "qa_id",
            sa.Integer(),
            sa.ForeignKey("chatbot_qa.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
    )
    op.create_index(
        "ix_chatbot_suggestions_sort_order", "chatbot_suggestions", ["sort_order"]
    )
    op.create_index(
        "ix_chatbot_suggestions_is_active", "chatbot_suggestions", ["is_active"]
    )

def downgrade() -> None:
    op.drop_table("chatbot_suggestions")
    op.drop_index("ix_chatbot_qa_is_active", "chatbot_qa")
    op.drop_index("ix_chatbot_qa_sort_order", "chatbot_qa")
    op.drop_index("ix_chatbot_qa_category", "chatbot_qa")
    op.drop_table("chatbot_qa")
    op.drop_index("ix_news_is_demo", "news")
    op.drop_column("news", "is_demo")
    op.drop_table("site_settings")
