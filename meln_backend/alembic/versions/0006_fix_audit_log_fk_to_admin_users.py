from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

def upgrade() -> None:

    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.drop_constraint("audit_logs_ibfk_1", type_="foreignkey")
        batch_op.create_foreign_key(
            "fk_audit_logs_admin_user_id",
            "admin_users",
            ["admin_id"],
            ["id"],
            ondelete="SET NULL",
        )

def downgrade() -> None:
    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.drop_constraint("fk_audit_logs_admin_user_id", type_="foreignkey")
        batch_op.create_foreign_key(
            "audit_logs_ibfk_1",
            "admins",
            ["admin_id"],
            ["id"],
        )
