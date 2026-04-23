from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from database import get_db
from schemas import (
    UserCreate, UserResponse, LoginRequest,
    TokenResponse, RefreshTokenRequest
)
from auth.auth_service import AuthService
from common.cache.cache_service import cache_service
from dependencies import get_current_user
from models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
        user_data: UserCreate,
        db: Session = Depends(get_db)
):
    auth_service = AuthService(db)

    existing_user = db.query(User).filter(User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )

    return auth_service.register_user(user_data)


@router.post("/login", response_model=TokenResponse)
async def login(
        login_data: LoginRequest,
        db: Session = Depends(get_db)
):
    auth_service = AuthService(db)

    user = auth_service.authenticate_user(login_data.username, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_payload = {"sub": str(user.id)}
    access_token, access_jti = auth_service.create_access_token(access_payload)
    refresh_token, _ = auth_service.create_refresh_token(user.id)

    await cache_service.store_access_token_jti(
        user.id,
        access_jti,
        15 * 60
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
        refresh_data: RefreshTokenRequest,
        db: Session = Depends(get_db)
):
    auth_service = AuthService(db)

    result = auth_service.refresh_access_token(refresh_data.refresh_token)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

    access_token, refresh_token = result

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
        refresh_token: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
        credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())  # ← HTTPBearer должен быть импортирован
):
    auth_service = AuthService(db)
    auth_service.logout(credentials.credentials, refresh_token)

    await cache_service.invalidate_user_profile(current_user.id)