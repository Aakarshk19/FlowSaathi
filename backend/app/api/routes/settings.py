from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import AppSettings, CurrentUser, DbSession
from app.api.routes.auth import issue_tokens
from app.api.schemas import AccessTokenResponse, PasswordChange, ProfileUpdate, UserResponse
from app.application.auth import hash_password, verify_password
from app.application.privacy import delete_user_data, export_user_data
from app.domain import NotificationPreference

router = APIRouter(prefix="/me", tags=["profile and settings"])


class NotificationPreferenceRequest(BaseModel):
    period_reminders: bool = True
    daily_check_in: bool = False
    wellness_tips: bool = False
    reminder_time: str = Field(default="09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


@router.get("", response_model=UserResponse)
async def get_profile(user: CurrentUser):
    return user


@router.patch("", response_model=UserResponse)
async def update_profile(body: ProfileUpdate, user: CurrentUser, session: DbSession):
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(user, field, value.strip() if isinstance(value, str) else value)
    await session.commit()
    return user


@router.put("/password", response_model=AccessTokenResponse)
async def change_password(
    body: PasswordChange,
    response: Response,
    user: CurrentUser,
    session: DbSession,
    settings: AppSettings,
):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is incorrect.")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # signs out every other device
    await session.commit()
    return issue_tokens(response, user, settings)


@router.get("/notification-preferences")
async def get_preferences(user: CurrentUser, session: DbSession):
    item = await session.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    if item is None:
        return NotificationPreferenceRequest().model_dump()
    return {
        "period_reminders": item.period_reminders,
        "daily_check_in": item.daily_check_in,
        "wellness_tips": item.wellness_tips,
        "reminder_time": item.reminder_time,
    }


@router.put("/notification-preferences")
async def save_preferences(
    body: NotificationPreferenceRequest, user: CurrentUser, session: DbSession
):
    item = await session.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    if item is None:
        item = NotificationPreference(user_id=user.id)
        session.add(item)
    for field, value in body.model_dump().items():
        setattr(item, field, value)
    await session.commit()
    return {"saved": True}


@router.get("/export")
async def export_data(user: CurrentUser, session: DbSession):
    return await export_user_data(session, user)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(user: CurrentUser, session: DbSession) -> Response:
    await delete_user_data(session, user.id)
    await session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie("fs_refresh", path="/api/v1/auth")
    return response
