"""
Admin-tunable system parameters (SRS §2.1.1: administrators manage AI
parameters). Values live in the system_settings table; defaults below are
seeded on startup and used if the table is empty.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SystemSetting

DEFAULTS: dict[str, tuple[float, str, float, float]] = {
    # key: (default, description, min, max)
    "alert_noise_margin": (0.08, "Minimum rise of the latest risk score above the "
                           "historical average before an escalation alert fires "
                           "(noise filter, FR-SA-05).", 0.0, 0.5),
    "alert_history_window": (5, "How many previous assessments form the historical "
                             "average used by the alert system.", 1, 20),
    "trend_slope_threshold": (0.03, "Per-assessment change in risk score treated as "
                              "Increasing/Decreasing (FR-HT-04).", 0.005, 0.2),
    "fallback_low_cutoff": (0.30, "Rule-based fallback: score below this is Low risk.", 0.05, 0.6),
    "fallback_high_cutoff": (0.60, "Rule-based fallback: score at/above this is High risk.", 0.3, 0.95),
}


def seed_defaults(db: Session) -> None:
    existing = {s.key for s in db.scalars(select(SystemSetting))}
    for key, (value, desc, _, _) in DEFAULTS.items():
        if key not in existing:
            db.add(SystemSetting(key=key, value=value, description=desc))
    db.commit()


def get(db: Session, key: str) -> float:
    row = db.get(SystemSetting, key)
    return float(row.value) if row is not None else float(DEFAULTS[key][0])


def all_settings(db: Session) -> list[dict]:
    rows = {s.key: s for s in db.scalars(select(SystemSetting))}
    out = []
    for key, (default, desc, lo, hi) in DEFAULTS.items():
        row = rows.get(key)
        out.append({"key": key, "value": float(row.value) if row else default,
                    "default": default, "min": lo, "max": hi, "description": desc,
                    "updated_at": row.updated_at.isoformat() if row else None})
    return out


def update(db: Session, key: str, value: float) -> dict:
    if key not in DEFAULTS:
        raise KeyError(key)
    _, desc, lo, hi = DEFAULTS[key]
    if not lo <= value <= hi:
        raise ValueError(f"{key} must be between {lo} and {hi}.")
    row = db.get(SystemSetting, key)
    if row is None:
        row = SystemSetting(key=key, value=value, description=desc)
        db.add(row)
    else:
        row.value = value
    db.commit()
    return next(s for s in all_settings(db) if s["key"] == key)
