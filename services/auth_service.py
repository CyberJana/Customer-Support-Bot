"""
services/auth_service.py — Authentication and user management.
"""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import User
from schemas.user import UserCreate, UserOut, Token
from utils.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from utils.logger import get_logger

logger = get_logger(__name__)


class AuthService:

    @staticmethod
    async def register(db: AsyncSession, user_in: UserCreate) -> UserOut:
        """Create a new user account. Raises ValueError on duplicates."""
        # Check for existing username / email
        result = await db.execute(
            select(User).where(
                (User.username == user_in.username) | (User.email == user_in.email)
            )
        )
        if result.scalar_one_or_none():
            raise ValueError("Username or email already registered.")

        user = User(
            username=user_in.username,
            email=user_in.email,
            full_name=user_in.full_name,
            hashed_password=hash_password(user_in.password),
            role="user",
            is_active=True,
        )
        db.add(user)
        await db.flush()
        logger.info(f"New user registered: {user.username}")
        return UserOut.model_validate(user)

    @staticmethod
    async def login(db: AsyncSession, username: str, password: str) -> Token:
        """Authenticate and return a JWT token. Raises ValueError on failure."""
        result = await db.execute(select(User).where(User.username == username))
        user: Optional[User] = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            raise ValueError("Invalid username or password.")
        if not user.is_active:
            raise ValueError("Account is disabled.")

        # Update last_login
        await db.execute(
            update(User).where(User.id == user.id).values(last_login=datetime.utcnow())
        )

        expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        token = create_access_token(
            data={"sub": user.id, "username": user.username, "role": user.role},
            expires_delta=expires,
        )
        logger.info(f"User '{user.username}' logged in.")
        return Token(
            access_token=token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserOut.model_validate(user),
        )

    @staticmethod
    async def get_current_user(db: AsyncSession, token: str) -> Optional[UserOut]:
        """Decode a JWT and return the corresponding user, or None."""
        payload = decode_access_token(token)
        if not payload:
            return None
        user_id = payload.get("sub")
        if not user_id:
            return None
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            return None
        return UserOut.model_validate(user)

    @staticmethod
    async def list_users(db: AsyncSession) -> list:
        """Return all users (admin only)."""
        result = await db.execute(select(User).order_by(User.created_at.desc()))
        return [UserOut.model_validate(u) for u in result.scalars().all()]
