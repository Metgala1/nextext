
"""add conversation clear timestamp

Revision ID: c834c6e3161d
Revises: 6f6ba8fd5052
Create Date: 2026-12-09 17:19:14.541040
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# Revision identifiers.
revision: str = "c834c6e3161d"
down_revision: str | Sequence[str] | None = "6f6ba8fd5052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add a timestamp recording when a user clears a conversation."""

    op.add_column(
        "conversation_members",
        sa.Column(
            "cleared_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Remove the conversation clear timestamp."""

    op.drop_column(
        "conversation_members",
        "cleared_at",
    )
