"""add message reply reference

Revision ID: 4a26febc7a4d
Revises: 5e9d5ba15386
Create Date: 2026-12-05 16:23:48.397203

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '4a26febc7a4d'
down_revision: str | Sequence[str] | None = '5e9d5ba15386'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "messages",
        sa.Column("reply_to_message_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_messages_reply_to_message_id_messages",
        "messages",
        "messages",
        ["reply_to_message_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "fk_messages_reply_to_message_id_messages",
        "messages",
        type_="foreignkey",
    )
    op.drop_column("messages", "reply_to_message_id")