from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from passlib.context import CryptContext

from app.config import Settings

password_context = CryptContext(schemes=["argon2"], deprecated="auto")

ACCESS = "access"
REFRESH = "refresh"


class InvalidCredentialsError(Exception):
    pass


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def _create_token(
    user_id: UUID, token_type: str, version: int, lifetime: timedelta, settings: Settings
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "ver": version,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: UUID, settings: Settings, version: int = 0) -> str:
    return _create_token(
        user_id, ACCESS, version, timedelta(minutes=settings.access_token_expire_minutes), settings
    )


def create_refresh_token(user_id: UUID, settings: Settings, version: int = 0) -> str:
    return _create_token(
        user_id, REFRESH, version, timedelta(days=settings.refresh_token_expire_days), settings
    )


def decode_token(token: str, settings: Settings, expected_type: str = ACCESS) -> tuple[str, int]:
    """Returns (user_id, token_version) or raises InvalidCredentialsError."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise InvalidCredentialsError from exc
    if payload.get("type") != expected_type or not payload.get("sub"):
        raise InvalidCredentialsError
    return str(payload["sub"]), int(payload.get("ver", 0))


def decode_access_token(token: str, settings: Settings) -> str:
    return decode_token(token, settings, ACCESS)[0]
