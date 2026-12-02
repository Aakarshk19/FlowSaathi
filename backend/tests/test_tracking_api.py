from datetime import date, timedelta


def post_cycle(client, headers, start, end=None):
    body = {"start_date": start}
    if end:
        body["end_date"] = end
    return client.post("/api/v1/cycles", headers=headers, json=body)


def test_prediction_uses_history(client, user):
    post_cycle(client, user["headers"], "2026-01-01")
    post_cycle(client, user["headers"], "2026-01-30")
    prediction = client.get("/api/v1/predictions/cycle", headers=user["headers"]).json()
    assert prediction["next_period"] == "2026-02-28"
    assert prediction["basis"] == "history" and prediction["confidence"] > 0


def test_single_cycle_uses_defaults(client, user):
    post_cycle(client, user["headers"], "2026-01-01")
    prediction = client.get("/api/v1/predictions/cycle", headers=user["headers"]).json()
    assert prediction["basis"] == "defaults" and prediction["next_period"] == "2026-01-29"


def test_cycle_validation(client, user):
    tomorrow = (date.today() + timedelta(days=3)).isoformat()
    assert post_cycle(client, user["headers"], tomorrow).status_code == 422
    assert post_cycle(client, user["headers"], "2026-03-10", "2026-03-01").status_code == 422
    assert post_cycle(client, user["headers"], "2026-03-01", "2026-04-20").status_code == 422
    assert post_cycle(client, user["headers"], "2026-03-01").status_code == 201
    assert post_cycle(client, user["headers"], "2026-03-01").status_code == 409


def test_cycle_update_delete_and_listing(client, user):
    first = post_cycle(client, user["headers"], "2026-01-01").json()
    post_cycle(client, user["headers"], "2026-01-29")
    patched = client.patch(f"/api/v1/cycles/{first['id']}", headers=user["headers"], json={"end_date": "2026-01-05"})
    assert patched.status_code == 200
    listing = client.get("/api/v1/cycles", headers=user["headers"]).json()
    assert [c["start_date"] for c in listing] == ["2026-01-29", "2026-01-01"]  # newest first
    assert listing[1]["period_length"] == 5 and listing[1]["cycle_length"] == 28
    assert client.delete(f"/api/v1/cycles/{first['id']}", headers=user["headers"]).status_code == 204
    assert len(client.get("/api/v1/cycles", headers=user["headers"]).json()) == 1


def test_users_cannot_touch_each_others_data(client, user, other_user):
    cycle = post_cycle(client, user["headers"], "2026-01-01").json()
    assert client.delete(f"/api/v1/cycles/{cycle['id']}", headers=other_user["headers"]).status_code == 404
    assert client.get("/api/v1/cycles", headers=other_user["headers"]).json() == []
    client.put("/api/v1/moods/2026-01-02", headers=user["headers"], json={"mood": "calm"})
    assert client.get("/api/v1/moods?start=2026-01-01&end=2026-01-31", headers=other_user["headers"]).json() == []


def test_daily_log_and_symptoms(client, user):
    saved = client.put(
        "/api/v1/daily-logs/2026-01-02",
        headers=user["headers"],
        json={"flow": "medium", "note": "tired", "symptoms": [{"name": "Cramps", "severity": 3}, {"name": "cramps", "severity": 4}]},
    )
    assert saved.status_code == 200
    assert saved.json()["symptoms"] == [{"name": "cramps", "severity": 4}]  # de-duplicated
    got = client.get("/api/v1/daily-logs/2026-01-02", headers=user["headers"]).json()
    assert got["note"] == "tired"
    # a partial update must not wipe other fields
    client.put("/api/v1/daily-logs/2026-01-02", headers=user["headers"], json={"mood": "sad"})
    got = client.get("/api/v1/daily-logs/2026-01-02", headers=user["headers"]).json()
    assert got["flow"] == "medium" and got["mood"] == "sad" and got["symptoms"]
    assert client.put("/api/v1/daily-logs/2026-01-02", headers=user["headers"], json={"flow": "gushing"}).status_code == 422


def test_moods_and_insights(client, user):
    post_cycle(client, user["headers"], (date.today() - timedelta(days=3)).isoformat())
    for offset, mood in [(0, "tired"), (1, "tired"), (2, "calm")]:
        day = (date.today() - timedelta(days=offset)).isoformat()
        assert client.put(f"/api/v1/moods/{day}", headers=user["headers"], json={"mood": mood, "mood_intensity": 3}).status_code == 200
    assert client.put("/api/v1/moods/2026-01-02", headers=user["headers"], json={"mood": "ecstatic"}).status_code == 422
    insights = client.get("/api/v1/moods/insights", headers=user["headers"]).json()
    assert insights["total_entries"] == 3 and insights["overall"]["tired"] == 2
    assert insights["by_phase"]["menstrual"]["entries"] >= 1
    day = date.today().isoformat()
    assert client.delete(f"/api/v1/moods/{day}", headers=user["headers"]).status_code == 204
    assert client.get("/api/v1/moods/insights", headers=user["headers"]).json()["total_entries"] == 2


def test_calendar_and_dashboard(client, user):
    today = date.today()
    post_cycle(client, user["headers"], (today - timedelta(days=56)).isoformat(), (today - timedelta(days=52)).isoformat())
    post_cycle(client, user["headers"], (today - timedelta(days=28)).isoformat(), (today - timedelta(days=24)).isoformat())
    month = today.strftime("%Y-%m")
    calendar = client.get(f"/api/v1/calendar?month={month}", headers=user["headers"])
    assert calendar.status_code == 200
    days = calendar.json()["days"]
    assert len(days) >= 28 and any(d["period"] or d["predicted_period"] for d in days)
    assert client.get("/api/v1/calendar?month=2026-13", headers=user["headers"]).status_code == 422
    dash = client.get("/api/v1/insights/dashboard", headers=user["headers"]).json()
    assert dash["recorded_cycles"] == 2 and dash["cycle_day"] and dash["phase"]
    assert dash["prediction"]["next_period"]
