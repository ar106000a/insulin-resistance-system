"""
PredictionEngine (SDD §5) -> FR-RP-01, UC-01.

Serves the model marked active in the registry. Results for identical inputs
are cached for 10 minutes (SDD §11.1). If the model cannot be loaded, a
transparent rule-based fallback answers instead (SDD §11.2), and the
response says which engine produced it.
"""
import json
import logging
import threading
from pathlib import Path

import joblib
from sqlalchemy.orm import Session

from ..cache import cache
from ..config import settings
from . import model_registry, settings_store

log = logging.getLogger("app.prediction")

LEVELS = ["Low", "Medium", "High"]
DISCLAIMER = ("This is an AI-based risk analysis for awareness only. It is NOT a medical "
              "diagnosis. Consult a doctor for clinical testing (e.g. fasting insulin, "
              "HbA1c or HOMA-IR).")

_lock = threading.Lock()
_loaded: dict = {"version": None, "bundle": None}


def _load(version: str, path: str):
    with _lock:
        if _loaded["version"] == version:
            return _loaded["bundle"]
        try:
            bundle = joblib.load(Path(path))
            _loaded.update(version=version, bundle=bundle)
            log.info("loaded model %s", version)
            return bundle
        except Exception as exc:
            log.error("model %s failed to load: %s", version, exc)
            _loaded.update(version=None, bundle=None)
            return None


def current_bundle(db: Session):
    row = model_registry.active(db)
    if row is None:
        return None
    return _load(row.version, row.file_path)


def reset() -> None:
    with _lock:
        _loaded.update(version=None, bundle=None)


def bmi_category(bmi: float) -> str:
    if bmi < 18.5:
        return "underweight"
    if bmi < 25:
        return "healthy"
    if bmi < 30:
        return "overweight"
    return "obese"


def glucose_category(g: float) -> str:
    if g < 100:
        return "normal"
    if g < 126:
        return "pre-diabetes range"
    return "diabetes range"


def rule_score(age: int, bmi: float, glucose: float, family_history: bool) -> float:
    score = 0.0
    score += 0.35 if bmi >= 30 else 0.20 if bmi >= 25 else 0.0
    score += 0.40 if glucose >= 126 else 0.25 if glucose >= 100 else 0.0
    score += 0.10 if age >= 45 else 0.0
    score += 0.15 if family_history else 0.0
    return min(score, 1.0)


def build_factors(age: int, bmi: float, glucose: float, family_history: bool) -> list[dict]:
    return [
        {"factor": "BMI", "value": round(bmi, 1),
         "impact": "raises risk" if bmi >= 25 else "neutral" if bmi < 18.5 else "protective",
         "note": f"BMI {bmi:.1f} is in the '{bmi_category(bmi)}' range (WHO classification)."},
        {"factor": "Fasting glucose", "value": glucose,
         "impact": "raises risk" if glucose >= 100 else "protective",
         "note": f"{glucose:.0f} mg/dL is in the '{glucose_category(glucose)}' "
                 "(ADA fasting thresholds 100 / 126 mg/dL)."},
        {"factor": "Age", "value": age,
         "impact": "raises risk" if age >= 45 else "neutral",
         "note": "Metabolic risk rises noticeably from about age 45." if age >= 45
                 else "Age is not a major risk multiplier for you yet."},
        {"factor": "Family history", "value": "Yes" if family_history else "No",
         "impact": "raises risk" if family_history else "protective",
         "note": "Diabetes in close relatives increases genetic predisposition."
                 if family_history else "No reported family history of diabetes."},
    ]


def predict(db: Session, age: int, bmi: float, glucose: float, family_history: bool) -> dict:
    bundle = current_bundle(db)
    version = _loaded["version"] if bundle is not None else "rule-fallback"
    key = f"pred:{version}:{age}:{bmi:.2f}:{glucose:.1f}:{int(family_history)}"
    cached = cache.get_json(key)
    if cached is not None:
        cached["cached"] = True
        return cached

    factors = build_factors(age, bmi, glucose, family_history)
    used_fallback = bundle is None
    if bundle is not None:
        try:
            raw = bundle["model"].predict_proba([[age, bmi, glucose, int(family_history)]])[0]
            probs = {label: float(p) for label, p in zip(bundle["label_names"], raw, strict=False)}
            for lv in LEVELS:
                probs.setdefault(lv, 0.0)
            level = max(LEVELS, key=lambda lv: probs[lv])
            score = probs["Medium"] * 0.5 + probs["High"]
            engine_note = (f"The {bundle.get('algorithm', 'ML')} classifier "
                           f"(model {version}) analysed your inputs.")
        except Exception as exc:  # SDD §11.2 model failover
            log.error("inference failed, using fallback: %s", exc)
            used_fallback = True
    if used_fallback:
        version = "rule-fallback"
        score = rule_score(age, bmi, glucose, family_history)
        lo = settings_store.get(db, "fallback_low_cutoff")
        hi = settings_store.get(db, "fallback_high_cutoff")
        level = "Low" if score < lo else "Medium" if score < hi else "High"
        probs = {lv: (1.0 if lv == level else 0.0) for lv in LEVELS}
        engine_note = ("The AI model is temporarily unavailable, so the transparent "
                       "rule-based fallback engine produced this result.")

    drivers = [f["note"] for f in factors if f["impact"] == "raises risk"]
    explanation = (f"{engine_note} Predicted risk: {level.upper()} "
                   f"(risk score {score * 100:.0f}/100). "
                   + (" ".join(drivers) if drivers
                      else "None of your inputs are in a raised-risk range.")).strip()

    result = {
        "risk_level": level,
        "risk_score": round(float(score), 4),
        "probabilities": {k: round(v, 4) for k, v in probs.items()},
        "explanation": explanation,
        "factors": factors,
        "model_version": version,
        "used_fallback": used_fallback,
        "disclaimer": DISCLAIMER,
        "cached": False,
    }
    cache.set_json(key, result, settings.PREDICTION_CACHE_TTL)
    return result


def probabilities_json(result: dict) -> str:
    return json.dumps({"probabilities": result["probabilities"], "factors": result["factors"]})
