"""
Business-rule checks on an extracted invoice: the guardrail.

Structured output guarantees the SHAPE of the answer, not its TRUTH.
These rules catch answers that are well-formed but wrong or incomplete,
so a bad invoice goes to a human instead of straight into payment.

They catch inconsistencies (sums that don't add up, missing fields).
They can't catch a wrong value that is internally consistent, such as a
misspelt supplier name. Only the eval set (comparison with known answers) does that.
"""
import re
from dataclasses import dataclass

from .schema import Invoice

TOLERANCE = 0.02  # allow 2 cents of rounding difference
MAX_VAT_RATE = 0.23  # Irish standard rate; no line can be taxed higher
REQUIRED = ["supplier_name", "supplier_vat_number", "invoice_number", "invoice_date", "total"]
IE_VAT_PATTERN = re.compile(r"^IE\d{7}[A-Z]{1,2}$")


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def validate(inv: Invoice) -> list[Check]:
    checks = []

    missing = [f for f in REQUIRED if getattr(inv, f) in (None, "")]
    checks.append(Check("required_fields", not missing,
                        f"missing: {', '.join(missing)}" if missing else "all present"))

    if inv.supplier_vat_number:
        ok = bool(IE_VAT_PATTERN.match(inv.supplier_vat_number.replace(" ", "")))
        checks.append(Check("vat_number_format", ok, inv.supplier_vat_number))

    if inv.line_items and inv.subtotal is not None:
        line_sum = round(sum(li.line_total for li in inv.line_items), 2)
        checks.append(Check("lines_sum_to_subtotal", abs(line_sum - inv.subtotal) <= TOLERANCE,
                            f"lines {line_sum:.2f} vs subtotal {inv.subtotal:.2f}"))

    for i, li in enumerate(inv.line_items, start=1):
        if abs(li.quantity * li.unit_price - li.line_total) > TOLERANCE:
            checks.append(Check(f"line_{i}_maths", False,
                                f"{li.quantity} x {li.unit_price} != {li.line_total}"))

    if None not in (inv.subtotal, inv.vat_amount, inv.total):
        expected = round(inv.subtotal + inv.vat_amount, 2)
        checks.append(Check("subtotal_plus_vat_equals_total", abs(expected - inv.total) <= TOLERANCE,
                            f"{inv.subtotal:.2f} + {inv.vat_amount:.2f} = {expected:.2f}, printed {inv.total:.2f}"))
        ok = 0 <= inv.vat_amount <= inv.subtotal * MAX_VAT_RATE + TOLERANCE
        checks.append(Check("vat_amount_plausible", ok, f"VAT {inv.vat_amount:.2f} on {inv.subtotal:.2f}"))

    return checks


def passed(checks: list[Check]) -> bool:
    return all(c.passed for c in checks)
