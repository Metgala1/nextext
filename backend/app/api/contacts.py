
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.contact import (
    ContactCreate,
    ContactListItem,
    ContactResponse,
)
from app.services.contact_service import (
    CannotAddSelfError,
    ContactAlreadyExistsError,
    ContactNotFoundError,
    ContactService,
    ContactUserNotFoundError,
)

router = APIRouter(
    prefix="/contacts",
    tags=["Contacts"],
)


@router.post(
    "",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_contact(
    request: ContactCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        contact = await ContactService.add_contact(
            db,
            current_user.id,
            phone_number=request.phone_number,
        )

        await db.refresh(contact)
        await db.commit()

        return contact

    except ContactUserNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active NexText account was found for this number.",
        ) from error

    except CannotAddSelfError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    except ContactAlreadyExistsError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except Exception:
        await db.rollback()
        raise


@router.get(
    "",
    response_model=list[ContactListItem],
)
async def get_my_contacts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    contacts = await ContactService.get_contacts(
        db,
        current_user.id,
    )

    return [
        {
            "id": contact.id,
            "contact_user_id": user.id,
            "username": user.username,
            "phone_number": user.phone_number,
            "display_name": user.display_name,
            "created_at": contact.created_at,
        }
        for contact, user in contacts
    ]


@router.delete(
    "/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_contact(
    contact_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await ContactService.remove_contact(
            db,
            current_user.id,
            contact_id,
        )

        await db.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except ContactNotFoundError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        ) from error

    except Exception:
        await db.rollback()
        raise
