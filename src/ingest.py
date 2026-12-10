"""Stream a FOCUS CSV (.csv or .csv.gz) into Arrow record batches with strict types."""
import pyarrow as pa
import pyarrow.csv as pacsv
from .focus_schema import TYPES, TS, MANDATORY, RENAMES


def column_types() -> dict:
    ct = {n: (pa.timestamp("us") if t == TS else t) for n, t in TYPES.items()}  # naive here; UTC applied in clean
    ct.update({"Id": pa.int64(), "ChargeClass": pa.string()})
    return ct


def open_stream(path: str, block_mb: int = 16) -> pacsv.CSVStreamingReader:
    reader = pacsv.open_csv(
        path,
        read_options=pacsv.ReadOptions(block_size=block_mb << 20),
        convert_options=pacsv.ConvertOptions(
            null_values=["NULL", "null", "NaN", ""],
            strings_can_be_null=True,
            column_types=column_types(),
        ),
    )
    missing = [c for c in MANDATORY if c not in reader.schema.names]
    if missing:
        raise ValueError(f"Input is missing mandatory FOCUS columns: {missing}")
    return reader
