"""Download the real, anonymized FOCUS 1.0 sample data (FinOps Foundation, CC BY 4.0).

Usage:  python -m scripts.download_data --size 100000
"""
import argparse, urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data/main/FOCUS-1.0/"
FILES = {1000: "focus_sample.csv", 10000: "focus_sample_10000.csv", 100000: "focus_sample_100000.csv.gz"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, choices=sorted(FILES), default=100000)
    a = ap.parse_args()
    name = FILES[a.size]
    dest = Path("data/raw") / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print(f"already have {dest}")
    else:
        print(f"downloading {BASE + name} ...")
        urllib.request.urlretrieve(BASE + name, dest)
        print(f"saved {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
