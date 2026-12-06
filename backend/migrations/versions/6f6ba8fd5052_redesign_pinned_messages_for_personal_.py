
"""redesign pinned messages for personal and group scopes

Revision ID: 6f6ba8fd5052
Revises: 912624e1fea8
Create Date: 2026-12-06 10:13:40.922065

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6f6ba8fd5052"
down_revision: str | Sequence[str] | None = "912624e1fea8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""

    # Add the new columns.
    # The existing table is empty, so NOT NULL is safe here.
    op.add_column(
        "pinned_messages",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
    )

    op.add_column(
        "pinned_messages",
        sa.Column("scope", sa.String(length=20), nullable=False),
    )

    op.add_column(
        "pinned_messages",
        sa.Column("pinned_by_user_id", sa.Uuid(), nullable=True),
    )

    # Allow NULL user_id for shared group pins.
    op.alter_column(
        "pinned_messages",
        "user_id",
        existing_type=sa.UUID(),
        nullable=True,
    )

    # Remove the old uniqueness rule.
    op.drop_constraint(
        "uq_pinned_messages_user_message",
        "pinned_messages",
        type_="unique",
    )

    # Add scope validation.
    op.create_check_constraint(
        "check_pinned_messages_scope",
        "pinned_messages",
        "scope IN ('personal', 'group')",
    )

    # Add ownership validation.
    op.create_check_constraint(
        "check_pinned_messages_scope_owner",
        "pinned_messages",
        """
        (
            scope = 'personal'
            AND user_id IS NOT NULL
            AND (
                pinned_by_user_id IS NULL
                OR pinned_by_user_id = user_id
            )
        )
        OR
        (
            scope = 'group'
            AND user_id IS NULL
        )
        """,
    )

    # One personal pin per user per conversation.
    op.create_index(
        "uq_pinned_messages_personal",
        "pinned_messages",
        ["conversation_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("scope = 'personal'"),
    )

    # One shared pin per group conversation.
    op.create_index(
        "uq_pinned_messages_group",
        "pinned_messages",
        ["conversation_id"],
        unique=True,
        postgresql_where=sa.text("scope = 'group'"),
    )

    # New foreign keys.
    op.create_foreign_key(
        "fk_pinned_messages_conversation_id_conversations",
        "pinned_messages",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_pinned_messages_pinned_by_user_id_users",
        "pinned_messages",
        "users",
        ["pinned_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Revert schema changes."""

    # The old schema cannot represent shared group pins.
    # Refuse to downgrade rather than silently lose or corrupt data.
    connection = op.get_bind()

    shared_pin_count = connection.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM pinned_messages
            WHERE scope = 'group'
            """
        )
    ).scalar_one()

    if shared_pin_count:
        raise RuntimeError(
            "Cannot downgrade pinned_messages while shared group pins exist. "
            "Remove or migrate those pins before downgrading."
        )

    # Remove new foreign keys.
    op.drop_constraint(
        "fk_pinned_messages_pinned_by_user_id_users",
        "pinned_messages",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_pinned_messages_conversation_id_conversations",
        "pinned_messages",
        type_="foreignkey",
    )

    # Remove new indexes.
    op.drop_index(
        "uq_pinned_messages_group",
        table_name="pinned_messages",
    )

    op.drop_index(
        "uq_pinned_messages_personal",
        table_name="pinned_messages",
    )

    # Remove new check constraints.
    op.drop_constraint(
        "check_pinned_messages_scope_owner",
        "pinned_messages",
        type_="check",
    )

    op.drop_constraint(
        "check_pinned_messages_scope",
        "pinned_messages",
        type_="check",
    )

    # Restore the old uniqueness rule.
    op.create_unique_constraint(
        "uq_pinned_messages_user_message",
        "pinned_messages",
        ["user_id", "message_id"],
    )

    # Restore the original non-null requirement.
    op.alter_column(
        "pinned_messages",
        "user_id",
        existing_type=sa.UUID(),
        nullable=False,
    )

    # Remove the new columns.
    op.drop_column("pinned_messages", "pinned_by_user_id")
    op.drop_column("pinned_messages", "scope")
    op.drop_column("pinned_messages", "conversation_id")
