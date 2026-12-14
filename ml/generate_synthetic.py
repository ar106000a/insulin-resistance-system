"""
OFFLINE FALLBACK - simulated dataset generator.
Use ONLY if you cannot download the real Pima dataset (no internet etc.):
    python ml/generate_synthetic.py
    python ml/train_model.py

Generates 1200 SIMULATED patient records whose risk relationships follow
well-known metabolic risk factors (WHO / ADA guidance): higher BMI,
higher fasting glucose, older age and family history all raise risk.
The file is written in the same 9-column format as the Pima dataset so
train_model.py works unchanged.

IMPORTANT (viva honesty): if you use this, tell your supervisor the model
was trained on SIMULATED data for prototype validation, and that the
pipeline accepts a real dataset by replacing ml/data/pima_raw.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 1200

age = rng.integers(18, 80, N).astype(float)
bmi = np.clip(rng.normal(27, 6, N), 15, 55)
glucose = np.clip(rng.normal(105, 25, N), 60, 300)
pedigree = np.clip(rng.gamma(2.0, 0.25, N), 0.08, 2.5)
family = pedigree >= 0.5

# Latent metabolic risk -> insulin level (so HOMA-IR labels are meaningful)
risk = (0.03 * (age - 30) + 0.12 * (bmi - 22) + 0.05 * (glucose - 90)
        + 1.2 * family + rng.normal(0, 1.0, N))
insulin = np.clip(8 + 6 * np.exp(0.35 * risk), 3, 250)

df = pd.DataFrame({
    "pregnancies": rng.integers(0, 12, N),
    "glucose": glucose.round(0),
    "blood_pressure": np.clip(rng.normal(72, 12, N), 40, 120).round(0),
    "skin_thickness": np.clip(rng.normal(29, 10, N), 7, 60).round(0),
    "insulin": insulin.round(0),
    "bmi": bmi.round(1),
    "pedigree": pedigree.round(3),
    "age": age,
    "outcome": (glucose >= 126).astype(int),
})
dest = Path(__file__).resolve().parent / "data" / "pima_raw.csv"
dest.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(dest, header=False, index=False)
print(f"Wrote {N} SIMULATED records to {dest}")
print("Now run: python ml/train_model.py")
