import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contact import Contact
from app.repositories.contact_repository import ContactRepository
from app.repositories.user_repository import UserRepository


class ContactNotFoundError(Exception):
    pass


class ContactUserNotFoundError(Exception):
    pass


class ContactAlreadyExistsError(Exception):
    pass


class CannotAddSelfError(Exception):
    pass


class ContactService:

    @staticmethod
    async def add_contact(
        db: AsyncSession,
        owner_id: uuid.UUID,
        *,
        phone_number: str,
    ) -> Contact:
        contact_user = await UserRepository.get_by_phone_number(
            db,
            phone_number,
        )

        if contact_user is None or not contact_user.is_active:
            raise ContactUserNotFoundError("User not found.")

        if contact_user.id == owner_id:
            raise CannotAddSelfError(
                "You cannot add yourself as a contact."
            )

        existing_contact = (
            await ContactRepository.get_by_owner_and_contact_user(
                db,
                owner_id,
                contact_user.id,
            )
        )

        if existing_contact is not None:
            raise ContactAlreadyExistsError(
                "This contact has already been added."
            )

        try:
            async with db.begin_nested():
                contact = await ContactRepository.create(
                    db,
                    owner_id=owner_id,
                    contact_user_id=contact_user.id,
                )

            return contact

        except IntegrityError as error:
            constraint_name = getattr(
                getattr(error.orig, "diag", None),
                "constraint_name",
                None,
            )

            if constraint_name == "uq_contacts_owner_contact":
                raise ContactAlreadyExistsError(
                    "This contact has already been added."
                ) from error

            if constraint_name == "check_contacts_not_self":
                raise CannotAddSelfError(
                    "You cannot add yourself as a contact."
                ) from error

            raise

    @staticmethod
    async def get_contacts(
        db: AsyncSession,
        owner_id: uuid.UUID,
    ):
        return await ContactRepository.get_by_owner(
            db,
            owner_id,
        )

    @staticmethod
    async def remove_contact(
        db: AsyncSession,
        owner_id: uuid.UUID,
        contact_id: uuid.UUID,
    ) -> None:
        contact = await ContactRepository.get_by_id_for_owner(
            db,
            contact_id,
            owner_id,
        )

        if contact is None:
            raise ContactNotFoundError("Contact not found.")

        await ContactRepository.delete(db, contact)