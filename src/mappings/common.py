"""Shared helpers for AWS and Azure mappings to FOCUS 1.0."""

import re
import numpy as np
import pandas as pd
import pyarrow as pa

from ..focus_schema import OUT_SCHEMA, TS, TYPES


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


class Cols:
    """Tolerant access to raw billing DataFrame columns."""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.index = {}

        for col in df.columns:
            self.index.setdefault(norm(col), col)

    def has(self, *names) -> bool:
        return any(norm(n) in self.index for n in names)

    def require(self, provider: str, *names):
        missing = [n for n in names if not self.has(n)]

        if missing:
            raise ValueError(
                f"{provider} input is missing required columns: "
                f"{missing}"
            )

    def _empty(self):
        return pd.Series(
            pd.NA,
            index=self.df.index,
            dtype="string"
        )

    def text(self, *names) -> pd.Series:
        """Return trimmed text; empty strings become null."""

        for n in names:
            col = self.index.get(norm(n))

            if col is not None:
                s = self.df[col].astype("string").str.strip()
                return s.mask(s == "")

        return self._empty()

    def num(self, *names) -> pd.Series:
        """Convert numeric values; invalid values become NaN."""

        s = self.text(*names)

        return pd.to_numeric(
            s,
            errors="coerce"
        ).astype("float64")

    def time(self, *names) -> pd.Series:
        """Parse ISO timestamps and normalize them to UTC."""

        return pd.to_datetime(
            self.text(*names),
            format="ISO8601",
            utc=True,
            errors="coerce"
        )


def isin(series: pd.Series, *values) -> np.ndarray:
    return series.isin(list(values)).to_numpy(dtype=bool)


def lookup(series: pd.Series, mapping: dict, default=None):
    out = series.map(mapping)
    out = out.astype("string")

    return out.fillna(default) if default is not None else out


def finalize(cols: dict, n: int, index) -> pa.Table:
    """Convert mapped columns into the project's Arrow schema."""

    arrays = []

    for field in OUT_SCHEMA:
        v = cols.get(field.name)

        if field.name == "x_SourceRowId":
            v = np.arange(1, n + 1, dtype="int64")

        if v is None:
            arrays.append(pa.nulls(n, field.type))
            continue

        if isinstance(v, pd.Series):
            s = v
        else:
            s = pd.Series(np.asarray(v), index=index)

        if pa.types.is_decimal(field.type):
            arr = pa.Array.from_pandas(
                s.astype("float64").round(field.type.scale),
                type=pa.float64()
            ).cast(field.type, safe=False)

        elif field.type == TS:
            arr = pa.Array.from_pandas(
                s.dt.floor("us"),
                type=pa.timestamp("us", tz="UTC")
            )

        elif pa.types.is_string(field.type):
            arr = pa.array(
                s.astype("string")
                .astype(object)
                .where(s.notna(), None)
                .tolist(),
                type=pa.string()
            )

        else:
            arr = pa.Array.from_pandas(
                s,
                type=field.type
            )

        arrays.append(arr)

    return pa.Table.from_arrays(
        arrays,
        schema=OUT_SCHEMA
    )