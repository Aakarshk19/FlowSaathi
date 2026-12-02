"""Cycle prediction and phase estimation (pure functions, no I/O).

Everything here is an *estimate* derived from the user's own logs. It is not a diagnosis and must
not be used as contraception. Assumptions, stated openly so they can be reviewed:

* Cycle length = days from the first day of one period to the first day of the next.
* Gaps shorter than 15 or longer than 90 days are treated as logging mistakes / missed entries and
  are ignored for averaging.
* Ovulation is estimated at ~14 days before the next period (a typical luteal phase length).
* The fertile window is the 5 days before ovulation plus ovulation day and the day after.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import fmean, pstdev

MIN_VALID_CYCLE = 15
MAX_VALID_CYCLE = 90
LUTEAL_DAYS = 14
FORECAST_CYCLES = 3
PHASES = ("menstrual", "follicular", "ovulation", "luteal")


@dataclass(frozen=True)
class CyclePrediction:
    next_period: date | None
    variation_days: int | None
    confidence: int
    average_cycle_length: float | None
    average_period_length: float | None
    ovulation_date: date | None
    fertile_window_start: date | None
    fertile_window_end: date | None
    basis: str  # "none" | "defaults" | "history"
    cycles_used: int
    days_late: int
    is_irregular: bool
    upcoming_periods: list[date] = field(default_factory=list)
    reason: str = ""


@dataclass(frozen=True)
class CycleDay:
    phase: str
    cycle_day: int
    cycle_start: date
    cycle_length: int
    is_fertile: bool
    is_ovulation: bool


def cycle_lengths(starts: list[date]) -> list[int]:
    ordered = sorted(set(starts))
    gaps = [(b - a).days for a, b in zip(ordered, ordered[1:], strict=False)]
    return [g for g in gaps if MIN_VALID_CYCLE <= g <= MAX_VALID_CYCLE]


def average_period_length(cycles: list[tuple[date, date | None]], default: int) -> float:
    lengths = [
        (end - start).days + 1
        for start, end in cycles
        if end is not None and 1 <= (end - start).days + 1 <= 10
    ][-6:]
    return round(fmean(lengths), 1) if lengths else float(default)


def predict_cycle(
    starts: list[date],
    *,
    default_cycle_length: int = 28,
    default_period_length: int = 5,
    period_length: float | None = None,
    today: date | None = None,
) -> CyclePrediction:
    today = today or date.today()
    ordered = sorted(set(starts))
    period_len = period_length if period_length is not None else float(default_period_length)
    if not ordered:
        return CyclePrediction(
            None, None, 0, None, period_len, None, None, None, "none", 0, 0, False, [],
            "Log the first day of your last period to see your first estimate.",
        )  # fmt: skip

    lengths = cycle_lengths(ordered)[-6:]
    if lengths:
        weights = list(range(1, len(lengths) + 1))  # recent cycles count more
        average = sum(n * w for n, w in zip(lengths, weights, strict=True)) / sum(weights)
        variation = max(1, round(pstdev(lengths)))
        confidence = max(10, min(90, 35 + len(lengths) * 10 - min(20, variation * 3)))
        basis, reason = "history", "Estimate uses a recency-weighted average of your recent cycles."
        shown_average = round(fmean(lengths), 1)
    else:
        average, variation, confidence = float(default_cycle_length), None, 20
        basis = "defaults"
        shown_average = None
        reason = (
            "Based on your typical cycle length setting. Log a second period start for a more "
            "personal estimate."
        )

    length_days = round(average)
    next_period = ordered[-1] + timedelta(days=length_days)
    ovulation = next_period - timedelta(days=LUTEAL_DAYS)
    upcoming = [next_period + timedelta(days=length_days * i) for i in range(FORECAST_CYCLES)]
    irregular = bool(lengths) and (
        (variation or 0) > 7 or not 21 <= average <= 45
    )
    return CyclePrediction(
        next_period=next_period,
        variation_days=variation,
        confidence=confidence,
        average_cycle_length=shown_average,
        average_period_length=period_len,
        ovulation_date=ovulation,
        fertile_window_start=ovulation - timedelta(days=5),
        fertile_window_end=ovulation + timedelta(days=1),
        basis=basis,
        cycles_used=len(lengths),
        days_late=max(0, (today - next_period).days),
        is_irregular=irregular,
        upcoming_periods=upcoming,
        reason=reason,
    )


def cycle_context(
    day: date, starts: list[date], expected_length: int, period_length: int
) -> CycleDay | None:
    """Phase and cycle-day for any date, using real cycle boundaries where known and repeating the
    expected length after the last logged start (up to FORECAST_CYCLES cycles ahead)."""
    ordered = sorted(set(starts))
    prior = [s for s in ordered if s <= day]
    if not prior:
        return None
    start = prior[-1]
    following = next((s for s in ordered if s > day), None)
    if following is not None:
        length = (following - start).days
        offset = (day - start).days
    else:
        length = expected_length
        offset = (day - start).days
        if length <= 0 or offset >= length * (FORECAST_CYCLES + 1):
            return None
        start += timedelta(days=(offset // length) * length)
        offset %= length
    if not MIN_VALID_CYCLE <= length <= MAX_VALID_CYCLE:
        return None
    ovulation_offset = length - LUTEAL_DAYS
    bleed_days = max(1, min(period_length, ovulation_offset - 2))
    is_ovulation = offset == ovulation_offset
    if offset < bleed_days:
        phase = "menstrual"
    elif ovulation_offset - 1 <= offset <= ovulation_offset + 1:
        phase = "ovulation"
    elif offset < ovulation_offset - 1:
        phase = "follicular"
    else:
        phase = "luteal"
    return CycleDay(
        phase=phase,
        cycle_day=offset + 1,
        cycle_start=start,
        cycle_length=length,
        is_fertile=ovulation_offset - 5 <= offset <= ovulation_offset + 1,
        is_ovulation=is_ovulation,
    )
