"""Anomaly detection on daily cloud spend (Week 4, Member 1).

For every service with enough history, an Isolation Forest scores each day's cost.
A day is flagged only if the model calls it an outlier AND the cost is clearly higher than
usual (a multiple of the service's median) AND not tiny. Flagged days can be sent to a webhook.

Usage:
  python -m src.anomaly                                    # detect and write the CSV
  python -m src.anomaly --inject-spike                     # add one labelled synthetic spike first
  python -m src.anomaly --inject-spike --webhook-url http://localhost:8000
"""
import argparse
import json
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]
PARQUET = ROOT / "data" / "parquet" / "focus_clean.parquet"
OUT_CSV = ROOT / "data" / "anomalies" / "anomaly_events.csv"
COLUMNS = ["anomaly_date", "service_name", "daily_cost", "anomaly_score", "is_anomaly", "is_injected"]


def load_daily_cost(parquet_path=PARQUET) -> pd.DataFrame:
    """Daily EffectiveCost per service (usage charges only, UTC days)."""
    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    path = str(parquet_path).replace("'", "''")
    df = con.execute(f"""
        select cast(ChargePeriodStart as date) as anomaly_date,
               ServiceName as service_name,
               sum(EffectiveCost)::double as daily_cost
        from read_parquet('{path}')
        where ChargeCategory = 'Usage' and ServiceName is not null
        group by 1, 2
        order by 2, 1""").df()
    df["is_injected"] = False
    return df


def inject_spike(df: pd.DataFrame, factor: float = 10.0, min_days: int = 10):
    """Multiply one day of a steady service by `factor` x its median. The row is labelled is_injected."""
    df = df.copy()
    stats = df.groupby("service_name")["daily_cost"].agg(["count", "median", "mean", "std"])
    stats = stats[(stats["count"] >= min_days) & (stats["median"] >= 1.0)].copy()
    stats["cv"] = stats["std"].fillna(0) / stats["mean"]
    service = stats.sort_values("cv").index[0]  # the steadiest service makes the clearest demo
    rows = df[df["service_name"] == service].sort_values("anomaly_date")
    idx = rows.index[len(rows) // 2]
    df.loc[idx, "daily_cost"] = stats.loc[service, "median"] * factor
    df.loc[idx, "is_injected"] = True
    return df, {"service_name": service, "anomaly_date": pd.Timestamp(df.loc[idx, "anomaly_date"]).date().isoformat(),
                "daily_cost": float(df.loc[idx, "daily_cost"])}


def detect(df: pd.DataFrame, min_days: int = 10, contamination: float = 0.05,
           ratio: float = 3.0, min_cost: float = 1.0) -> pd.DataFrame:
    """Score every service-day. Services with fewer than `min_days` days of data are skipped."""
    parts = []
    for _, group in df.groupby("service_name"):
        g = group.sort_values("anomaly_date").copy()
        if len(g) < min_days:
            continue
        x = g[["daily_cost"]]
        model = IsolationForest(n_estimators=200, contamination=contamination, random_state=42).fit(x)
        g["anomaly_score"] = -model.score_samples(x)  # higher = more unusual
        outlier = model.predict(x) == -1
        g["is_anomaly"] = outlier & (g["daily_cost"] > ratio * g["daily_cost"].median()) & (g["daily_cost"] >= min_cost)
        parts.append(g)
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.concat(parts, ignore_index=True)
    out["anomaly_date"] = out["anomaly_date"].astype(str)
    return out[COLUMNS]


def send_alerts(events: pd.DataFrame, url=None, max_alerts: int = 10) -> int:
    """POST one JSON alert per flagged day (largest scores first). Without a URL it only prints."""
    flagged = events[events["is_anomaly"]].sort_values("anomaly_score", ascending=False).head(max_alerts)
    for rec in flagged.to_dict("records"):
        payload = {"anomaly_date": rec["anomaly_date"], "service_name": rec["service_name"],
                   "daily_cost": round(float(rec["daily_cost"]), 4),
                   "anomaly_score": round(float(rec["anomaly_score"]), 4),
                   "is_injected": bool(rec["is_injected"])}
        if url:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=10).read()
        else:
            print("DRY RUN alert:", json.dumps(payload))
    return len(flagged)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parquet", default=str(PARQUET))
    ap.add_argument("--out", default=str(OUT_CSV))
    ap.add_argument("--inject-spike", action="store_true", help="add one labelled synthetic spike")
    ap.add_argument("--webhook-url", default=None)
    ap.add_argument("--max-alerts", type=int, default=10)
    ap.add_argument("--contamination", type=float, default=0.05)
    ap.add_argument("--ratio", type=float, default=3.0)
    ap.add_argument("--min-cost", type=float, default=1.0)
    a = ap.parse_args()

    df = load_daily_cost(a.parquet)
    if a.inject_spike:
        df, info = inject_spike(df)
        print("Injected synthetic spike:", info)
    events = detect(df, contamination=a.contamination, ratio=a.ratio, min_cost=a.min_cost)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    events.to_csv(a.out, index=False)
    print(f"{len(events)} service-days scored, {int(events['is_anomaly'].sum())} flagged -> {a.out}")
    sent = send_alerts(events, a.webhook_url, a.max_alerts)
    print(f"{sent} alert(s) {'sent' if a.webhook_url else 'printed (no webhook URL given)'}")


if __name__ == "__main__":
    main()