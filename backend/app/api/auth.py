
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.database import get_db
from app.dependencies.auth import get_current_session, get_current_user
from app.models.session import Session
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
)
from app.schemas.phone_verification import (
    PhoneVerificationConfirm,
    PhoneVerificationConfirmResponse,
    PhoneVerificationRequest,
    PhoneVerificationResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService
from app.services.user_service import (
    PhoneNumberAlreadyRegisteredError,
    UsernameAlreadyTakenError,
)
from app.websockets.connection_manager import manager

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/request-otp",
    response_model=PhoneVerificationResponse,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
)
async def request_otp(
    request: PhoneVerificationRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            result = await AuthService.request_otp(
                db,
                phone_number=request.phone_number,
                purpose=request.purpose,
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error


@router.post(
    "/confirm-otp",
    response_model=PhoneVerificationConfirmResponse,
)
async def confirm_otp(
    request: PhoneVerificationConfirm,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            result = await AuthService.confirm_otp(
                db,
                verification_id=request.verification_id,
                code=request.code,
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            user = await AuthService.register_user(
                db,
                verification_id=request.verification_id,
                username=request.username,
                display_name=request.display_name,
            )

        return user

    except UsernameAlreadyTakenError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is already taken.",
        ) from error

    except PhoneNumberAlreadyRegisteredError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already registered.",
        ) from error

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error


@router.post(
    "/login",
    response_model=AuthResponse,
)
async def login(
    request: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            result = await AuthService.login(
                db,
                verification_id=request.verification_id,
            )

        # Close the previous authenticated WebSocket after commit.
        await manager.close_user_connection(result["user"].id)

        # Remove the old cookie scoped to /api/v1.
        response.delete_cookie(
            key="nextext_session",
            path="/api/v1",
            httponly=True,
            secure=settings.ENVIRONMENT == "production",
            samesite="none" if settings.ENVIRONMENT == "production" else "lax",
        )

        # Set the new cookie for both REST and WebSocket requests.
        response.set_cookie(
            key="nextext_session",
            value=result["access_token"],
            httponly=True,
            secure=settings.ENVIRONMENT == "production",
            samesite="none" if settings.ENVIRONMENT == "production" else "lax",
            max_age=30 * 24 * 60 * 60,
            path="/",
        )

        return {
            "expires_at": result["expires_at"],
            "user": result["user"],
        }

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to complete login. Please verify your phone number again.",
        ) from error


@router.get(
    "/me",
    response_model=UserResponse,
)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    current_session: Session = Depends(get_current_session),
    db: AsyncSession = Depends(get_db),
):
    await SessionRepository.revoke(db, current_session)
    await db.commit()

    await manager.close_user_connection(current_session.user_id)

    # Remove the new cookie.
    response.delete_cookie(
        key="nextext_session",
        path="/",
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="none" if settings.ENVIRONMENT == "production" else "lax",
    )

    # Also remove any old cookie scoped to /api/v1.
    response.delete_cookie(
        key="nextext_session",
        path="/api/v1",
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="none" if settings.ENVIRONMENT == "production" else "lax",
    )
