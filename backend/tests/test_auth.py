from conftest import PASSWORD, register


def test_health_and_status(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}
    status = client.get("/api/v1/system/status").json()
    assert status["assistant"]["configured"] is False  # honest about missing LLM config
    assert "disclaimer" in status


def test_private_routes_require_authentication(client):
    for path in ("/api/v1/auth/me", "/api/v1/cycles", "/api/v1/conversations", "/api/v1/calendar?month=2026-11"):
        assert client.get(path).status_code == 401


def test_register_login_profile(client):
    account = register(client, "Asha")
    login = client.post("/api/v1/auth/login", json={"email": account["email"], "password": PASSWORD})
    assert login.status_code == 200
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert me.json()["email"] == account["email"]
    assert "password" not in me.text


def test_duplicate_email_and_bad_credentials(client, user):
    again = client.post(
        "/api/v1/auth/register",
        json={"email": user["email"], "password": PASSWORD, "display_name": "x"},
    )
    assert again.status_code == 409
    bad = client.post("/api/v1/auth/login", json={"email": user["email"], "password": "wrong-password-123"})
    assert bad.status_code == 401


def test_weak_password_rejected(client):
    response = client.post(
        "/api/v1/auth/register", json={"email": "weak@example.com", "password": "short", "display_name": "x"}
    )
    assert response.status_code == 422


def test_refresh_cookie_flow_and_logout(client, user):
    # register() already stored the httpOnly refresh cookie on the client
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200 and refreshed.json()["access_token"]
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.clear()
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_password_change_invalidates_old_tokens(client, user):
    new_password = "another-very-secure-password"
    wrong = client.put(
        "/api/v1/me/password",
        headers=user["headers"],
        json={"current_password": "nope-nope-nope", "new_password": new_password},
    )
    assert wrong.status_code == 400
    ok = client.put(
        "/api/v1/me/password",
        headers=user["headers"],
        json={"current_password": PASSWORD, "new_password": new_password},
    )
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me", headers=user["headers"]).status_code == 401  # old token dead
    fresh = {"Authorization": f"Bearer {ok.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=fresh).status_code == 200


def test_profile_update_validation(client, user):
    ok = client.patch(
        "/api/v1/me",
        headers=user["headers"],
        json={"display_name": "Riya", "cycle_length_default": 30, "personalize_chat": False},
    )
    assert ok.status_code == 200 and ok.json()["cycle_length_default"] == 30
    assert ok.json()["personalize_chat"] is False
    assert client.patch("/api/v1/me", headers=user["headers"], json={"cycle_length_default": 5}).status_code == 422
    assert client.patch("/api/v1/me", headers=user["headers"], json={"timezone": "Mars/Base"}).status_code == 422


def test_export_and_delete_account(client, user):
    client.post("/api/v1/cycles", headers=user["headers"], json={"start_date": "2026-01-01"})
    export = client.get("/api/v1/me/export", headers=user["headers"]).json()
    assert export["profile"]["email"] == user["email"] and len(export["cycles"]) == 1
    assert client.delete("/api/v1/me", headers=user["headers"]).status_code == 204
    assert client.get("/api/v1/auth/me", headers=user["headers"]).status_code == 401
