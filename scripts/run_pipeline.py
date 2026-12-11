"""Run the whole FinOps pipeline: cleaned data -> Parquet -> DuckDB -> tables/views -> SQL analysis -> performance.

Usage: python -m scripts.run_pipeline [--from-raw] [--runs 20]
  --from-raw  also re-run Module 1 (raw CSV.GZ -> clean/quarantine Parquet) first.
"""
import argparse, subprocess, sys, time

STEPS = ["scripts.convert_to_parquet", "scripts.create_database", "scripts.load_parquet", "scripts.create_tables",
         "scripts.cost_analysis", "scripts.performance_test"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--from-raw", action="store_true"); ap.add_argument("--runs", default="20")
    a = ap.parse_args()
    steps = (["src.pipeline"] if a.from_raw else []) + STEPS
    for m in steps:
        print(f"\n######## {m} ########", flush=True); t = time.time()
        cmd = [sys.executable, "-m", m] + (["--runs", a.runs] if m.endswith("performance_test") else [])
        if subprocess.run(cmd).returncode:
            sys.exit(f"FAILED at {m}")
        print(f"[{m} done in {time.time()-t:.1f}s]")
    print("\nPipeline completed successfully.")
