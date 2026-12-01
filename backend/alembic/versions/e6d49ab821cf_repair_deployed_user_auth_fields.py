"""Restore auth fields omitted from an already-deployed checkout revision.

Revision ID: e6d49ab821cf
Revises: d61a0fa240c7
"""
from alembic import op
import sqlalchemy as sa


revision = "e6d49ab821cf"
down_revision = "d61a0fa240c7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("uid", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("role", sa.String(length=20), server_default="user", nullable=False))
    op.add_column("users", sa.Column("account_status", sa.String(length=20), server_default="active", nullable=False))
    op.create_unique_constraint("uq_users_uid", "users", ["uid"])
    op.create_check_constraint("check_user_role", "users", "role IN ('user','admin')")
    op.create_check_constraint("check_user_account_status", "users", "account_status IN ('active','inactive')")
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)


def downgrade() -> None:
    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_constraint("check_user_account_status", "users", type_="check")
    op.drop_constraint("check_user_role", "users", type_="check")
    op.drop_constraint("uq_users_uid", "users", type_="unique")
    op.drop_column("users", "account_status")
    op.drop_column("users", "role")
    op.drop_column("users", "uid")
