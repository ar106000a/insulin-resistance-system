"""
Re-downloads the Pima Indians Diabetes Dataset (public mirror, no login).
Run from project root:  python ml/download_dataset.py
If your internet blocks GitHub, use the offline fallback instead:
    python ml/generate_synthetic.py
"""
import urllib.request
from pathlib import Path

URL = "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv"
DEST = Path(__file__).resolve().parent / "data" / "pima_raw.csv"

DEST.parent.mkdir(parents=True, exist_ok=True)
print(f"Downloading dataset from:\n  {URL}")
urllib.request.urlretrieve(URL, DEST)
n = sum(1 for _ in open(DEST))
print(f"Saved {n} records to {DEST}")
