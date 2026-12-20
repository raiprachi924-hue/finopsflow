"""Normalize existing FOCUS billing input."""

from decimal import Decimal, InvalidOperation, localcontext

import pandas as pd
import numpy as np
import pyarrow as pa

from .focus_schema import (
    OUT_SCHEMA,
    MANDATORY,
    TS
)

from .mappings.common import Cols


def parse_decimal(value, field_type):
    """Convert valid monetary and quantity values to Decimal."""

    if pd.isna(value):
        return None

    try:

        number = Decimal(str(value).strip())

        if not number.is_finite():
            return None

        with localcontext() as ctx:

            ctx.prec = 80

            limit = Decimal(10) ** (
                field_type.precision - field_type.scale
            )

            if abs(number) >= limit:
                return None

            quantum = Decimal(1).scaleb(
                -field_type.scale
            )

            converted = number.quantize(quantum)

            if converted != number:
                return None

            return converted

    except (InvalidOperation, ValueError):

        return None


def map_focus(raw: pd.DataFrame) -> pa.Table:
    """Convert existing FOCUS records into the Arrow schema."""

    columns = Cols(raw)

    columns.require(
        "FOCUS",
        *MANDATORY
    )

    n = len(raw)

    arrays = []

    for field in OUT_SCHEMA:

        name = field.name

        if name == "x_SourceRowId":

            arr = pa.array(
                np.arange(1, n + 1),
                type=pa.int64()
            )

        elif name == "x_QualityFlags":

            arr = pa.nulls(
                n,
                pa.string()
            )

        elif pa.types.is_decimal(field.type):

            values = [
                parse_decimal(value, field.type)
                for value in columns.text(name)
            ]

            arr = pa.array(
                values,
                type=field.type
            )

        elif field.type == TS:

            parsed = columns.time(name)

            arr = pa.Array.from_pandas(
                parsed.dt.floor("us"),
                type=TS
            )

        elif pa.types.is_string(field.type):

            values = columns.text(name)

            if name == "BillingCurrency":
                values = values.str.upper()

            arr = pa.array(
                [
                    None if pd.isna(value) else str(value)
                    for value in values
                ],
                type=pa.string()
            )

        else:

            arr = pa.nulls(
                n,
                field.type
            )

        arrays.append(arr)

    return pa.Table.from_arrays(
        arrays,
        schema=OUT_SCHEMA
    )