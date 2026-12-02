"""Descriptive mood summaries linked to cycle phases. Observational only — no medical claims."""

from collections import Counter, defaultdict
from datetime import date

from app.application.cycles import PHASES, cycle_context


def mood_insights(
    entries: list[tuple[date, str, int | None]],
    starts: list[date],
    expected_cycle_length: int,
    period_length: int,
) -> dict:
    by_phase: dict[str, Counter] = defaultdict(Counter)
    overall: Counter = Counter()
    for day, mood, _ in entries:
        overall[mood] += 1
        info = cycle_context(day, starts, expected_cycle_length, period_length)
        if info:
            by_phase[info.phase][mood] += 1
    phases = {}
    for phase in PHASES:
        counter = by_phase.get(phase)
        total = sum(counter.values()) if counter else 0
        phases[phase] = {
            "entries": total,
            "moods": dict(counter.most_common()) if counter else {},
            "top_mood": counter.most_common(1)[0][0] if counter else None,
        }
    return {
        "total_entries": len(entries),
        "overall": dict(overall.most_common()),
        "by_phase": phases,
        "note": (
            "Patterns need several entries per phase across a few cycles before they mean much. "
            "These are summaries of what you logged, not medical findings."
        ),
    }
