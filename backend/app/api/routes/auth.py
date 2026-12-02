from fastapi import APIRouter, Cookie, HTTPException, Response, status

from app.api.dependencies import AppSettings, CurrentUser, DbSession, rate_limit
from app.api.schemas import AccessTokenResponse, LoginRequest, RegisterRequest, UserResponse
from app.application.auth import (
    REFRESH,
    InvalidCredentialsError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import Settings
from app.domain import User
from app.infrastructure.users import SqlAlchemyUserRepository

router = APIRouter(prefix="/auth", tags=["authentication"])
REFRESH_COOKIE = "fs_refresh"


def set_refresh_cookie(response: Response, user: User, settings: Settings) -> None:
    """The long-lived refresh token lives in an httpOnly cookie, out of reach of page scripts."""
    response.set_cookie(
        REFRESH_COOKIE,
        create_refresh_token(user.id, settings, user.token_version),
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/api/v1/auth",
    )


def issue_tokens(response: Response, user: User, settings: Settings) -> AccessTokenResponse:
    set_refresh_cookie(response, user, settings)
    return AccessTokenResponse(
        access_token=create_access_token(user.id, settings, user.token_version)
    )


@router.post(
    "/register",
    response_model=AccessTokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[rate_limit("register", 10, 3600)],
)
async def register(
    body: RegisterRequest, response: Response, session: DbSession, settings: AppSettings
) -> AccessTokenResponse:
    repository = SqlAlchemyUserRepository(session)
    if await repository.get_by_email(str(body.email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="An account already exists for this email."
        )
    user = User(
        email=str(body.email).lower(),
        password_hash=hash_password(body.password),
        display_name=body.display_name.strip(),
        timezone=body.timezone,
    )
    await repository.add(user)
    await session.commit()
    return issue_tokens(response, user, settings)


@router.post(
    "/login", response_model=AccessTokenResponse, dependencies=[rate_limit("login", 10, 300)]
)
async def login(
    body: LoginRequest, response: Response, session: DbSession, settings: AppSettings
) -> AccessTokenResponse:
    user = await SqlAlchemyUserRepository(session).get_by_email(str(body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )
    return issue_tokens(response, user, settings)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    response: Response,
    session: DbSession,
    settings: AppSettings,
    fs_refresh: str | None = Cookie(default=None),
) -> AccessTokenResponse:
    invalid = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in again.")
    if not fs_refresh:
        raise invalid
    try:
        user_id, version = decode_token(fs_refresh, settings, REFRESH)
    except InvalidCredentialsError as exc:
        raise invalid from exc
    user = await SqlAlchemyUserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active or user.token_version != version:
        raise invalid
    return issue_tokens(response, user, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
async def me(current_user: CurrentUser) -> User:
    return current_user
