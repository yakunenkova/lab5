from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
import uuid

from models import User, RefreshToken
from schemas import UserCreate, UserResponse
from config import config
from common.cache.cache_service import cache_service

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Сервис аутентификации"""

    def __init__(self, db: Session):
        self.db = db

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        return pwd_context.hash(password)

    def create_access_token(self, data: Dict[str, Any]) -> tuple:
        jti = str(uuid.uuid4())
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({
            "exp": expire,
            "jti": jti,
            "type": "access"
        })
        token = jwt.encode(to_encode, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)
        return token, jti

    def create_refresh_token(self, user_id: int) -> tuple:
        jti = str(uuid.uuid4())
        expire = datetime.now(timezone.utc) + timedelta(days=config.JWT_REFRESH_TOKEN_EXPIRE_DAYS)

        payload = {
            "sub": str(user_id),
            "exp": expire,
            "jti": jti,
            "type": "refresh"
        }
        token = jwt.encode(payload, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)

        db_token = RefreshToken(
            token=token,
            user_id=user_id,
            expires_at=expire
        )
        self.db.add(db_token)
        self.db.commit()

        return token, jti

    def authenticate_user(self, username: str, password: str) -> Optional[User]:
        user = self.db.query(User).filter(
            User.username == username,
            User.is_active == True
        ).first()

        if not user:
            return None
        if not self.verify_password(password, user.hashed_password):
            return None

        return user

    def register_user(self, user_data: UserCreate) -> UserResponse:
        hashed_password = self.get_password_hash(user_data.password)

        db_user = User(
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            phone=user_data.phone
        )

        self.db.add(db_user)
        self.db.commit()
        self.db.refresh(db_user)

        return UserResponse.model_validate(db_user)

    def verify_token(self, token: str, token_type: str = "access") -> Optional[Dict]:
        try:
            payload = jwt.decode(
                token,
                config.JWT_SECRET_KEY,
                algorithms=[config.JWT_ALGORITHM]
            )
            if payload.get("type") != token_type:
                return None
            return payload
        except JWTError:
            return None

    def verify_access_token_with_redis(self, token: str) -> Optional[Dict]:
        payload = self.verify_token(token, "access")
        if not payload:
            return None

        user_id = int(payload.get("sub"))
        jti = payload.get("jti")

        if not cache_service.check_access_token_jti(user_id, jti):
            return None

        return payload

    def refresh_access_token(self, refresh_token: str) -> Optional[tuple]:
        payload = self.verify_token(refresh_token, "refresh")
        if not payload:
            return None

        user_id = int(payload.get("sub"))

        db_token = self.db.query(RefreshToken).filter(
            RefreshToken.token == refresh_token,
            RefreshToken.is_revoked == False,
            RefreshToken.expires_at > datetime.now(timezone.utc)
        ).first()

        if not db_token:
            return None

        access_payload = {"sub": str(user_id)}
        access_token, access_jti = self.create_access_token(access_payload)

        cache_service.store_access_token_jti(
            user_id,
            access_jti,
            config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )

        return access_token, refresh_token

    def logout(self, access_token: str, refresh_token: str) -> bool:
        access_payload = self.verify_token(access_token, "access")
        if access_payload:
            user_id = int(access_payload.get("sub"))
            jti = access_payload.get("jti")
            cache_service.revoke_access_token_jti(user_id, jti)

        refresh_payload = self.verify_token(refresh_token, "refresh")
        if refresh_payload:
            db_token = self.db.query(RefreshToken).filter(
                RefreshToken.token == refresh_token
            ).first()
            if db_token:
                db_token.is_revoked = True
                self.db.commit()

        return True

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()