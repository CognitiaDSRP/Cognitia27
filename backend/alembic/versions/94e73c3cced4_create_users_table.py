
"""create users table

Revision ID: 94e73c3cced4
Revises:
Create Date: 2026-11-22 17:55:43.922880
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = '94e73c3cced4'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        'users',

        sa.Column('id', sa.Integer(), nullable=False),

        sa.Column('unstop_username', sa.String(100), nullable=True),

        sa.Column('unstop_email', sa.String(255), nullable=True),

        sa.Column('phone_number', sa.String(20), nullable=False),

        sa.Column('college_name', sa.String(200), nullable=False),

        sa.Column(
            'account_status',
            sa.String(20),
            nullable=False,
            server_default=sa.text("'active'")
        ),

        sa.Column(
            'unstop_status',
            sa.String(20),
            nullable=False,
            server_default=sa.text("'UNKNOWN'")
        ),

        sa.PrimaryKeyConstraint('id'),

        sa.UniqueConstraint(
            'unstop_username',
            name='uq_users_unstop_username'
        ),

        sa.UniqueConstraint(
            'unstop_email',
            name='uq_users_unstop_email'
        ),

        sa.CheckConstraint(
            "account_status IN ('active', 'inactive')",
            name='check_account_status'
        ),

        sa.CheckConstraint(
            "unstop_status IN ('active', 'inactive', 'UNKNOWN')",
            name='check_unstop_status'
        )
    )


def downgrade() -> None:

    op.drop_table('users')
