"""Safe, rule-based clean-up. Only fixes that cannot change meaning are applied."""
from collections import Counter
import pyarrow as pa
import pyarrow.compute as pc
from .focus_schema import (COLUMNS, TYPES, STRING_COLS, TS_COLS, ENUMS, ALIASES, RENAMES, OUT_SCHEMA)


def _changed(before, after) -> int:
    return pc.sum(pc.fill_null(pc.not_equal(before, after), False)).as_py() or 0


def canonicalize(col, allowed, aliases):
    """Case-insensitive match to the allowed spelling. Unknown values are left untouched."""
    lookup = {v.lower(): v for v in allowed}
    lookup.update(aliases)
    uniq = pc.unique(col).drop_null()
    if len(uniq) == 0:
        return col
    new_vals = pa.array([lookup.get(str(u).strip().lower(), u.as_py()) for u in uniq], pa.string())
    idx = pc.index_in(col, value_set=uniq)
    return pc.take(new_vals, idx)


def clean_table(raw: pa.Table):
    fixes = Counter()
    n = raw.num_rows
    cols = {}
    names = raw.column_names
    for out_name in ["x_SourceRowId"] + [c[0] for c in COLUMNS]:
        src = next((k for k, v in RENAMES.items() if v == out_name), out_name)
        if src in names:
            cols[out_name] = raw[src]
        else:
            t = pa.int64() if out_name == "x_SourceRowId" else TYPES[out_name]
            if pa.types.is_timestamp(t):
                t = pa.timestamp("us")  # zone is applied below
            cols[out_name] = pa.nulls(n, t)
            fixes[f"added_missing_column:{out_name}"] += n

    for c in STRING_COLS:
        before = cols[c]
        trimmed = pc.utf8_trim_whitespace(before)
        ws = _changed(before, trimmed)
        if ws:
            fixes["trimmed_whitespace"] += ws
        empty = pc.sum(pc.fill_null(pc.equal(trimmed, ""), False)).as_py() or 0
        if empty:
            fixes["empty_string_to_null"] += empty
            trimmed = pc.if_else(pc.equal(trimmed, ""), pa.scalar(None, pa.string()), trimmed)
        cols[c] = trimmed

    for c, allowed in ENUMS.items():
        fixed = canonicalize(cols[c], allowed, ALIASES.get(c, {}))
        k = _changed(cols[c], fixed)
        if k:
            fixes[f"standardized_spelling:{c}"] += k
        cols[c] = fixed

    for c in TS_COLS:  # source timestamps carry no zone; FOCUS says UTC
        if pa.types.is_timestamp(cols[c].type) and cols[c].type.tz is None:
            cols[c] = pc.assume_timezone(cols[c], "UTC")

    cols["x_QualityFlags"] = pa.nulls(n, pa.string())
    arrays = [cols[f.name] for f in OUT_SCHEMA]
    table = pa.Table.from_arrays(arrays, names=[f.name for f in OUT_SCHEMA])
    return table, fixes
