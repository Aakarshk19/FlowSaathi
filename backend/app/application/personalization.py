"""Builds the short, structured summary of a user's own logs that may accompany a chat question.

Only structured fields are shared (never free-text notes, never the user's name or e-mail), and
only when the user has left "personalised answers" switched on.
"""

from datetime import date

from app.application.cycles import CyclePrediction, cycle_context


def build_user_context(
    *,
    today: date,
    starts: list[date],
    expected_cycle_length: int,
    period_length: int,
    prediction: CyclePrediction,
    recent_logs: list[dict],
) -> str | None:
    lines: list[str] = []
    info = cycle_context(today, starts, expected_cycle_length, period_length)
    if info:
        lines.append(
            f"Today is estimated cycle day {info.cycle_day} (estimated {info.phase} phase)."
        )
    if prediction.next_period:
        detail = f"+/-{prediction.variation_days} days, " if prediction.variation_days else ""
        lines.append(f"Next period expected around {prediction.next_period.isoformat()} ({detail}estimate).")
        if prediction.days_late > 0:
            lines.append(f"The period is {prediction.days_late} day(s) later than the estimate.")
    if prediction.is_irregular:
        lines.append("Logged cycle lengths vary a lot or fall outside 21-45 days.")
    moods = [f"{log['date']}: {log['mood']}" for log in recent_logs if log.get("mood")]
    if moods:
        lines.append("Recent moods: " + "; ".join(moods[-7:]) + ".")
    symptoms = [
        f"{log['date']}: " + ", ".join(f"{n} ({s}/5)" for n, s in log["symptoms"])
        for log in recent_logs
        if log.get("symptoms")
    ]
    if symptoms:
        lines.append("Recent symptoms: " + "; ".join(symptoms[-5:]) + ".")
    return "\n".join(f"- {line}" for line in lines) if lines else None
