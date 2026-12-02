from datetime import date, datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.domain.health import FLOW_LEVELS, MOODS

FlowLevel = Literal["none", "spotting", "light", "medium", "heavy"]
Mood = Literal[
    "happy", "calm", "energetic", "neutral", "tired", "anxious", "sad", "irritable", "overwhelmed"
]
assert set(FlowLevel.__args__) == set(FLOW_LEVELS) and set(Mood.__args__) == set(MOODS)


def _valid_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise ValueError("Unknown timezone, e.g. 'Asia/Kolkata'.") from exc
    return value


# ---- auth / profile ------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, value: str) -> str:
        return _valid_timezone(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    display_name: str
    timezone: str
    cycle_length_default: int
    period_length_default: int
    personalize_chat: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    cycle_length_default: int | None = Field(default=None, ge=21, le=45)
    period_length_default: int | None = Field(default=None, ge=1, le=10)
    personalize_chat: bool | None = None

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, value: str | None) -> str | None:
        return _valid_timezone(value) if value else value


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


# ---- chat ----------------------------------------------------------------------------------
class CreateConversationRequest(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=160)


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    role: str
    content: str
    sources: list | None = None
    created_at: datetime


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse]


class ChatMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be empty.")
        return value.strip()


# ---- cycles / logs / moods ------------------------------------------------------------------
class CycleCreate(BaseModel):
    start_date: date
    end_date: date | None = None


class CycleUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    clear_end_date: bool = False


class CycleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    start_date: date
    end_date: date | None
    period_length: int | None = None
    cycle_length: int | None = None  # days until the next logged period, when known


class SymptomIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    severity: int = Field(ge=1, le=5)

    @field_validator("name")
    @classmethod
    def clean(cls, value: str) -> str:
        return value.strip().lower()


class DailyLogRequest(BaseModel):
    flow: FlowLevel | None = None
    mood: Mood | None = None
    mood_intensity: int | None = Field(default=None, ge=1, le=5)
    water_ml: int | None = Field(default=None, ge=0, le=20000)
    sleep_minutes: int | None = Field(default=None, ge=0, le=1440)
    exercise_minutes: int | None = Field(default=None, ge=0, le=1440)
    note: str | None = Field(default=None, max_length=2000)
    symptoms: list[SymptomIn] | None = Field(default=None, max_length=30)


class MoodRequest(BaseModel):
    mood: Mood
    mood_intensity: int | None = Field(default=None, ge=1, le=5)
