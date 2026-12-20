"""Validation rules for FinOpsFlow FOCUS 1.0.

ERROR rows are quarantined.
WARN rows are retained with quality flags.
"""

from typing import Callable, NamedTuple

import pyarrow as pa
import pyarrow.compute as pc
import pycountry

from .focus_schema import MANDATORY, ENUMS


# ISO 4217 currency codes
ISO_CURRENCIES = pa.array(
    sorted({
        currency.alpha_3
        for currency in pycountry.currencies
    }),
    type=pa.string()
)


class Rule(NamedTuple):
    id: str
    severity: str
    description: str
    fn: Callable


# Shared validation helpers

def _f(mask):
    return pc.fill_null(mask, False)


def _usage(t):
    return _f(
        pc.equal(t["ChargeCategory"], "Usage")
    )


def _purchase(t):
    return _f(
        pc.equal(t["ChargeCategory"], "Purchase")
    )


def _not_correction(t):
    return pc.invert(
        _f(pc.equal(t["ChargeClass"], "Correction"))
    )


def _normal_usage(t):
    return pc.and_(
        _usage(t),
        _not_correction(t)
    )


def _normal_priced_charge(t):
    return pc.and_(
        pc.or_(
            _usage(t),
            _purchase(t)
        ),
        _not_correction(t)
    )


# Standard validation rules

def build_rules(
    lenient: bool = False,
    strict_focus: bool = False
) -> list:

    if lenient and strict_focus:
        raise ValueError(
            "Strict FOCUS mode cannot be combined with lenient mode"
        )

    rules = []

    null_sev = "WARN" if lenient else "ERROR"

    # Mandatory column validation
    for col in MANDATORY:
        rules.append(
            Rule(
                f"null:{col}",
                null_sev,
                f"mandatory column {col} is empty",
                lambda t, c=col: pc.is_null(t[c])
            )
        )

    # Allowed enumeration values
    for col, allowed in ENUMS.items():

        sev = (
            "ERROR"
            if strict_focus or col in MANDATORY
            else "WARN"
        )

        vs = pa.array(allowed, pa.string())

        rules.append(
            Rule(
                f"enum:{col}",
                sev,
                f"{col} not in the allowed FOCUS values",
                lambda t, c=col, v=vs: _f(
                    pc.and_(
                        pc.is_valid(t[c]),
                        pc.invert(
                            pc.is_in(t[c], value_set=v)
                        )
                    )
                )
            )
        )

    rules += [

        # Charge period validation
        Rule(
            "period:charge_end_before_start",
            "ERROR",
            "ChargePeriodEnd <= ChargePeriodStart",
            lambda t: _f(
                pc.less_equal(
                    t["ChargePeriodEnd"],
                    t["ChargePeriodStart"]
                )
            )
        ),

        # Billing period validation
        Rule(
            "period:billing_end_before_start",
            "ERROR",
            "BillingPeriodEnd <= BillingPeriodStart",
            lambda t: _f(
                pc.less_equal(
                    t["BillingPeriodEnd"],
                    t["BillingPeriodStart"]
                )
            )
        ),

        # ISO currency validation
        Rule(
            "format:currency_not_iso",
            "ERROR",
            "BillingCurrency is not a valid ISO 4217 code",
            lambda t: _f(
                pc.and_(
                    pc.is_valid(t["BillingCurrency"]),
                    pc.invert(
                        pc.is_in(
                            t["BillingCurrency"],
                            value_set=ISO_CURRENCIES
                        )
                    )
                )
            )
        ),

        # Commitment category consistency
        Rule(
            "consistency:commitment_without_category",
            "WARN",
            "CommitmentDiscountId set but category empty",
            lambda t: _f(
                pc.and_(
                    pc.is_valid(t["CommitmentDiscountId"]),
                    pc.is_null(t["CommitmentDiscountCategory"])
                )
            )
        ),

        # Negative usage cost warning
        Rule(
            "consistency:negative_usage_cost",
            "WARN",
            "Usage charge with negative EffectiveCost",
            lambda t: _f(
                pc.and_(
                    pc.equal(t["ChargeCategory"], "Usage"),
                    pc.less(
                        pc.cast(
                            t["EffectiveCost"],
                            pa.float64()
                        ),
                        0.0
                    )
                )
            )
        ),

        # Charge outside billing period warning
        Rule(
            "consistency:charge_outside_billing_period",
            "WARN",
            "Charge period lies outside the billing period",
            lambda t: _f(
                pc.or_(
                    pc.less(
                        t["ChargePeriodStart"],
                        t["BillingPeriodStart"]
                    ),
                    pc.greater(
                        t["ChargePeriodEnd"],
                        t["BillingPeriodEnd"]
                    )
                )
            )
        ),
    ]

    # Enable additional rules in strict FOCUS mode
    if strict_focus:
        rules.extend(build_strict_focus_rules())

    return rules


