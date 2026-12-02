import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.crypto import EncryptedText
from app.infrastructure.database import Base

FLOW_LEVELS = ("none", "spotting", "light", "medium", "heavy")
MOODS = (
    "happy",
    "calm",
    "energetic",
    "neutral",
    "tired",
    "anxious",
    "sad",
    "irritable",
    "overwhelmed",
)


def utc_now() -> datetime:
    return datetime.now(UTC)


class Cycle(Base):
    """One menstrual cycle, identified by the first day of bleeding (and optionally the last)."""

    __tablename__ = "cycles"
    __table_args__ = (
        UniqueConstraint("user_id", "start_date", name="uq_cycles_user_start"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_cycles_end_after_start"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class DailyLog(Base):
    """One journal entry per user per day: flow, mood, lifestyle numbers and a private note."""

    __tablename__ = "daily_logs"
    __table_args__ = (UniqueConstraint("user_id", "log_date", name="uq_daily_logs_user_date"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    flow: Mapped[str | None] = mapped_column(String(16), nullable=True)
    mood: Mapped[str | None] = mapped_column(String(32), nullable=True)
    mood_intensity: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    water_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sleep_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exercise_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class SymptomLog(Base):
    __tablename__ = "symptom_logs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    daily_log_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("daily_logs.id"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
