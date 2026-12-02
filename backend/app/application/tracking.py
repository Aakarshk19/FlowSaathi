"""Loads a user's tracking history and derives predictions from it (shared by several routes)."""

from dataclasses import dataclass
from datetime import date, timedelta

from app.application.calendar import CycleSpan
from app.application.cycles import CyclePrediction, average_period_length, predict_cycle
from app.domain import Cycle, User
from app.infrastructure.health import SqlAlchemyHealthRepository


@dataclass
class TrackingState:
    cycles: list[Cycle]
    starts: list[date]
    period_length: int
    expected_cycle_length: int
    prediction: CyclePrediction

    @property
    def spans(self) -> list[CycleSpan]:
        return [CycleSpan(c.start_date, c.end_date) for c in self.cycles]


async def load_state(repo: SqlAlchemyHealthRepository, user: User, today: date) -> TrackingState:
    cycles = await repo.cycles(user.id)
    starts = [c.start_date for c in cycles]
    avg_period = average_period_length(
        [(c.start_date, c.end_date) for c in cycles], user.period_length_default
    )
    prediction = predict_cycle(
        starts,
        default_cycle_length=user.cycle_length_default,
        default_period_length=user.period_length_default,
        period_length=avg_period,
        today=today,
    )
    expected = (
        (prediction.next_period - max(starts)).days
        if prediction.next_period and starts
        else user.cycle_length_default
    )
    return TrackingState(cycles, starts, max(1, round(avg_period)), expected, prediction)


def serialize_cycles(cycles: list[Cycle]) -> list[dict]:
    ordered = sorted(cycles, key=lambda c: c.start_date)
    result = []
    for index, cycle in enumerate(ordered):
        following = ordered[index + 1].start_date if index + 1 < len(ordered) else None
        result.append(
            {
                "id": str(cycle.id),
                "start_date": cycle.start_date,
                "end_date": cycle.end_date,
                "period_length": (cycle.end_date - cycle.start_date).days + 1
                if cycle.end_date
                else None,
                "cycle_length": (following - cycle.start_date).days if following else None,
            }
        )
    return list(reversed(result))  # newest first


def serialize_log(log, symptoms) -> dict:
    return {
        "date": log.log_date,
        "flow": log.flow,
        "mood": log.mood,
        "mood_intensity": log.mood_intensity,
        "water_ml": log.water_ml,
        "sleep_minutes": log.sleep_minutes,
        "exercise_minutes": log.exercise_minutes,
        "note": log.note,
        "symptoms": [{"name": s.name, "severity": s.severity} for s in symptoms],
    }


def is_ongoing(cycle: Cycle, today: date) -> bool:
    return cycle.end_date is None and today - cycle.start_date < timedelta(days=10)
