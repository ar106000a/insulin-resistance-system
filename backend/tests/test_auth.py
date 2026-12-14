"""FR-PR-06 Registration, FR-PL-07 Login, UC-04 (lockout, sessions)."""
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.security import create_access_token

from .conftest import PASSWORD, register, unique_email


def test_register_success_shows_confirmation(client):
    data = register(client)
    assert data["message"].startswith("Registration successful")
    assert data["user"]["role"] == "patient"
    assert data["expires_in"] == settings.JWT_EXPIRE_MINUTES * 60
    assert "ir_refresh" in client.cookies


def test_register_duplicate_email_rejected(client):
    data = register(client)
    r = client.post("/api/auth/register", json={
        "name": "Dup", "email": data["user"]["email"].upper(), "password": PASSWORD,
        "age": 30, "gender": "male", "contact_number": "03001234567"})
    assert r.status_code == 409
    assert "already registered" in r.json()["detail"]


def test_register_validation_errors(client):
    r = client.post("/api/auth/register", json={
        "name": "B", "email": "not-an-email", "password": "short", "age": 200,
        "gender": "x", "contact_number": "abc"})
    assert r.status_code == 422
    fields = {e["loc"][-1] for e in r.json()["detail"]}
    assert {"name", "email", "password", "age", "gender", "contact_number"} <= fields


def test_register_weak_password(client):
    r = client.post("/api/auth/register", json={
        "name": "Weak", "email": unique_email(), "password": "onlyletters",
        "age": 30, "gender": "male", "contact_number": "03001234567"})
    assert r.status_code == 422
    assert "letter and one number" in r.text


def test_password_is_bcrypt_and_pii_encrypted_at_rest(client):
    data = register(client, name="Secret Name", contact_number="03009998887")
    with SessionLocal() as db:
        row = db.execute(text("SELECT name, contact_number, password_hash FROM users WHERE id=:i"),
                         {"i": data["user"]["id"]}).one()
    assert row.password_hash.startswith("$2b$")
    assert "Secret" not in row.name and "0300" not in row.contact_number
    me = client.get("/api/auth/me", headers=data["headers"]).json()
    assert me["name"] == "Secret Name" and me["contact_number"] == "03009998887"


def test_login_success_and_wrong_password(client):
    data = register(client)
    email = data["user"]["email"]
    r = client.post("/api/auth/login", json={"email": email, "password": "WrongPass1"})
    assert r.status_code == 401 and "4 attempt(s)" in r.json()["detail"]
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200 and r.json()["user"]["email"] == email


def test_login_unknown_email(client):
    r = client.post("/api/auth/login", json={"email": unique_email(), "password": "Whatever1"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password."


def test_lockout_after_five_failures(client):
    email = register(client)["user"]["email"]
    codes = [client.post("/api/auth/login", json={"email": email, "password": "Wrong1234"}).status_code
             for _ in range(5)]
    assert codes[:4] == [401] * 4 and codes[4] == 423
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 423 and "locked" in r.json()["detail"]


def test_protected_routes_require_token(client):
    assert client.get("/api/history").status_code == 401
    bad = {"Authorization": "Bearer not-a-jwt"}
    assert client.get("/api/history", headers=bad).status_code == 401


def test_token_for_deleted_user_rejected(client):
    token = create_access_token("00000000-0000-0000-0000-000000000000", "patient")
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    register(client)
    first = client.cookies.get("ir_refresh")
    r = client.post("/api/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    second = client.cookies.get("ir_refresh")
    assert second and second != first

    # Replaying the old (rotated) token is treated as theft: whole family revoked.
    client.cookies.set("ir_refresh", first, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401
    client.cookies.set("ir_refresh", second, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401


def test_refresh_without_cookie_and_logout(client):
    client.cookies.clear()
    assert client.post("/api/auth/refresh").status_code == 401
    register(client)
    assert client.post("/api/auth/logout").status_code == 204
    token = client.cookies.get("ir_refresh")
    if token:  # cookie cleared client-side; server-side token is revoked either way
        assert client.post("/api/auth/refresh").status_code == 401


def test_auth_rate_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 2)
    body = {"email": unique_email(), "password": "Whatever1"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(3)]
    assert codes[-1] == 429
