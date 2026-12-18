
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.message_attachment import MessageAttachment


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    storage_provider: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="supabase",
        server_default="supabase",
    )

    bucket: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    storage_key: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    file_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    mime_type: Mapped[str] = mapped_column(
        String(127),
        nullable=False,
    )

    media_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    width: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    height: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    duration_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    uploaded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    message_links: Mapped[list[MessageAttachment]] = relationship(
        "MessageAttachment",
        back_populates="attachment",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "storage_provider",
            "bucket",
            "storage_key",
            name="uq_attachments_storage_location",
        ),
        Index(
            "ix_attachments_uploaded_by_user_id",
            "uploaded_by_user_id",
        ),
        CheckConstraint(
            "media_type IN ('image', 'video', 'audio', 'document')",
            name="check_attachments_media_type",
        ),
        CheckConstraint(
            "size_bytes > 0",
            name="check_attachments_size_positive",
        ),
        CheckConstraint(
            "(width IS NULL OR width > 0) "
            "AND (height IS NULL OR height > 0)",
            name="check_attachments_dimensions_positive",
        ),
        CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds > 0",
            name="check_attachments_duration_positive",
        ),
        CheckConstraint(
            "status IN ('pending', 'ready', 'failed')",
            name="check_attachments_status",
        ),
    )
