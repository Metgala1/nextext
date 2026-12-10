
"""add edited_at to messages

Revision ID: 2e77fb797936
Revises: 81d2dc1c4e5f
Create Date: 2026-12-10 19:59:20.231036

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "2e77fb797936"
down_revision: Union[str, Sequence[str], None] = "81d2dc1c4e5f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "messages",
        sa.Column(
            "edited_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("messages", "edited_at")
