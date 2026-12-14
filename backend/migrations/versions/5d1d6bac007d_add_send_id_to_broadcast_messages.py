"""add send_id to broadcast_messages

Revision ID: 5d1d6bac007d
Revises: b8b2ca4c48ce
Create Date: 2026-12-14 10:23:28.249659

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5d1d6bac007d'
down_revision: Union[str, Sequence[str], None] = 'b8b2ca4c48ce'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. Add the column as nullable so existing rows are allowed.
    op.add_column(
        "broadcast_messages",
        sa.Column("send_id", sa.Uuid(), nullable=True),
    )

    # 2. Give any existing row its own send id.
    op.execute(
        "UPDATE broadcast_messages "
        "SET send_id = gen_random_uuid() "
        "WHERE send_id IS NULL"
    )

    # 3. Now that every row has a value, make it required.
    op.alter_column(
        "broadcast_messages",
        "send_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )

    op.create_index(
        "ix_broadcast_messages_send_id",
        "broadcast_messages",
        ["send_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_broadcast_messages_send_id",
        table_name="broadcast_messages",
    )
    op.drop_column("broadcast_messages", "send_id")
