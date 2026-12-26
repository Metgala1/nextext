
import uuid

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.contact import Contact
from app.models.user import User


class ContactRepository:

    @staticmethod
    async def create(
        db: AsyncSession,
        *,
        owner_id: uuid.UUID,
        contact_user_id: uuid.UUID,
    ) -> Contact:
        contact = Contact(
            owner_id=owner_id,
            contact_user_id=contact_user_id,
        )

        db.add(contact)
        await db.flush()

        return contact

    @staticmethod
    async def get_by_owner(
        db: AsyncSession,
        owner_id: uuid.UUID,
    ):
        result = await db.execute(
            select(Contact, User)
            .join(
                User,
                Contact.contact_user_id == User.id,
            )
            .where(
                Contact.owner_id == owner_id,
                User.is_active.is_(True),
            )
            .order_by(Contact.created_at.desc())
        )

        return result.all()

    @staticmethod
    async def get_by_id_for_owner(
        db: AsyncSession,
        contact_id: uuid.UUID,
        owner_id: uuid.UUID,
    ) -> Contact | None:
        result = await db.execute(
            select(Contact).where(
                Contact.id == contact_id,
                Contact.owner_id == owner_id,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def delete(
        db: AsyncSession,
        contact: Contact,
    ) -> None:
        await db.delete(contact)
        await db.flush()

    @staticmethod
    async def get_by_owner_and_contact_user(
        db: AsyncSession,
        owner_id: uuid.UUID,
        contact_user_id: uuid.UUID,
    ) -> Contact | None:
        result = await db.execute(
            select(Contact).where(
                Contact.owner_id == owner_id,
                Contact.contact_user_id == contact_user_id,
            )
        )

        return result.scalar_one_or_none()
    
    
    @staticmethod
    async def get_contact_owner_ids(
        db: AsyncSession,
        contact_user_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        result = await db.execute(
            select(Contact.owner_id)
            .join(
                User,
                Contact.owner_id == User.id,
            )
            .where(
                Contact.contact_user_id == contact_user_id,
                User.is_active.is_(True),
            )
        )

        return list(result.scalars().all())
    
    @staticmethod
    async def get_mutual_contact_ids(
        db: AsyncSession,
        owner_id: uuid.UUID,
    ) -> list[uuid.UUID]:
        outgoing = aliased(Contact)
        incoming = aliased(Contact)

        reverse_contact_exists = exists(
            select(incoming.id).where(
                incoming.owner_id == outgoing.contact_user_id,
                incoming.contact_user_id == outgoing.owner_id,
            )
        )

        result = await db.execute(
            select(outgoing.contact_user_id)
            .join(
                User,
                User.id == outgoing.contact_user_id,
            )
            .where(
                outgoing.owner_id == owner_id,
                User.is_active.is_(True),
                reverse_contact_exists,
            )
        )

        return list(result.scalars().all())
    
    @staticmethod
    async def get_mutual_contact_owner_ids(
        db: AsyncSession,
        *,
        contact_user_id: uuid.UUID,
        owner_ids: list[uuid.UUID],
    ) -> set[uuid.UUID]:
        if not owner_ids:
            return set()

        outgoing = aliased(Contact)
        incoming = aliased(Contact)

        reverse_contact_exists = exists(
            select(incoming.id).where(
                incoming.owner_id == contact_user_id,
                incoming.contact_user_id == outgoing.owner_id,
            )
        )

        result = await db.execute(
            select(outgoing.owner_id)
            .join(
                User,
                User.id == outgoing.owner_id,
            )
            .where(
                outgoing.owner_id.in_(owner_ids),
                outgoing.contact_user_id == contact_user_id,
                User.is_active.is_(True),
                reverse_contact_exists,
            )
        )

        return set(result.scalars().all())
