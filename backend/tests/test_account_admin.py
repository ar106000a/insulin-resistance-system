"""Account self-service and the Health Administrator console (RBAC)."""
from sqlalchemy import select

from app.database import SessionLocal
from app.models import HealthRecord
from app.routers import admin as admin_router

from .conftest import HEALTHY, HIGH, PASSWORD, register


def test_profile_update(client, patient):
    r = client.patch("/api/account", headers=patient["headers"],
                     json={"name": "  New   Name ", "age": 41, "contact_number": "+1 555 0100"})
    assert r.status_code == 200
    assert r.json()["name"] == "New Name" and r.json()["age"] == 41
    assert client.patch("/api/account", headers=patient["headers"],
                        json={"contact_number": "abc"}).status_code == 422


def test_password_change(client, patient):
    h, email = patient["headers"], patient["user"]["email"]
    bad = client.post("/api/account/password", headers=h,
                      json={"current_password": "Nope12345", "new_password": "Brandnew9"})
    assert bad.status_code == 400
    ok = client.post("/api/account/password", headers=h,
                     json={"current_password": PASSWORD, "new_password": "Brandnew9"})
    assert ok.status_code == 204
    assert client.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "Brandnew9"}).status_code == 200


def test_export_and_delete_account(client):
    p = register(client)
    h = p["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    client.post("/api/predict", headers=h, json=HIGH)
    export = client.get("/api/account/export", headers=h).json()
    assert export["profile"]["email"] == p["user"]["email"]
    assert len(export["history"]) == 2 and len(export["alerts"]) == 1

    assert client.request("DELETE", "/api/account", headers=h,
                          json={"password": "wrong"}).status_code == 400
    assert client.request("DELETE", "/api/account", headers=h,
                          json={"password": PASSWORD}).status_code == 204
    assert client.get("/api/auth/me", headers=h).status_code == 401
    with SessionLocal() as db:  # health data removed by ON DELETE CASCADE
        assert db.scalars(select(HealthRecord).where(
            HealthRecord.user_id == p["user"]["id"])).first() is None


def test_patient_cannot_access_admin(client, patient):
    for path in ("/api/admin/stats", "/api/admin/models", "/api/admin/users",
                 "/api/admin/settings", "/api/admin/audit-logs"):
        assert client.get(path, headers=patient["headers"]).status_code == 403


def test_admin_stats_are_aggregated(client, admin, patient):
    client.post("/api/predict", headers=patient["headers"], json=HEALTHY)
    s = client.get("/api/admin/stats", headers=admin["headers"]).json()
    assert s["users"]["total"] >= 2 and s["assessments"]["total"] >= 1
    assert set(s["assessments"]["risk_distribution"]) == {"Low", "Medium", "High"}
    assert s["system"]["database"] == "sqlite"
    assert "glucose" not in str(s["assessments"]["daily_30d"])  # no per-patient data


def test_admin_models_activate(client, admin):
    models = client.get("/api/admin/models", headers=admin["headers"]).json()
    assert models and sum(m["is_active"] for m in models) == 1
    active = next(m for m in models if m["is_active"])
    r = client.post(f"/api/admin/models/{active['id']}/activate", headers=admin["headers"])
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert client.post("/api/admin/models/missing/activate",
                       headers=admin["headers"]).status_code == 404


def test_admin_retrain_background(client, admin, monkeypatch):
    calls = []
    monkeypatch.setattr(admin_router, "retrain_model_sync", lambda: calls.append(1))
    r = client.post("/api/admin/models/retrain", headers=admin["headers"])
    assert r.status_code == 202 and r.json()["status"] == "started"
    assert calls == [1]


def test_admin_settings(client, admin):
    h = admin["headers"]
    rows = client.get("/api/admin/settings", headers=h).json()
    assert {r["key"] for r in rows} >= {"alert_noise_margin", "trend_slope_threshold"}
    r = client.put("/api/admin/settings/alert_noise_margin", headers=h, json={"value": 0.1})
    assert r.status_code == 200 and r.json()["value"] == 0.1
    assert client.put("/api/admin/settings/alert_noise_margin", headers=h,
                      json={"value": 5}).status_code == 422
    assert client.put("/api/admin/settings/nope", headers=h, json={"value": 1}).status_code == 404
    client.put("/api/admin/settings/alert_noise_margin", headers=h, json={"value": 0.08})


def test_admin_users_and_audit(client, admin):
    target = register(client)
    h = admin["headers"]
    page = client.get("/api/admin/users", headers=h,
                      params={"q": target["user"]["email"]}).json()
    assert page["total"] == 1 and "name" not in page["items"][0]  # metadata only
    uid = page["items"][0]["id"]
    assert client.patch(f"/api/admin/users/{uid}", headers=h,
                        json={"is_active": False}).json()["is_active"] is False
    assert client.get("/api/auth/me", headers=target["headers"]).status_code == 401
    client.patch(f"/api/admin/users/{uid}", headers=h, json={"is_active": True})
    assert client.patch("/api/admin/users/missing", headers=h, json={}).status_code == 404

    logs = client.get("/api/admin/audit-logs", headers=h, params={"action": "user_updated"}).json()
    assert logs and logs[0]["action"] == "user_updated"


def test_admin_cannot_demote_self(client, admin):
    me = client.get("/api/auth/me", headers=admin["headers"]).json()
    r = client.patch(f"/api/admin/users/{me['id']}", headers=admin["headers"], json={"role": "patient"})
    assert r.status_code == 400
