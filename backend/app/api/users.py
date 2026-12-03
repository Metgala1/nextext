
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate
from app.services.user_service import (
    UsernameAlreadyTakenError,
    UserService,
)

router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.patch("/me", response_model=UserResponse)
async def update_my_profile(
    request: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        update_data = request.model_dump(exclude_unset=True)
        updated_user = await UserService.update_user(
            db,
            current_user.id,
            **update_data,
         )
                
        await db.refresh(updated_user)
        await db.commit()

        return updated_user

    except UsernameAlreadyTakenError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already taken.",
        ) from error

    except Exception:
        await db.rollback()
        raise
