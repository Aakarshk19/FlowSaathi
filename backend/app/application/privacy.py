import json
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import (
    Conversation,
    Cycle,
    DailyLog,
    Message,
    NotificationPreference,
    SymptomLog,
    User,
)


async def export_user_data(session: AsyncSession, user: User) -> dict:
    cycles = (await session.execute(select(Cycle).where(Cycle.user_id == user.id))).scalars().all()
    logs = (
        (await session.execute(select(DailyLog).where(DailyLog.user_id == user.id))).scalars().all()
    )
    conversations = (
        (await session.execute(select(Conversation).where(Conversation.user_id == user.id)))
        .scalars()
        .all()
    )
    symptom_rows = []
    if logs:
        symptom_rows = (
            (await session.execute(select(SymptomLog).where(SymptomLog.daily_log_id.in_([i.id for i in logs]))))
            .scalars()
            .all()
        )
    symptoms: dict = {}
    for row in symptom_rows:
        symptoms.setdefault(row.daily_log_id, []).append(row)
    message_ids = [item.id for item in conversations]
    messages = []
    if message_ids:
        messages = (
            (await session.execute(select(Message).where(Message.conversation_id.in_(message_ids))))
            .scalars()
            .all()
        )
    return json.loads(
        json.dumps(
            {
                "profile": {
                    "email": user.email,
                    "display_name": user.display_name,
                    "timezone": user.timezone,
                },
                "cycles": [
                    {
                        "start_date": str(item.start_date),
                        "end_date": str(item.end_date) if item.end_date else None,
                    }
                    for item in cycles
                ],
                "daily_logs": [
                    {
                        "date": str(item.log_date),
                        "flow": item.flow,
                        "mood": item.mood,
                        "mood_intensity": item.mood_intensity,
                        "water_ml": item.water_ml,
                        "sleep_minutes": item.sleep_minutes,
                        "exercise_minutes": item.exercise_minutes,
                        "note": item.note,
                        "symptoms": [
                            {"name": s.name, "severity": s.severity}
                            for s in symptoms.get(item.id, [])
                        ],
                    }
                    for item in logs
                ],
                "conversations": [
                    {"id": str(c.id), "title": c.title, "created_at": c.created_at.isoformat()}
                    for c in conversations
                ],
                "messages": [
                    {
                        "conversation_id": str(item.conversation_id),
                        "role": item.role,
                        "content": item.content,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in messages
                ],
            },
            default=str,
        )
    )


async def delete_user_data(session: AsyncSession, user_id: UUID) -> None:
    conversation_ids = (
        (await session.execute(select(Conversation.id).where(Conversation.user_id == user_id)))
        .scalars()
        .all()
    )
    log_ids = (
        (await session.execute(select(DailyLog.id).where(DailyLog.user_id == user_id)))
        .scalars()
        .all()
    )
    if conversation_ids:
        await session.execute(delete(Message).where(Message.conversation_id.in_(conversation_ids)))
    if log_ids:
        await session.execute(delete(SymptomLog).where(SymptomLog.daily_log_id.in_(log_ids)))
    await session.execute(
        delete(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    await session.execute(delete(Conversation).where(Conversation.user_id == user_id))
    await session.execute(delete(DailyLog).where(DailyLog.user_id == user_id))
    await session.execute(delete(Cycle).where(Cycle.user_id == user_id))
    await session.execute(delete(User).where(User.id == user_id))
