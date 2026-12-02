from datetime import date
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.health import Cycle, DailyLog, SymptomLog


class SqlAlchemyHealthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- cycles -------------------------------------------------------------------------
    async def cycles(self, user_id: UUID) -> list[Cycle]:
        result = await self.session.execute(
            select(Cycle).where(Cycle.user_id == user_id).order_by(Cycle.start_date)
        )
        return list(result.scalars())

    async def get_cycle(self, user_id: UUID, cycle_id: UUID) -> Cycle | None:
        result = await self.session.execute(
            select(Cycle).where(Cycle.id == cycle_id, Cycle.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def cycle_by_start(self, user_id: UUID, start: date) -> Cycle | None:
        result = await self.session.execute(
            select(Cycle).where(Cycle.user_id == user_id, Cycle.start_date == start)
        )
        return result.scalar_one_or_none()

    async def add_cycle(self, user_id: UUID, start_date: date, end_date: date | None) -> Cycle:
        cycle = Cycle(user_id=user_id, start_date=start_date, end_date=end_date)
        self.session.add(cycle)
        await self.session.flush()
        return cycle

    async def delete_cycle(self, cycle: Cycle) -> None:
        await self.session.delete(cycle)

    # ---- daily logs ---------------------------------------------------------------------
    async def daily_log(self, user_id: UUID, log_date: date) -> DailyLog | None:
        result = await self.session.execute(
            select(DailyLog).where(DailyLog.user_id == user_id, DailyLog.log_date == log_date)
        )
        return result.scalar_one_or_none()

    async def logs_between(self, user_id: UUID, start: date, end: date) -> list[DailyLog]:
        result = await self.session.execute(
            select(DailyLog)
            .where(DailyLog.user_id == user_id, DailyLog.log_date >= start, DailyLog.log_date <= end)
            .order_by(DailyLog.log_date)
        )
        return list(result.scalars())

    async def symptoms_for(self, log_ids: list[UUID]) -> dict[UUID, list[SymptomLog]]:
        grouped: dict[UUID, list[SymptomLog]] = {}
        if not log_ids:
            return grouped
        result = await self.session.execute(
            select(SymptomLog).where(SymptomLog.daily_log_id.in_(log_ids)).order_by(SymptomLog.name)
        )
        for item in result.scalars():
            grouped.setdefault(item.daily_log_id, []).append(item)
        return grouped

    async def save_daily_log(self, user_id: UUID, log_date: date, values: dict) -> DailyLog:
        log = await self.daily_log(user_id, log_date)
        if log is None:
            log = DailyLog(user_id=user_id, log_date=log_date)
            self.session.add(log)
        for field, value in values.items():
            setattr(log, field, value)
        await self.session.flush()
        return log

    async def replace_symptoms(self, log: DailyLog, symptoms: list[tuple[str, int]]) -> None:
        await self.session.execute(delete(SymptomLog).where(SymptomLog.daily_log_id == log.id))
        self.session.add_all(
            [SymptomLog(daily_log_id=log.id, name=name, severity=sev) for name, sev in symptoms]
        )
        await self.session.flush()

    async def delete_log(self, log: DailyLog) -> None:
        await self.session.execute(delete(SymptomLog).where(SymptomLog.daily_log_id == log.id))
        await self.session.delete(log)
