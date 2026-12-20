"""Real-data FOCUS ingestion pipeline: read -> clean -> validate -> split good/quarantine -> report.

Usage:
  python -m src.pipeline --input data/raw/focus_sample_100000.csv.gz
  python -m src.pipeline --input data/raw/focus_sample_100000.csv.gz --lenient
"""
import argparse, json, time
from collections import Counter
from pathlib import Path
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from .focus_schema import OUT_SCHEMA, QUARANTINE_SCHEMA
from .ingest import open_stream
from .clean import clean_table
from .rules import build_rules


def _join(parts):
    if not parts:
        return pa.nulls(0, pa.string())
    parts = [p.combine_chunks() if isinstance(p, pa.ChunkedArray) else p for p in parts]  # join needs plain Arrays
    # 'skip' mishandles all-null rows in some pyarrow versions, so replace nulls with "" and tidy the separators
    joined = pc.binary_join_element_wise(*parts, ";", null_handling="replace", null_replacement="")
    joined = pc.utf8_trim(pc.replace_substring_regex(joined, ";{2,}", ";"), ";")
    return pc.if_else(pc.equal(joined, ""), pa.scalar(None, pa.string()), joined)


def validate_table(t: pa.Table, rules, strict_schema=False):
    """Validate FOCUS schema and separate invalid billing records."""

    if strict_schema:
        if not t.schema.equals(
            OUT_SCHEMA,
            check_metadata=False
        ):
            raise ValueError(
                "Invalid FOCUS Arrow schema: "
                "expected OUT_SCHEMA"
            )
        err_parts, warn_parts, counts = [], [], {}
    err_parts, warn_parts, counts = [], [], {}
    null_s = pa.scalar(None, pa.string())
    for r in rules:
        mask = r.fn(t)
        counts[r.id] = pc.sum(mask).as_py() or 0
        part = pc.if_else(mask, pa.scalar(r.id), null_s)
        (err_parts if r.severity == "ERROR" else warn_parts).append(part)
    errors = _join(err_parts)
    warns = _join(warn_parts)
    idx = t.schema.get_field_index("x_QualityFlags")
    t = t.set_column(idx, "x_QualityFlags", warns)
    bad = pc.is_valid(errors)
    kept = t.filter(pc.invert(bad))
    quarantined = t.filter(bad).append_column("x_RejectReasons", errors.filter(bad))
    return kept, quarantined, counts


def run(input_path, out_dir="data/focus", report_dir="reports", lenient=False, block_mb=16):
    t0 = time.time()
    out_dir, report_dir = Path(out_dir), Path(report_dir)
    out_dir.mkdir(parents=True, exist_ok=True); report_dir.mkdir(parents=True, exist_ok=True)
    good_path, bad_path = out_dir / "focus_clean.parquet", out_dir / "focus_quarantine.parquet"
    rules = build_rules(lenient)
    stats = dict(rows_in=0, rows_kept=0, rows_quarantined=0)
    fixes, rule_counts = Counter(), Counter()
    reject_by_provider = Counter()
    cost_kept = Counter(); cost_bad = Counter()

    reader = open_stream(str(input_path), block_mb)
    with pq.ParquetWriter(good_path, OUT_SCHEMA, compression="zstd") as good, \
         pq.ParquetWriter(bad_path, QUARANTINE_SCHEMA, compression="zstd") as bad:
        for batch in reader:
            raw = pa.Table.from_batches([batch])
            cleaned, f = clean_table(raw)
            kept, quar, counts = validate_table(cleaned, rules)
            fixes.update(f); rule_counts.update(counts)
            stats["rows_in"] += raw.num_rows
            stats["rows_kept"] += kept.num_rows
            stats["rows_quarantined"] += quar.num_rows
            good.write_table(kept)
            if quar.num_rows:
                bad.write_table(quar)
                df = quar.select(["ProviderName", "x_RejectReasons"]).to_pandas()
                reject_by_provider.update(map(tuple, df.fillna("(null)").itertuples(index=False, name=None)))
            for tbl, bucket in ((kept, cost_kept), (quar, cost_bad)):
                if tbl.num_rows:
                    g = tbl.group_by("ProviderName").aggregate([("EffectiveCost", "sum")]).to_pylist()
                    for row in g:
                        bucket[row["ProviderName"] or "(null)"] += float(row["EffectiveCost_sum"] or 0)

    stats.update(seconds=round(time.time() - t0, 2), lenient=lenient, input=str(input_path))
    report = {
        "summary": stats,
        "auto_fixes": dict(fixes),
        "rule_violations": {r.id: {"severity": r.severity, "description": r.description, "rows": rule_counts[r.id]}
                            for r in rules if rule_counts[r.id]},
        "quarantined_by_provider_and_reason": [
            {"provider": p, "reasons": rs, "rows": n} for (p, rs), n in reject_by_provider.most_common()],
        "effective_cost_kept_by_provider": {k: round(v, 2) for k, v in cost_kept.items()},
        "effective_cost_quarantined_by_provider": {k: round(v, 2) for k, v in cost_bad.items()},
    }
    (report_dir / "quality_report.json").write_text(json.dumps(report, indent=2))
    (report_dir / "quality_report.md").write_text(to_markdown(report))
    return report


def to_markdown(r) -> str:
    s = r["summary"]
    pct = 100 * s["rows_quarantined"] / max(s["rows_in"], 1)
    L = ["# FOCUS Data Quality Report", "",
         f"- Input: `{s['input']}`", f"- Mode: {'lenient' if s['lenient'] else 'strict'}",
         f"- Rows read: **{s['rows_in']:,}**", f"- Rows kept (clean): **{s['rows_kept']:,}**",
         f"- Rows quarantined: **{s['rows_quarantined']:,}** ({pct:.2f}%)", f"- Time: {s['seconds']}s", "",
         "## Automatic fixes applied", ""]
    L += [f"- `{k}`: {v:,} values" for k, v in sorted(r["auto_fixes"].items())] or ["- none"]
    L += ["", "## Rule violations", "", "| Rule | Severity | Rows | Meaning |", "|---|---|---|---|"]
    L += [f"| `{k}` | {v['severity']} | {v['rows']:,} | {v['description']} |" for k, v in r["rule_violations"].items()]
    L += ["", "## Quarantined rows by provider", "", "| Provider | Reasons | Rows |", "|---|---|---|"]
    L += [f"| {x['provider']} | `{x['reasons']}` | {x['rows']:,} |" for x in r["quarantined_by_provider_and_reason"]]
    L += ["", "## EffectiveCost by provider (kept vs quarantined)", "", "| Provider | Kept | Quarantined |", "|---|---|---|"]
    for p in sorted(set(r["effective_cost_kept_by_provider"]) | set(r["effective_cost_quarantined_by_provider"])):
        L.append(f"| {p} | {r['effective_cost_kept_by_provider'].get(p, 0):,.2f} | "
                 f"{r['effective_cost_quarantined_by_provider'].get(p, 0):,.2f} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data/raw/focus_sample_100000.csv.gz")
    ap.add_argument("--out-dir", default="data/focus")
    ap.add_argument("--report-dir", default="reports")
    ap.add_argument("--lenient", action="store_true",
                    help="keep rows with empty mandatory fields (flag them instead of quarantining)")
    a = ap.parse_args()
    rep = run(a.input, a.out_dir, a.report_dir, a.lenient)
    s = rep["summary"]
    print(f"read {s['rows_in']:,} | kept {s['rows_kept']:,} | quarantined {s['rows_quarantined']:,} | {s['seconds']}s")
    print("report -> reports/quality_report.md")
