"""FR-RP-01 Risk Prediction (UC-01), FR-LA-02 Lifestyle and FR-RS-03 Recommendations (UC-02)."""
from app.database import SessionLocal
from app.services import model_registry, prediction_engine

from .conftest import HEALTHY, HIGH, register


def test_predict_low_risk_with_explanation(client, patient):
    r = client.post("/api/predict", headers=patient["headers"], json=HEALTHY)
    assert r.status_code == 201, r.text
    body = r.json()
    rec = body["record"]
    assert rec["risk_level"] == "Low"
    assert len(rec["factors"]) == 4 and len(rec["explanation"]) > 30
    assert len(rec["recommendations"]) >= 3
    assert rec["used_fallback"] is False
    assert abs(sum(rec["probabilities"].values()) - 1) < 0.01
    assert body["alert"] is None
    assert "NOT a medical diagnosis" in body["disclaimer"]
    assert body["processing_ms"] < 3000  # NFR-01


def test_predict_high_risk(client, patient):
    rec = client.post("/api/predict", headers=patient["headers"], json=HIGH).json()["record"]
    assert rec["risk_level"] == "High"
    assert any(r["category"] == "medical" for r in rec["recommendations"])


def test_predict_validation(client, patient):
    h = patient["headers"]
    assert client.post("/api/predict", headers=h, json={**HEALTHY, "weight_kg": 5}).status_code == 422
    assert client.post("/api/predict", headers=h, json={**HEALTHY, "glucose": 999}).status_code == 422
    missing = {k: v for k, v in HEALTHY.items() if k != "glucose"}
    assert client.post("/api/predict", headers=h, json=missing).status_code == 422
    r = client.post("/api/predict", headers=h, json={**HEALTHY, "weight_kg": 290, "height_cm": 100})
    assert r.status_code == 422 and "not medically plausible" in r.json()["detail"]


def test_predict_is_cached_for_identical_inputs(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    with SessionLocal() as db:
        result = prediction_engine.predict(db, 25, 55 / 1.65 ** 2, 85, False)
    assert result["cached"] is True


def test_rule_based_fallback_when_model_unavailable(client, patient, monkeypatch):
    monkeypatch.setattr(model_registry, "active", lambda db: None)
    rec = client.post("/api/predict", headers=patient["headers"],
                      json={**HIGH, "glucose": 161}).json()["record"]
    assert rec["used_fallback"] is True and rec["model_version"] == "rule-fallback"
    assert rec["risk_level"] == "High"
    assert "fallback" in rec["explanation"]


def test_fallback_when_inference_raises(client, patient, monkeypatch):
    class Broken:
        def predict_proba(self, _):
            raise RuntimeError("corrupt model")
    monkeypatch.setattr(prediction_engine, "current_bundle",
                        lambda db: {"model": Broken(), "label_names": ["Low", "Medium", "High"]})
    rec = client.post("/api/predict", headers=patient["headers"],
                      json={**HEALTHY, "age": 26}).json()["record"]
    assert rec["used_fallback"] is True and rec["risk_level"] == "Low"


def test_engine_failure_returns_503(client, patient, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(prediction_engine, "predict", boom)
    r = client.post("/api/predict", headers=patient["headers"], json=HEALTHY)
    assert r.status_code == 503 and "retry" in r.json()["detail"]


def test_latest_record(client):
    p = register(client)
    assert client.get("/api/predict/latest", headers=p["headers"]).status_code == 404
    client.post("/api/predict", headers=p["headers"], json=HEALTHY)
    assert client.get("/api/predict/latest", headers=p["headers"]).json()["risk_level"] == "Low"


# ---------------- lifestyle + recommendations ----------------
def test_lifestyle_requires_assessment(client, patient):
    r = client.post("/api/lifestyle", headers=patient["headers"], json={})
    assert r.status_code == 400


def test_lifestyle_report_and_personalised_recommendations(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HIGH)
    r = client.post("/api/lifestyle", headers=h,
                    json={"diet_type": "junk", "activity_level": "low", "sleep_hours": 5})
    assert r.status_code == 201
    rec = r.json()["record"]
    rep = rec["lifestyle"]["report"]
    assert rep["habits"]["diet"]["impact"] == "negative"
    assert rep["contribution"] == "High" and "AMPLIFYING" in rep["summary"]
    assert rec["lifestyle"]["lifestyle_score"] == 0
    cats = [t["category"] for t in rec["recommendations"]]
    # SRS FR-RS-03: diet ranked above exercise when sugar is high
    assert cats.index("diet") < cats.index("exercise")


def test_lifestyle_defaults_applied(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    rep = client.post("/api/lifestyle", headers=h, json={}).json()["record"]["lifestyle"]
    assert rep["diet_type"] == "mixed" and rep["activity_level"] == "average"
    assert rep["report"]["defaults_applied"] is True and rep["report"]["defaults_note"]


def test_lifestyle_healthy_habits(client, patient):
    h = patient["headers"]
    client.post("/api/predict", headers=h, json=HEALTHY)
    rec = client.post("/api/lifestyle", headers=h, json={
        "diet_type": "healthy", "activity_level": "high", "sleep_hours": 8}).json()["record"]
    assert rec["lifestyle"]["report"]["contribution"] == "Low"
    assert "protective" in rec["lifestyle"]["report"]["summary"]
    assert any(t["title"] == "Keep your healthy diet" for t in rec["recommendations"])


def test_lifestyle_for_specific_record_and_ownership(client, patient):
    h = patient["headers"]
    rid = client.post("/api/predict", headers=h, json=HEALTHY).json()["record"]["id"]
    r = client.post("/api/lifestyle", headers=h, json={"record_id": rid, "sleep_hours": 6.5})
    assert r.status_code == 201 and r.json()["record"]["id"] == rid
    other = register(client)
    r = client.post("/api/lifestyle", headers=other["headers"], json={"record_id": rid})
    assert r.status_code == 404
