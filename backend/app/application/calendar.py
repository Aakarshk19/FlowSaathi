"""Month calendar assembly: logged periods, predictions, fertile window, phases and moods."""

import calendar as pycalendar
from dataclasses import dataclass
from datetime import date, timedelta

from app.application.cycles import CyclePrediction, cycle_context


@dataclass(frozen=True)
class CycleSpan:
    start: date
    end: date | None


def month_bounds(month: str) -> tuple[date, date]:
    year, mon = (int(part) for part in month.split("-"))
    first = date(year, mon, 1)
    return first, date(year, mon, pycalendar.monthrange(year, mon)[1])


def build_calendar(
    month: str,
    *,
    cycles: list[CycleSpan],
    logs: dict[date, dict],
    prediction: CyclePrediction,
    expected_cycle_length: int,
    period_length: int,
    today: date,
) -> list[dict]:
    first, last = month_bounds(month)
    starts = [c.start for c in cycles]

    logged_period: set[date] = set()
    expected_rest: set[date] = set()  # remaining days of an ongoing period that has no end date
    for cycle in cycles:
        if cycle.end:
            span_end = cycle.end
        else:
            span_end = cycle.start + timedelta(days=period_length - 1)
            ongoing_end = min(today, span_end)
            if cycle.start <= today:
                expected_rest.update(
                    cycle.start + timedelta(days=i)
                    for i in range((ongoing_end - cycle.start).days + 1, period_length)
                )
                span_end = ongoing_end
        logged_period.update(
            cycle.start + timedelta(days=i) for i in range((span_end - cycle.start).days + 1)
        )
    for day, log in logs.items():
        if log.get("flow") in ("light", "medium", "heavy"):
            logged_period.add(day)

    predicted_period: set[date] = set(expected_rest)
    for start in prediction.upcoming_periods:
        for i in range(period_length):
            day = start + timedelta(days=i)
            if day >= today:
                predicted_period.add(day)
    predicted_period -= logged_period

    days = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        info = cycle_context(day, starts, expected_cycle_length, period_length)
        log = logs.get(day, {})
        days.append(
            {
                "date": day.isoformat(),
                "is_today": day == today,
                "period": day in logged_period,
                "predicted_period": day in predicted_period,
                "fertile": bool(info and info.is_fertile),
                "ovulation": bool(info and info.is_ovulation),
                "phase": info.phase if info else None,
                "cycle_day": info.cycle_day if info else None,
                "flow": log.get("flow"),
                "mood": log.get("mood"),
                "has_log": bool(log),
            }
        )
    return days
