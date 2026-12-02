from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth import InvalidCredentialsError, decode_token
from app.application.ratelimit import limiter
from app.config import Settings, get_settings
from app.domain import User
from app.infrastructure.database import get_db_session
from app.infrastructure.users import SqlAlchemyUserRepository

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: DbSession,
    settings: AppSettings,
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        user_id, version = decode_token(credentials.credentials, settings)
    except InvalidCredentialsError as exc:
        raise unauthorized from exc
    user = await SqlAlchemyUserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active or user.token_version != version:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def today_for(user: User) -> date:
    """'Today' in the user's own timezone (a UTC server must not roll the date over early)."""
    return datetime.now(ZoneInfo(user.timezone)).date()


def rate_limit(name: str, limit: int, window_seconds: float):
    """Dependency factory: per-client-IP throttle. Disabled in the test environment."""

    async def dependency(request: Request, settings: AppSettings) -> None:
        if settings.environment == "test":
            return
        client = request.client.host if request.client else "unknown"
        if not limiter.allow(f"{name}:{client}", limit, window_seconds):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
            )

    return Depends(dependency)
