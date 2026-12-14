"""Unit tests for services plus system endpoints."""
import pytest

from app.cache import _MemoryBackend
from app.config import Settings
from app.services import lifestyle_analyzer, recommendation_service
from app.services.history_manager import compute_trend
from app.services.prediction_engine import build_factors, rule_score


def test_health_readiness_and_security_headers(client):
    r = client.get("/health")
    assert r.json() == {"status": "ok"}
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY" and "X-Request-ID" in r.headers
    ready = client.get("/api/health").json()
    assert ready["status"] == "ok" and ready["database"] is True and ready["model"]


def test_model_info(client):
    info = client.get("/api/model-info").json()
    assert info["available"] is True and 0 < info["accuracy"] <= 1
    assert set(info["feature_importances"]) == {"age", "bmi", "glucose", "family_history"}


@pytest.mark.parametrize("scores,expected", [
    ([0.2], "Not enough data"),
    ([0.1, 0.3, 0.6], "Increasing"),
    ([0.7, 0.4, 0.2], "Decreasing"),
    ([0.4, 0.41, 0.4], "Stable"),
])
def test_compute_trend(scores, expected):
    assert compute_trend(scores) == expected


@pytest.mark.parametrize("hours,points", [(8, 0), (6.5, 1), (9.5, 1), (4, 2), (12, 2)])
def test_sleep_scoring(hours, points):
    rep = lifestyle_analyzer.analyze("mixed", "average", hours, "Low")
    assert rep["habits"]["sleep"]["points"] == points


def test_lifestyle_summary_branches():
    assert "eroding" in lifestyle_analyzer.analyze("junk", "low", 5, "Low")["summary"]
    assert "Maintain" in lifestyle_analyzer.analyze("healthy", "high", 8, "Low")["summary"]
    assert "non-modifiable" in lifestyle_analyzer.analyze("healthy", "high", 8, "High")["summary"]


def test_general_recommendations_without_lifestyle():
    tips = recommendation_service.generate("High", 140, None)
    assert [t["priority"] for t in tips] == list(range(1, len(tips) + 1))
    assert tips[0]["category"] == "medical"
    assert len(recommendation_service.generate("Low", 85, None)) == 4


def test_rule_score_and_factors():
    assert rule_score(25, 22, 85, False) == 0
    assert rule_score(60, 35, 150, True) == 1.0
    f = {x["factor"]: x for x in build_factors(50, 17, 90, False)}
    assert f["BMI"]["impact"] == "neutral" and f["Age"]["impact"] == "raises risk"


def test_memory_cache_ttl_and_counter(monkeypatch):
    import app.cache as c
    clock = [100.0]
    monkeypatch.setattr(c.time, "monotonic", lambda: clock[0])
    m = _MemoryBackend()
    m.set("k", "v", 10)
    assert m.get("k") == "v"
    assert m.incr("n", 60) == 1 and m.incr("n", 60) == 2
    clock[0] += 61
    assert m.get("k") is None and m.incr("n", 60) == 1


def test_production_config_guard():
    with pytest.raises(ValueError, match="Unsafe production configuration"):
        Settings(ENV="production", DATABASE_URL="sqlite:///x.db")
    ok = Settings(ENV="production", DATABASE_URL="postgresql://u:p@h/db",
                  JWT_SECRET="x" * 40, AES_KEY="MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")
    assert len(ok.aes_key_bytes) == 32 and ok.cors_origins


def test_refresh_token_is_not_an_access_token():
    import jwt

    from app.config import settings
    from app.security import create_access_token, decode_access_token
    good = create_access_token("u1", "patient")
    assert decode_access_token(good)["sub"] == "u1"
    forged = jwt.encode({"sub": "u1", "type": "refresh"}, settings.JWT_SECRET,
                        algorithm=settings.JWT_ALGORITHM)
    assert decode_access_token(forged) is None


def test_cli_migrate_and_sweep(capsys):
    from app.cli import main
    assert main(["migrate"]) == 0
    assert main(["sweep-alerts"]) == 0
    assert "Alerts created" in capsys.readouterr().out
