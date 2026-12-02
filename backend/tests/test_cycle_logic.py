from datetime import date, timedelta

from app.application.calendar import CycleSpan, build_calendar
from app.application.cycles import cycle_context, cycle_lengths, predict_cycle
from app.application.moods import mood_insights

D = date


def test_weighted_prediction_and_outlier_filter():
    starts = [D(2026, 1, 1), D(2026, 1, 30), D(2026, 2, 27), D(2026, 4, 28)]  # last gap = 60 days
    assert cycle_lengths(starts) == [29, 28, 60]
    starts = [D(2026, 1, 1), D(2026, 1, 30), D(2026, 2, 27), D(2026, 2, 28)]  # 1-day gap = double entry
    assert cycle_lengths(starts) == [29, 28]


def test_prediction_basics():
    p = predict_cycle([D(2026, 1, 1), D(2026, 1, 30)], today=D(2026, 2, 1))
    assert p.next_period == D(2026, 2, 28) and p.basis == "history"
    assert p.ovulation_date == D(2026, 2, 14) and len(p.upcoming_periods) == 3


def test_no_history_and_defaults():
    assert predict_cycle([]).next_period is None
    p = predict_cycle([D(2026, 10, 20)], default_cycle_length=30, today=D(2026, 10, 25))
    assert p.next_period == D(2026, 11, 19) and p.basis == "defaults" and p.confidence == 20


def test_late_period_is_reported():
    starts = [D(2026, 1, 1), D(2026, 1, 29)]  # 28-day cycle -> next period expected 26 Feb
    assert predict_cycle(starts, today=D(2026, 2, 20)).days_late == 0
    assert predict_cycle(starts, today=D(2026, 3, 5)).days_late == 7


def test_phases_follow_the_cycle():
    starts = [D(2026, 10, 1)]
    phases = {d: cycle_context(D(2026, 10, 1) + timedelta(days=d), starts, 28, 5) for d in range(0, 28)}
    assert phases[0].phase == "menstrual" and phases[0].cycle_day == 1
    assert phases[4].phase == "menstrual" and phases[5].phase == "follicular"
    assert phases[14].is_ovulation and phases[14].phase == "ovulation"  # 28 - 14 = day offset 14
    assert phases[9].is_fertile and phases[15].is_fertile and not phases[16].is_fertile
    assert phases[20].phase == "luteal"
    assert cycle_context(D(2026, 9, 30), starts, 28, 5) is None  # before any logged period


def test_phases_roll_forward_but_not_forever():
    starts = [D(2026, 10, 1)]
    assert cycle_context(D(2026, 10, 29), starts, 28, 5).cycle_day == 1  # next predicted cycle
    assert cycle_context(D(2028, 10, 29), starts, 28, 5) is None


def test_calendar_marks_logged_and_predicted_days():
    today = D(2026, 11, 7)
    starts = [D(2026, 9, 28), D(2026, 10, 26)]
    spans = [CycleSpan(starts[0], D(2026, 10, 2)), CycleSpan(starts[1], None)]
    prediction = predict_cycle(starts, today=today)
    days = build_calendar(
        "2026-11", cycles=spans, logs={D(2026, 11, 5): {"mood": "calm", "flow": None}},
        prediction=prediction, expected_cycle_length=28, period_length=5, today=today,
    )
    by_date = {d["date"]: d for d in days}
    assert len(days) == 30
    assert by_date["2026-11-05"]["mood"] == "calm" and by_date["2026-11-05"]["has_log"]
    assert by_date["2026-11-07"]["is_today"]
    predicted = [d for d in by_date if by_date[d]["predicted_period"]]
    assert predicted[0] == "2026-11-23" and len(predicted) == 5
    assert not any(by_date[d]["period"] for d in by_date if d >= "2026-11-01")  # Oct 26 + 5 days ends Oct 30


def test_ongoing_period_without_end_date():
    today = D(2026, 11, 2)
    spans = [CycleSpan(D(2026, 10, 31), None)]
    days = build_calendar(
        "2026-11", cycles=spans, logs={}, prediction=predict_cycle([D(2026, 10, 31)], today=today),
        expected_cycle_length=28, period_length=5, today=today,
    )
    by_date = {d["date"]: d for d in days}
    assert by_date["2026-11-01"]["period"] and by_date["2026-11-02"]["period"]
    assert by_date["2026-11-03"]["predicted_period"] and by_date["2026-11-04"]["predicted_period"]


def test_mood_insights_group_by_phase():
    starts = [D(2026, 10, 1)]
    entries = [(D(2026, 10, 2), "tired", 3), (D(2026, 10, 3), "tired", 2), (D(2026, 10, 10), "happy", 4)]
    result = mood_insights(entries, starts, 28, 5)
    assert result["by_phase"]["menstrual"]["top_mood"] == "tired"
    assert result["by_phase"]["follicular"]["top_mood"] == "happy"
    assert result["by_phase"]["luteal"]["top_mood"] is None