# Additional strict FOCUS validation rules

def build_strict_focus_rules():
    """Conditional FOCUS 1.0 validation rules."""

    rules = []

    # Consumption validation
    for col in ["ConsumedQuantity", "ConsumedUnit"]:

        rules.append(
            Rule(
                f"strict:usage_missing_{col}",
                "ERROR",
                f"Normal usage requires {col}",
                lambda t, c=col: pc.and_(
                    _normal_usage(t),
                    pc.is_null(t[c])
                )
            )
        )

        rules.append(
            Rule(
                f"strict:nonusage_has_{col}",
                "ERROR",
                f"Non-usage charges must not contain {col}",
                lambda t, c=col: pc.and_(
                    pc.and_(
                        pc.is_valid(t["ChargeCategory"]),
                        pc.invert(_usage(t))
                    ),
                    pc.is_valid(t[c])
                )
            )
        )

    # Pricing validation
    for col in ["PricingQuantity", "PricingUnit"]:

        rules.append(
            Rule(
                f"strict:pricing_missing_{col}",
                "ERROR",
                f"Normal usage and purchase require {col}",
                lambda t, c=col: pc.and_(
                    _normal_priced_charge(t),
                    pc.is_null(t[c])
                )
            )
        )

        rules.append(
            Rule(
                f"strict:tax_has_{col}",
                "ERROR",
                f"Tax charges must not contain {col}",
                lambda t, c=col: pc.and_(
                    _f(
                        pc.equal(t["ChargeCategory"], "Tax")
                    ),
                    pc.is_valid(t[c])
                )
            )
        )

    # Commitment ID, category and type validation
    for col in [
        "CommitmentDiscountCategory",
        "CommitmentDiscountType"
    ]:

        rules.append(
            Rule(
                f"strict:commitment_missing_{col}",
                "ERROR",
                f"Commitment ID requires {col}",
                lambda t, c=col: pc.and_(
                    pc.is_valid(t["CommitmentDiscountId"]),
                    pc.is_null(t[c])
                )
            )
        )

    # Commitment fields without an ID
    for col in [
        "CommitmentDiscountCategory",
        "CommitmentDiscountType",
        "CommitmentDiscountStatus"
    ]:

        rules.append(
            Rule(
                f"strict:commitment_without_id_{col}",
                "ERROR",
                f"{col} requires a commitment ID",
                lambda t, c=col: pc.and_(
                    pc.is_null(t["CommitmentDiscountId"]),
                    pc.is_valid(t[c])
                )
            )
        )

    # Commitment usage status validation
    rules.append(
        Rule(
            "strict:commitment_usage_missing_status",
            "ERROR",
            "Commitment usage requires a discount status",
            lambda t: pc.and_(
                pc.and_(
                    _usage(t),
                    pc.is_valid(t["CommitmentDiscountId"])
                ),
                pc.is_null(t["CommitmentDiscountStatus"])
            )
        )
    )

    return rules