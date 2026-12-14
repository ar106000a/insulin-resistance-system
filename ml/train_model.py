"""
=============================================================================
 AI ENGINE - MODEL TRAINING SCRIPT  (SDD Section 3.2: AI Engine)
 Project: AI-Based Early Insulin Resistance Detection System
 Maps to: FR-RP-01 (Risk Prediction), UC-01
=============================================================================

WHAT THIS SCRIPT DOES (read this - it is your viva story!):
 1. Loads the real, public "Pima Indians Diabetes Dataset" (768 patients,
    originally from the US National Institute of Diabetes and Digestive
    and Kidney Diseases). File: ml/data/pima_raw.csv
 2. Derives an Insulin Resistance label for every patient using a
    HOMA-IR-style index (formula form from Matthews et al., 1985):
        IR index = (Glucose [mg/dL] x Insulin [uU/mL]) / 405
    Because this dataset records 2-HOUR POST-LOAD insulin (not fasting),
    universal fasting cutoffs (1.9 / 2.9) do not apply. Instead we use
    COHORT TERTILES - a standard epidemiological method for defining
    risk bands when no universal cutoff exists:
        index below 33rd percentile        -> LOW risk
        33rd to 67th percentile            -> MEDIUM risk
        above 67th percentile              -> HIGH risk
 3. Trains TWO scikit-learn classifiers on the 4 inputs defined in the SRS:
       Age, BMI, Blood Glucose, Family History
    (family history is derived from the dataset's Diabetes Pedigree
     Function >= 0.5, a standard proxy for genetic predisposition)
 4. Compares three classifiers with 5-fold stratified cross-validation,
    picks the best by macro-F1, evaluates it on a held-out 20% test split,
    and saves a VERSIONED artifact the backend registry picks up:
       ml/artifacts/models/<version>/model.joblib
       ml/artifacts/models/<version>/metrics.json

HONEST LIMITATION (say this in your viva - examiners love honesty):
 The Pima dataset records 2-hour serum insulin, so HOMA-IR here is a
 research proxy, not a clinical diagnosis. The system outputs "risk
 analysis", never a medical diagnosis (SRS Section 2.4 constraint).

HOW TO RUN (from the project root, with the backend venv active):
    python ml/train_model.py
Administrators can also retrain from the Admin console (POST /api/admin/models/retrain).
=============================================================================
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------- paths
ML_DIR = Path(__file__).resolve().parent
DATA_FILE = ML_DIR / "data" / "pima_raw.csv"
ARTIFACTS = ML_DIR / "artifacts"

COLUMNS = [
    "pregnancies", "glucose", "blood_pressure", "skin_thickness",
    "insulin", "bmi", "diabetes_pedigree", "age", "outcome",
]

LABEL_NAMES = ["Low", "Medium", "High"]
FEATURES = ["age", "bmi", "glucose", "family_history"]

# Cohort-tertile percentiles used to define the three risk bands
TERTILE_PERCENTILES = (100.0 / 3.0, 200.0 / 3.0)


def load_and_prepare() -> pd.DataFrame:
    if not DATA_FILE.exists():
        raise SystemExit(
            f"Dataset not found at {DATA_FILE}\n"
            "Run:  python ml/download_dataset.py\n"
            "Or (offline fallback):  python ml/generate_synthetic.py"
        )
    df = pd.read_csv(DATA_FILE, header=None, names=COLUMNS)
    print(f"Loaded dataset: {len(df)} patient records")

    # In this dataset a value of 0 means "missing" for these columns.
    for col in ["glucose", "insulin", "bmi"]:
        df[col] = df[col].replace(0, np.nan)
    before = len(df)
    df = df.dropna(subset=["glucose", "insulin", "bmi"])
    print(f"Removed {before - len(df)} records with missing glucose/insulin/BMI"
          f" -> {len(df)} usable records")

    # ---- Derive the insulin-resistance label ----
    # HOMA-IR-style index; bands set by cohort tertiles (see docstring).
    df["ir_index"] = df["glucose"] * df["insulin"] / 405.0
    cut_low, cut_high = np.percentile(df["ir_index"], TERTILE_PERCENTILES)
    print(f"Tertile cutoffs: Low < {cut_low:.2f} <= Medium < {cut_high:.2f}"
          f" <= High  (IR index units)")
    df["risk_label"] = np.select(
        [df["ir_index"] < cut_low, df["ir_index"] < cut_high],
        [0, 1],
        default=2,
    )

    # ---- Family history proxy from the pedigree function ----
    df["family_history"] = (df["diabetes_pedigree"] >= 0.5).astype(int)
    return df


def train(artifacts: Path = ARTIFACTS, verbose: bool = True) -> dict:
    """Train, evaluate and save a versioned model. Returns its metrics."""
    say = print if verbose else (lambda *a, **k: None)
    df = load_and_prepare()

    X = df[FEATURES].values
    y = df["risk_label"].values
    counts = {LABEL_NAMES[i]: int((y == i).sum()) for i in range(3)}
    say(f"Class distribution: {counts}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y)

    candidates = {
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
        ]),
        "RandomForest": RandomForestClassifier(
            n_estimators=300, max_depth=6, min_samples_leaf=3,
            class_weight="balanced", random_state=42),
        "GradientBoosting": GradientBoostingClassifier(
            n_estimators=150, max_depth=2, learning_rate=0.05, random_state=42),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results, best_name, best_cv = {}, None, -1.0
    for name, model in candidates.items():
        cv_scores = cross_val_score(model, X_train, y_train, cv=cv, scoring="f1_macro")
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        acc = accuracy_score(y_test, pred)
        f1 = f1_score(y_test, pred, average="macro")
        results[name] = {
            "cv_macro_f1_mean": round(float(cv_scores.mean()), 4),
            "cv_macro_f1_std": round(float(cv_scores.std()), 4),
            "accuracy": round(float(acc), 4),
            "macro_f1": round(float(f1), 4),
            "classification_report": classification_report(
                y_test, pred, target_names=LABEL_NAMES, output_dict=True, zero_division=0),
            "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
        }
        say(f"\n=== {name} ===")
        say(f"CV macro-F1 : {cv_scores.mean():.3f} +/- {cv_scores.std():.3f}")
        say(f"Test acc    : {acc:.3f}   Test macro-F1: {f1:.3f}")
        say(classification_report(y_test, pred, target_names=LABEL_NAMES, zero_division=0))
        if cv_scores.mean() > best_cv:
            best_name, best_cv = name, float(cv_scores.mean())

    best_model = candidates[best_name]
    say(f"Selected model (best cross-validated macro-F1): {best_name}")
    cut_low, cut_high = np.percentile(df["ir_index"], TERTILE_PERCENTILES)

    if hasattr(best_model, "feature_importances_"):
        importances = best_model.feature_importances_
    else:
        importances = np.abs(best_model.named_steps["clf"].coef_).mean(axis=0)
        importances = importances / importances.sum()
    importance_map = {f: round(float(v), 4) for f, v in zip(FEATURES, importances)}
    say(f"Feature importances: {importance_map}")

    version = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = artifacts / "models" / version
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": best_model, "feature_names": FEATURES, "label_names": LABEL_NAMES,
                 "version": version, "algorithm": best_name}, out_dir / "model.joblib")

    metrics = {
        "model_name": "IR-Risk-Classifier",
        "algorithm": best_name,
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "Pima Indians Diabetes Dataset (NIDDK), 768 records",
        "usable_records": int(len(df)),
        "label_method": ("IR index = glucose*insulin/405 (HOMA-IR form, "
                         "Matthews et al. 1985); risk bands = cohort "
                         "tertiles (33rd / 67th percentile)"),
        "risk_cutoffs": {"low_below": float(cut_low), "high_from": float(cut_high),
                         "method": "cohort tertiles"},
        "features": FEATURES,
        "class_distribution": counts,
        "feature_importances": importance_map,
        "candidates": results,
        "cv_macro_f1": round(best_cv, 4),
        "selected_accuracy": results[best_name]["accuracy"],
        "selected_macro_f1": results[best_name]["macro_f1"],
        "limitation": ("Pima insulin is 2-hour serum insulin; HOMA-IR is a "
                       "research proxy. Output is risk analysis, not a "
                       "clinical diagnosis."),
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    say(f"\nSaved: {out_dir}")
    say("The backend registers new models automatically on startup "
        "(or immediately when retrained from the Admin console).")
    return metrics


if __name__ == "__main__":
    train()
