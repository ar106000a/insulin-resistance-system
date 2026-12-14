"""FR-HT-04 / FR-PH-08 History (UC-03), FR-SA-05 Smart Alerts (UC-05), report PDF, dashboard."""
from app.database import SessionLocal
from app.services import alert_system

from .conftest import HEALTHY, HIGH, MEDIUM, register


def test_empty_history(client, patient):
    data = client.get("/api/history", headers=patient["headers"]).json()
    assert data["message"] == "No previous records found."
    assert data["records"] == [] and data["summary"]["total_assessments"] == 0


def test_escalation_alert_trend_and_noise_filter(client, patient):
    h = patient["headers"]
    first = client.post("/api/predict", headers=h, json=HEALTHY).json()
    assert first["alert"] is None  # UC-05 precondition: needs history

    high = client.post("/api/predict", headers=h, json=HIGH).json()
    alert = high["alert"]
    assert alert is not None and alert["severity"] == "critical"
    assert alert["message"].startswith("Risk Escalation Detected")
    assert "consult a doctor" in alert["suggestion"]
    assert (alert["previous_level"], alert["current_level"]) == ("Low", "High")

    # Same level again with a tiny change: no new alert (noise filter)
    again = client.post("/api/predict", headers=h, json={**HIGH, "glucose": 161}).json()
    assert again["alert"] is None

    hist = client.get("/api/history", headers=h).json()
    assert hist["summary"]["total_assessments"] == 3
    assert hist["summary"]["trend"] == "Increasing"
    assert len(hist["chart_data"]) == 3 and hist["chart_data"][0]["level"] == "Low"
    assert any("risen" in s for s in hist["insights"])
    assert hist["records"][0]["created_at"] > hist["records"][-1]["created_at"]  # newest first


def test_small_escalation_below_noise_margin_does_not_alert(client, monkeypatch, patient):
    from app.services import settings_store
    monkeypatch.setattr(settings_store, "get",
                        lambda db, key: 0.99 if key == "alert_noise_margin"
                        else settings_store.DEFAULTS[key][0])
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    assert client.post("/api/predict", headers=h, json=HIGH).json()["alert"] is None


def test_alert_read_flows(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    client.post("/api/predict", headers=h, json=MEDIUM)
    client.post("/api/predict", headers=h, json=HIGH)
    data = client.get("/api/alerts", headers=h).json()
    assert data["unread_count"] >= 1
    assert client.get("/api/alerts/unread-count", headers=h).json()["unread_count"] == data["unread_count"]
    aid = data["alerts"][0]["id"]
    assert client.post(f"/api/alerts/{aid}/read", headers=h).json()["is_read"] is True
    assert client.post("/api/alerts/read-all", headers=h).json() == {"ok": True}
    assert client.get("/api/alerts/unread-count", headers=h).json()["unread_count"] == 0
    other = register(client)
    assert client.post(f"/api/alerts/{aid}/read", headers=other["headers"]).status_code == 404


def test_scheduled_sweep_is_idempotent(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    client.post("/api/predict", headers=h, json=HIGH)
    before = client.get("/api/alerts", headers=h).json()["unread_count"]
    with SessionLocal() as db:
        alert_system.sweep(db)
        alert_system.sweep(db)
    assert client.get("/api/alerts", headers=h).json()["unread_count"] == before


def test_sweep_creates_missing_alert(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    rid = client.post("/api/predict", headers=h, json=HIGH).json()["record"]["id"]
    with SessionLocal() as db:  # simulate an alert lost before it was stored
        from app.models import Alert
        db.query(Alert).filter(Alert.record_id == rid).delete()
        db.commit()
        assert alert_system.sweep(db) >= 1


def test_report_pdf_and_record_ownership(client, patient):
    h = patient["headers"]
    rid = client.post("/api/predict", headers=h, json=MEDIUM).json()["record"]["id"]
    client.post("/api/lifestyle", headers=h, json={"diet_type": "junk"})
    r = client.get(f"/api/history/{rid}/report.pdf", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF" and len(r.content) > 2000
    assert client.get(f"/api/history/{rid}", headers=h).json()["id"] == rid

    other = register(client)
    assert client.get(f"/api/history/{rid}", headers=other["headers"]).status_code == 404
    assert client.get(f"/api/history/{rid}/report.pdf", headers=other["headers"]).status_code == 404


def test_delete_record(client, patient):
    h = patient["headers"]
    rid = client.post("/api/predict", headers=h, json=HEALTHY).json()["record"]["id"]
    assert client.delete(f"/api/history/{rid}", headers=h).status_code == 204
    assert client.get(f"/api/history/{rid}", headers=h).status_code == 404


def test_dashboard(client, patient):
    h = patient["headers"]
    empty = client.get("/api/dashboard", headers=h).json()
    assert empty["latest_record"] is None and empty["top_recommendations"] == []
    client.post("/api/predict", headers=h, json=HEALTHY)
    client.post("/api/predict", headers=h, json=HIGH)
    d = client.get("/api/dashboard", headers=h).json()
    assert d["user_name"] == "Test Patient"
    assert d["latest_record"]["risk_level"] == "High"
    assert len(d["top_recommendations"]) == 3 and len(d["unread_alerts"]) == 1
