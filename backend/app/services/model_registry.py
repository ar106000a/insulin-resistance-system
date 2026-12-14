"""
AI model registry (SDD ERD: AI_MODEL entity).

Training writes each model to ml/artifacts/models/<version>/{model.joblib,
metrics.json}. On startup the registry syncs that folder into the ai_models
table; administrators can activate any registered version, and the
PredictionEngine always serves the active one.
"""
import json
import logging
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AIModel

log = logging.getLogger("app.models")


def _model_dirs() -> list[Path]:
    root = settings.MODEL_DIR / "models"
    if not root.exists():
        return []
    return sorted(p for p in root.iterdir()
                  if (p / "model.joblib").exists() and (p / "metrics.json").exists())


def register_dir(db: Session, path: Path) -> AIModel | None:
    metrics = json.loads((path / "metrics.json").read_text())
    existing = db.scalar(select(AIModel).where(AIModel.version == metrics["version"]))
    if existing is not None:
        return existing
    row = AIModel(
        name=metrics.get("model_name", "IR-Risk-Classifier"),
        version=metrics["version"], algorithm=metrics["algorithm"],
        accuracy=float(metrics["selected_accuracy"]),
        macro_f1=float(metrics.get("selected_macro_f1", 0.0)),
        metrics_json=json.dumps(metrics), file_path=str(path / "model.joblib"),
        is_active=False)
    db.add(row)
    db.commit()
    log.info("registered model %s (%s)", row.version, row.algorithm)
    return row


def sync(db: Session) -> None:
    """Register any new trained models; make sure exactly one is active."""
    for d in _model_dirs():
        try:
            register_dir(db, d)
        except Exception as exc:
            log.error("could not register model in %s: %s", d, exc)
    if db.scalar(select(AIModel).where(AIModel.is_active.is_(True))) is None:
        latest = db.scalar(select(AIModel).order_by(AIModel.registered_at.desc(),
                                                    AIModel.version.desc()))
        if latest is not None:
            latest.is_active = True
            db.commit()


def active(db: Session) -> AIModel | None:
    return db.scalar(select(AIModel).where(AIModel.is_active.is_(True)))


def activate(db: Session, model_id: str) -> AIModel:
    row = db.get(AIModel, model_id)
    if row is None:
        raise LookupError("Model not found.")
    if not Path(row.file_path).exists():
        raise FileNotFoundError("Model file is missing on disk.")
    db.execute(update(AIModel).values(is_active=False))
    row.is_active = True
    db.commit()
    return row


def serialize(m: AIModel) -> dict:
    metrics = json.loads(m.metrics_json)
    return {"id": m.id, "name": m.name, "version": m.version, "algorithm": m.algorithm,
            "accuracy": m.accuracy, "macro_f1": m.macro_f1, "is_active": m.is_active,
            "registered_at": m.registered_at.isoformat(),
            "dataset": metrics.get("dataset"), "usable_records": metrics.get("usable_records"),
            "label_method": metrics.get("label_method"),
            "feature_importances": metrics.get("feature_importances", {}),
            "cv_macro_f1": metrics.get("cv_macro_f1"),
            "candidates": {k: {"accuracy": v["accuracy"], "macro_f1": v["macro_f1"]}
                           for k, v in metrics.get("candidates", {}).items()},
            "limitation": metrics.get("limitation")}
