"""Validation rules. A rule returns a boolean mask: True = the row violates the rule.

ERROR rows are quarantined. WARN rows are kept and tagged in x_QualityFlags.
"""
from typing import Callable, NamedTuple
import pyarrow as pa
import pyarrow.compute as pc
import pycountry
from .focus_schema import MANDATORY, ENUMS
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


def _f(mask):
    return pc.fill_null(mask, False)


def build_rules(lenient: bool = False) -> list:
    rules = []
    null_sev = "WARN" if lenient else "ERROR"
    for col in MANDATORY:
        rules.append(Rule(f"null:{col}", null_sev, f"mandatory column {col} is empty",
                          lambda t, c=col: pc.is_null(t[c])))
    for col, allowed in ENUMS.items():
        sev = "ERROR" if col in MANDATORY else "WARN"
        vs = pa.array(allowed, pa.string())
        rules.append(Rule(f"enum:{col}", sev, f"{col} not in the allowed FOCUS values",
                          lambda t, c=col, v=vs: _f(pc.and_(pc.is_valid(t[c]), pc.invert(pc.is_in(t[c], value_set=v))))))
    rules += [
        Rule("period:charge_end_before_start", "ERROR", "ChargePeriodEnd <= ChargePeriodStart",
             lambda t: _f(pc.less_equal(t["ChargePeriodEnd"], t["ChargePeriodStart"]))),
        Rule("period:billing_end_before_start", "ERROR", "BillingPeriodEnd <= BillingPeriodStart",
             lambda t: _f(pc.less_equal(t["BillingPeriodEnd"], t["BillingPeriodStart"]))),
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
        Rule("consistency:commitment_without_category", "WARN",
             "CommitmentDiscountId set but CommitmentDiscountCategory empty",
             lambda t: _f(pc.and_(pc.is_valid(t["CommitmentDiscountId"]), pc.is_null(t["CommitmentDiscountCategory"])))),
        Rule("consistency:negative_usage_cost", "WARN", "Usage charge with negative EffectiveCost",
             lambda t: _f(pc.and_(pc.equal(t["ChargeCategory"], "Usage"),
                                  pc.less(pc.cast(t["EffectiveCost"], pa.float64()), 0.0)))),
        Rule("consistency:charge_outside_billing_period", "WARN", "Charge period lies outside the billing period",
             lambda t: _f(pc.or_(pc.less(t["ChargePeriodStart"], t["BillingPeriodStart"]),
                                 pc.greater(t["ChargePeriodEnd"], t["BillingPeriodEnd"])))),
    ]
    return rules
