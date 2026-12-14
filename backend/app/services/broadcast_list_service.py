import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.broadcast_list import BroadcastList
from app.models.user import User
from app.repositories.broadcast_list_repository import (
    BroadcastListRepository,
)
from app.repositories.broadcast_recipient_repository import (
    BroadcastRecipientRepository,
)
from app.repositories.contact_repository import ContactRepository


class BroadcastListNotFoundError(Exception):
    pass


class InvalidBroadcastListNameError(Exception):
    pass


class BroadcastListService:
    @staticmethod
    def _clean_name(name: str) -> str:
        cleaned = name.strip()

        if not cleaned:
            raise InvalidBroadcastListNameError(
                "Broadcast list name cannot be empty."
            )

        if len(cleaned) > 100:
            raise InvalidBroadcastListNameError(
                "Broadcast list name is too long."
            )

        return cleaned

    @staticmethod
    async def _get_owned_list(
        db: AsyncSession,
        *,
        broadcast_list_id: uuid.UUID,
        owner: User,
    ) -> BroadcastList:
        broadcast_list = await BroadcastListRepository.get_owned(
            db,
            broadcast_list_id=broadcast_list_id,
            owner_id=owner.id,
        )

        # A missing list and someone else's list look identical.
        if broadcast_list is None:
            raise BroadcastListNotFoundError(
                "Broadcast list not found."
            )

        return broadcast_list

    @staticmethod
    async def _add_recipients(
        db: AsyncSession,
        *,
        broadcast_list: BroadcastList,
        owner: User,
        recipient_ids: list[uuid.UUID],
    ) -> dict:
        # 1. Remove duplicates but keep the original order.
        unique_ids = list(dict.fromkeys(recipient_ids))

        # 2. Only the owner's active contacts may be recipients.
        contact_rows = await ContactRepository.get_by_owner(
            db,
            owner.id,
        )

        contact_user_ids = {user.id for _, user in contact_rows}

        valid_ids = []
        skipped_ids = []

        for user_id in unique_ids:
            if user_id != owner.id and user_id in contact_user_ids:
                valid_ids.append(user_id)
            else:
                skipped_ids.append(user_id)

        # 3. Add them. The database reports who was really new.
        added_ids = await BroadcastRecipientRepository.add_many(
            db,
            broadcast_list_id=broadcast_list.id,
            recipient_ids=valid_ids,
        )

        # 4. Anyone already on the list counts as skipped too.
        added_set = set(added_ids)
        skipped_ids.extend(
            user_id for user_id in valid_ids if user_id not in added_set
        )

        return {
            "added_user_ids": added_ids,
            "skipped_user_ids": skipped_ids,
        }

    @staticmethod
    async def create_list(
        db: AsyncSession,
        *,
        owner: User,
        name: str,
        recipient_ids: list[uuid.UUID],
    ) -> dict:
        cleaned_name = BroadcastListService._clean_name(name)

        broadcast_list = await BroadcastListRepository.create(
            db,
            owner_id=owner.id,
            name=cleaned_name,
        )

        result = await BroadcastListService._add_recipients(
            db,
            broadcast_list=broadcast_list,
            owner=owner,
            recipient_ids=recipient_ids,
        )

        return {"broadcast_list": broadcast_list, **result}

    @staticmethod
    async def list_lists(
        db: AsyncSession,
        *,
        owner: User,
    ) -> list[BroadcastList]:
        return await BroadcastListRepository.list_owned(
            db,
            owner_id=owner.id,
        )

    @staticmethod
    async def get_list(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
    ) -> dict:
        broadcast_list = await BroadcastListService._get_owned_list(
            db,
            broadcast_list_id=broadcast_list_id,
            owner=owner,
        )

        recipient_ids = (
            await BroadcastRecipientRepository.get_recipient_ids(
                db,
                broadcast_list_id=broadcast_list.id,
            )
        )

        return {
            "broadcast_list": broadcast_list,
            "recipient_ids": recipient_ids,
        }

    @staticmethod
    async def rename_list(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
        name: str,
    ) -> BroadcastList:
        cleaned_name = BroadcastListService._clean_name(name)

        broadcast_list = await BroadcastListService._get_owned_list(
            db,
            broadcast_list_id=broadcast_list_id,
            owner=owner,
        )

        return await BroadcastListRepository.rename(
            db,
            broadcast_list,
            name=cleaned_name,
        )

    @staticmethod
    async def add_recipients(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
        recipient_ids: list[uuid.UUID],
    ) -> dict:
        broadcast_list = await BroadcastListService._get_owned_list(
            db,
            broadcast_list_id=broadcast_list_id,
            owner=owner,
        )

        return await BroadcastListService._add_recipients(
            db,
            broadcast_list=broadcast_list,
            owner=owner,
            recipient_ids=recipient_ids,
        )

    @staticmethod
    async def remove_recipients(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
        recipient_ids: list[uuid.UUID],
    ) -> dict:
        broadcast_list = await BroadcastListService._get_owned_list(
            db,
            broadcast_list_id=broadcast_list_id,
            owner=owner,
        )

        removed_ids = await BroadcastRecipientRepository.remove_many(
            db,
            broadcast_list_id=broadcast_list.id,
            recipient_ids=list(dict.fromkeys(recipient_ids)),
        )

        return {"removed_user_ids": removed_ids}

    @staticmethod
    async def delete_list(
        db: AsyncSession,
        *,
        owner: User,
        broadcast_list_id: uuid.UUID,
    ) -> None:
        broadcast_list = await BroadcastListService._get_owned_list(
            db,
            broadcast_list_id=broadcast_list_id,
            owner=owner,
        )

        await BroadcastListRepository.delete(db, broadcast_list)