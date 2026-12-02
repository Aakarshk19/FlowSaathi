from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.api.schemas import CycleRequest, DailyLogRequest
from app.application.cycles import predict_cycle
from app.domain import User
from app.infrastructure.database import get_db_session
from app.infrastructure.health import SqlAlchemyHealthRepository

router = APIRouter(tags=["cycle and journal"])


@router.post("/cycles", status_code=status.HTTP_201_CREATED)
async def add_cycle(
    body: CycleRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    cycle = await SqlAlchemyHealthRepository(session).add_cycle(
        current_user.id, body.start_date, body.end_date
    )
    await session.commit()
    return {"id": str(cycle.id), "start_date": cycle.start_date, "end_date": cycle.end_date}


@router.get("/predictions/cycle")
async def cycle_prediction(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    cycles = await SqlAlchemyHealthRepository(session).cycles(current_user.id)
    return asdict(predict_cycle([item.start_date for item in cycles]))


@router.put("/daily-logs/{log_date}")
async def save_daily_log(
    log_date: date,
    body: DailyLogRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    repository = SqlAlchemyHealthRepository(session)
    fields = body.model_dump(exclude={"symptoms"})
    log = await repository.save_daily_log(current_user.id, log_date, fields)
    await repository.replace_symptoms(log, body.symptoms)
    await session.commit()
    return {"id": str(log.id), "date": log.log_date, "saved": True}


@router.get("/calendar")
async def calendar(
    month: str,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    start = date.fromisoformat(f"{month}-01")
    next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    repository = SqlAlchemyHealthRepository(session)
    cycles = await repository.cycles(current_user.id)
    prediction = predict_cycle([item.start_date for item in cycles])
    period_days = [
        item.start_date.isoformat() for item in cycles if start <= item.start_date < next_month
    ]
    predicted_days = []
    if prediction.next_period and start <= prediction.next_period < next_month:
        predicted_days = [
            (prediction.next_period + timedelta(days=offset)).isoformat() for offset in range(5)
        ]
    return {
        "month": month,
        "period_starts": period_days,
        "predicted_period_days": predicted_days,
        "ovulation": prediction.ovulation_date,
    }


@router.get("/insights/dashboard")
async def dashboard(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    cycles = await SqlAlchemyHealthRepository(session).cycles(current_user.id)
    prediction = predict_cycle([item.start_date for item in cycles])
    return {
        "prediction": asdict(prediction),
        "recorded_cycles": len(cycles),
        "message": "Insights become more personal as you log cycles, moods, and symptoms.",
    }
