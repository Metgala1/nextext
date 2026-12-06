
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PinnedMessage(Base):
    __tablename__ = "pinned_messages"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
            name="fk_pinned_messages_conversation_id_conversations",
        ),
        nullable=False,
    )

    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "messages.id",
            ondelete="CASCADE",
            name="fk_pinned_messages_message_id_messages",
        ),
        nullable=False,
    )

    # "personal" or "group"
    scope: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Owner of a personal pin.
    # NULL for a shared group pin.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
            name="fk_pinned_messages_user_id_users",
        ),
        nullable=True,
    )

    # User who originally created the pin.
    # Can become NULL if that account is deleted.
    pinned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
            name="fk_pinned_messages_pinned_by_user_id_users",
        ),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "scope IN ('personal', 'group')",
            name="check_pinned_messages_scope",
        ),
        CheckConstraint(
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
            name="check_pinned_messages_scope_owner",
        ),

        # One personal pin per user per conversation.
        Index(
            "uq_pinned_messages_personal",
            "conversation_id",
            "user_id",
            unique=True,
            postgresql_where=text("scope = 'personal'"),
        ),

        # One shared pin per group conversation.
        Index(
            "uq_pinned_messages_group",
            "conversation_id",
            unique=True,
            postgresql_where=text("scope = 'group'"),
        ),

        Index(
            "ix_pinned_messages_message_id",
            "message_id",
        ),
    )
