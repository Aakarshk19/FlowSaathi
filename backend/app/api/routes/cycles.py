from dataclasses import asdict
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, status

from app.api.dependencies import CurrentUser, DbSession, today_for
from app.api.schemas import CycleCreate, CycleUpdate
from app.application.cycles import cycle_context
from app.application.tracking import is_ongoing, load_state, serialize_cycles
from app.infrastructure.health import SqlAlchemyHealthRepository

router = APIRouter(tags=["cycles"])


def _validate_dates(start, end, today) -> None:
    if start > today:
        raise HTTPException(422, "A period can't start in the future. Use today's date or earlier.")
    if end is not None:
        if end < start:
            raise HTTPException(422, "The end date can't be before the start date.")
        if end > today:
            raise HTTPException(422, "The end date can't be in the future.")
        if (end - start).days > 14:
            raise HTTPException(
                422, "That period is longer than 15 days. Please check the dates."
            )


@router.get("/cycles")
async def list_cycles(user: CurrentUser, session: DbSession):
    return serialize_cycles(await SqlAlchemyHealthRepository(session).cycles(user.id))


@router.post("/cycles", status_code=status.HTTP_201_CREATED)
async def add_cycle(body: CycleCreate, user: CurrentUser, session: DbSession):
    repo = SqlAlchemyHealthRepository(session)
    _validate_dates(body.start_date, body.end_date, today_for(user))
    if await repo.cycle_by_start(user.id, body.start_date):
        raise HTTPException(409, "You already logged a period starting on that date.")
    cycle = await repo.add_cycle(user.id, body.start_date, body.end_date)
    await session.commit()
    return {"id": str(cycle.id), "start_date": cycle.start_date, "end_date": cycle.end_date}


@router.patch("/cycles/{cycle_id}")
async def update_cycle(cycle_id: UUID, body: CycleUpdate, user: CurrentUser, session: DbSession):
    repo = SqlAlchemyHealthRepository(session)
    cycle = await repo.get_cycle(user.id, cycle_id)
    if cycle is None:
        raise HTTPException(404, "Cycle not found.")
    start = body.start_date or cycle.start_date
    end = None if body.clear_end_date else (body.end_date or cycle.end_date)
    _validate_dates(start, end, today_for(user))
    if start != cycle.start_date and await repo.cycle_by_start(user.id, start):
        raise HTTPException(409, "You already logged a period starting on that date.")
    cycle.start_date, cycle.end_date = start, end
    await session.commit()
    return {"id": str(cycle.id), "start_date": cycle.start_date, "end_date": cycle.end_date}


@router.delete("/cycles/{cycle_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cycle(cycle_id: UUID, user: CurrentUser, session: DbSession) -> Response:
    repo = SqlAlchemyHealthRepository(session)
    cycle = await repo.get_cycle(user.id, cycle_id)
    if cycle is None:
        raise HTTPException(404, "Cycle not found.")
    await repo.delete_cycle(cycle)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/predictions/cycle")
async def cycle_prediction(user: CurrentUser, session: DbSession):
    today = today_for(user)
    state = await load_state(SqlAlchemyHealthRepository(session), user, today)
    return asdict(state.prediction)


@router.get("/insights/dashboard")
async def dashboard(user: CurrentUser, session: DbSession):
    today = today_for(user)
    repo = SqlAlchemyHealthRepository(session)
    state = await load_state(repo, user, today)
    prediction = state.prediction
    info = cycle_context(today, state.starts, state.expected_cycle_length, state.period_length)
    latest = max(state.cycles, key=lambda c: c.start_date) if state.cycles else None
    recent = await repo.logs_between(user.id, today - timedelta(days=13), today)
    today_log = next((log for log in recent if log.log_date == today), None)
    return {
        "today": today,
        "display_name": user.display_name,
        "cycle_day": info.cycle_day if info else None,
        "phase": info.phase if info else None,
        "is_fertile_estimate": bool(info and info.is_fertile),
        "prediction": asdict(prediction),
        "days_until_next_period": (prediction.next_period - today).days
        if prediction.next_period
        else None,
        "recorded_cycles": len(state.cycles),
        "latest_cycle": {
            "id": str(latest.id),
            "start_date": latest.start_date,
            "end_date": latest.end_date,
            "ongoing": is_ongoing(latest, today),
        }
        if latest
        else None,
        "today_log": {
            "mood": today_log.mood,
            "mood_intensity": today_log.mood_intensity,
            "flow": today_log.flow,
        }
        if today_log
        else None,
        "recent_moods": [
            {"date": log.log_date, "mood": log.mood} for log in recent if log.mood
        ],
    }
