import re
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.dependencies import CurrentUser, DbSession, today_for
from app.api.schemas import DailyLogRequest, MoodRequest
from app.application.calendar import build_calendar, month_bounds
from app.application.moods import mood_insights
from app.application.tracking import load_state, serialize_log
from app.infrastructure.health import SqlAlchemyHealthRepository

router = APIRouter(tags=["journal, moods and calendar"])
MAX_RANGE_DAYS = 400


def _check_range(start: date, end: date) -> None:
    if end < start or (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, f"Choose a date range of at most {MAX_RANGE_DAYS} days.")


def _check_not_future(day: date, user) -> None:
    if day > today_for(user) + timedelta(days=1):
        raise HTTPException(422, "You can't log a day in the future.")


# ---- daily logs -----------------------------------------------------------------------------
@router.get("/daily-logs")
async def list_logs(start: date, end: date, user: CurrentUser, session: DbSession):
    _check_range(start, end)
    repo = SqlAlchemyHealthRepository(session)
    logs = await repo.logs_between(user.id, start, end)
    symptoms = await repo.symptoms_for([log.id for log in logs])
    return [serialize_log(log, symptoms.get(log.id, [])) for log in logs]


@router.get("/daily-logs/{log_date}")
async def get_log(log_date: date, user: CurrentUser, session: DbSession):
    repo = SqlAlchemyHealthRepository(session)
    log = await repo.daily_log(user.id, log_date)
    if log is None:
        return {"date": log_date, "empty": True, "symptoms": []}
    symptoms = (await repo.symptoms_for([log.id])).get(log.id, [])
    return serialize_log(log, symptoms)


@router.put("/daily-logs/{log_date}")
async def save_daily_log(log_date: date, body: DailyLogRequest, user: CurrentUser, session: DbSession):
    _check_not_future(log_date, user)
    repo = SqlAlchemyHealthRepository(session)
    fields = body.model_dump(exclude_unset=True, exclude={"symptoms"})
    log = await repo.save_daily_log(user.id, log_date, fields)
    if body.symptoms is not None:
        unique = {s.name: s.severity for s in body.symptoms}  # one row per symptom name
        await repo.replace_symptoms(log, list(unique.items()))
    await session.commit()
    symptoms = (await repo.symptoms_for([log.id])).get(log.id, [])
    return serialize_log(log, symptoms)


@router.delete("/daily-logs/{log_date}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_daily_log(log_date: date, user: CurrentUser, session: DbSession) -> Response:
    repo = SqlAlchemyHealthRepository(session)
    log = await repo.daily_log(user.id, log_date)
    if log is not None:
        await repo.delete_log(log)
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- moods ----------------------------------------------------------------------------------
@router.get("/moods/insights")
async def moods_insights(user: CurrentUser, session: DbSession, days: Annotated[int, Query(ge=7, le=365)] = 90):
    today = today_for(user)
    repo = SqlAlchemyHealthRepository(session)
    state = await load_state(repo, user, today)
    logs = await repo.logs_between(user.id, today - timedelta(days=days), today)
    entries = [(log.log_date, log.mood, log.mood_intensity) for log in logs if log.mood]
    result = mood_insights(entries, state.starts, state.expected_cycle_length, state.period_length)
    result["days"] = days
    return result


@router.get("/moods")
async def list_moods(start: date, end: date, user: CurrentUser, session: DbSession):
    _check_range(start, end)
    logs = await SqlAlchemyHealthRepository(session).logs_between(user.id, start, end)
    return [
        {"date": log.log_date, "mood": log.mood, "mood_intensity": log.mood_intensity}
        for log in logs
        if log.mood
    ]


@router.put("/moods/{log_date}")
async def save_mood(log_date: date, body: MoodRequest, user: CurrentUser, session: DbSession):
    _check_not_future(log_date, user)
    repo = SqlAlchemyHealthRepository(session)
    await repo.save_daily_log(
        user.id, log_date, {"mood": body.mood, "mood_intensity": body.mood_intensity}
    )
    await session.commit()
    return {"date": log_date, "mood": body.mood, "mood_intensity": body.mood_intensity}


@router.delete("/moods/{log_date}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_mood(log_date: date, user: CurrentUser, session: DbSession) -> Response:
    repo = SqlAlchemyHealthRepository(session)
    if await repo.daily_log(user.id, log_date):
        await repo.save_daily_log(user.id, log_date, {"mood": None, "mood_intensity": None})
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- calendar -------------------------------------------------------------------------------
@router.get("/calendar")
async def calendar_month(
    user: CurrentUser,
    session: DbSession,
    month: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
):
    if not re.match(r"^(19|20)\d\d-", month):
        raise HTTPException(422, "Unsupported month.")
    today = today_for(user)
    repo = SqlAlchemyHealthRepository(session)
    state = await load_state(repo, user, today)
    first, last = month_bounds(month)
    logs = await repo.logs_between(user.id, first, last)
    days = build_calendar(
        month,
        cycles=state.spans,
        logs={log.log_date: {"flow": log.flow, "mood": log.mood} for log in logs},
        prediction=state.prediction,
        expected_cycle_length=state.expected_cycle_length,
        period_length=state.period_length,
        today=today,
    )
    p = state.prediction
    return {
        "month": month,
        "today": today,
        "days": days,
        "summary": {
            "next_period": p.next_period,
            "ovulation_date": p.ovulation_date,
            "fertile_window_start": p.fertile_window_start,
            "fertile_window_end": p.fertile_window_end,
            "confidence": p.confidence,
        },
    }
