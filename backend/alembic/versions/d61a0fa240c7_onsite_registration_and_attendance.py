"""Add event attendance and on-site registration support.

Revision ID: d61a0fa240c7
Revises: c9e7816b430a
"""
from alembic import op
import sqlalchemy as sa

revision = "d61a0fa240c7"
down_revision = "c9e7816b430a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admin_audit_logs", sa.Column("details", sa.JSON(), server_default=sa.text("'{}'"), nullable=False))
    op.add_column("registration", sa.Column("source", sa.String(length=20), server_default="online", nullable=False))
    op.create_check_constraint("check_registration_source", "registration", "source IN ('online', 'admin', 'onsite')")
    op.add_column("transaction_logs", sa.Column("payment_method", sa.String(length=20), nullable=True))
    op.create_check_constraint("check_transaction_payment_method", "transaction_logs", "payment_method IS NULL OR payment_method IN ('cash', 'upi', 'card')")
    op.create_table(
        "event_attendance",
        sa.Column("attendance_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("registration_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("checked_in_by", sa.Uuid(), nullable=False),
        sa.Column("undone_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("undone_by", sa.Uuid(), nullable=True),
        sa.Column("undo_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("undone_at IS NULL OR (undone_by IS NOT NULL AND undo_reason IS NOT NULL AND length(trim(undo_reason)) > 0)", name="check_attendance_undo_reason"),
        sa.ForeignKeyConstraint(["registration_id"], ["registration.registration_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["event_id"], ["events.event_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("registration_id", name="uq_attendance_registration"),
        sa.UniqueConstraint("event_id", "user_id", name="uq_attendance_event_user"),
    )
    op.create_index("ix_event_attendance_event_id", "event_attendance", ["event_id"])
    op.create_index("ix_event_attendance_user_id", "event_attendance", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_event_attendance_user_id", table_name="event_attendance")
    op.drop_index("ix_event_attendance_event_id", table_name="event_attendance")
    op.drop_table("event_attendance")
    op.drop_constraint("check_transaction_payment_method", "transaction_logs", type_="check")
    op.drop_column("transaction_logs", "payment_method")
    op.drop_constraint("check_registration_source", "registration", type_="check")
    op.drop_column("registration", "source")
    op.drop_column("admin_audit_logs", "details")
