import secrets
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Cookie, HTTPException
from fastapi.responses import RedirectResponse

from app.api.routes.auth import set_refresh_cookie
from app.application.auth import hash_password
from app.config import get_settings
from app.domain import User
from app.infrastructure.database import SessionLocal
from app.infrastructure.users import SqlAlchemyUserRepository

router = APIRouter(prefix="/auth/google", tags=["authentication"])
settings = get_settings()


@router.get("/start")
async def start_google_auth() -> RedirectResponse:
    if not all(
        [settings.google_client_id, settings.google_client_secret, settings.google_redirect_uri]
    ):
        raise HTTPException(status_code=503, detail="Google sign-in is not configured.")
    state = secrets.token_urlsafe(32)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "select_account",
    }
    response = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}")
    response.set_cookie(
        "oauth_state",
        state,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        max_age=600,
    )
    return response


@router.get("/callback")
async def google_callback(
    code: str, state: str, oauth_state: str | None = Cookie(default=None)
) -> RedirectResponse:
    if not oauth_state or not secrets.compare_digest(state, oauth_state):
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")
    async with httpx.AsyncClient(timeout=10) as client:
        token = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        token.raise_for_status()
        profile = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {token.json()['access_token']}"},
        )
        profile.raise_for_status()
    data = profile.json()
    if not data.get("email_verified"):
        raise HTTPException(status_code=400, detail="Google email must be verified.")
    async with SessionLocal() as session:
        repository = SqlAlchemyUserRepository(session)
        user = await repository.get_by_email(data["email"])
        if user is None:
            user = User(
                email=data["email"].lower(),
                display_name=data.get("name", "FlowSaathi member")[:100],
                password_hash=hash_password(secrets.token_urlsafe(32)),
            )
            await repository.add(user)
            await session.commit()
    # Tokens never travel in the URL: the refresh cookie is set and the SPA exchanges it for an
    # access token on load.
    response = RedirectResponse(f"{settings.frontend_url}/")
    set_refresh_cookie(response, user, settings)
    response.delete_cookie("oauth_state")
    return response
