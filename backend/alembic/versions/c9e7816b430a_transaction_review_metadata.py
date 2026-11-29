"""Add transaction review metadata.

Revision ID: c9e7816b430a
Revises: b7c14d08e921
"""
from alembic import op
import sqlalchemy as sa

revision = "c9e7816b430a"
down_revision = "b7c14d08e921"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transaction_logs", sa.Column("reviewed_by", sa.Uuid(), nullable=True))
    op.add_column("transaction_logs", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("transaction_logs", sa.Column("review_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("transaction_logs", "review_reason")
    op.drop_column("transaction_logs", "reviewed_at")
    op.drop_column("transaction_logs", "reviewed_by")
