"""Deterministic math-invariant audit engine for receipt verification.

Validates line-item multiplication, subtotal summation, grand-total balance, and
visual confidence flags without calling any model so arithmetic checks remain exact.
"""

from __future__ import annotations

from backend.config import PRICE_ROUNDING_TOLERANCE, ROUNDING_HALF_UP_BIAS
from backend.schemas import AuditIssue, MathAuditReport, ParsedReceipt, ReceiptItem

# Visually confusable digit pairs commonly observed on blurred thermal receipts
OCR_CONFUSABLE_DIGITS: dict[str, tuple[str, ...]] = {
    "0": ("8", "6", "9"),
    "8": ("0", "3", "6", "9"),
    "3": ("8", "5", "2"),
    "5": ("6", "8", "3"),
    "6": ("5", "8", "0"),
    "1": ("7", "4"),
    "7": ("1", "2"),
    "4": ("9", "1"),
    "9": ("4", "8", "0"),
    "2": ("7", "3"),
}
MAX_DISCREPANCY_HINTS = 4


def suggest_discrepancy_hints(
    items: list[ReceiptItem],
    delta: float,
) -> list[str]:
    """Identify single-digit OCR confusions on line items that exactly explain a math gap.

    Args:
        items: Extracted receipt line items.
        delta: Observed sum minus reported target (negative means items sum is too low).

    Returns:
        Up to MAX_DISCREPANCY_HINTS human-readable suggestions pointing to suspect rows.
    """
    if abs(delta) <= PRICE_ROUNDING_TOLERANCE:
        return []

    needed_change = round_currency(-delta)
    hints: list[str] = []

    for item in items:
        target_price = round_currency(item.line_total + needed_change)
        if target_price <= 0:
            continue

        orig_str = f"{item.line_total:.2f}"
        cand_str = f"{target_price:.2f}"
        if len(orig_str) != len(cand_str):
            continue

        diffs = [(a, b) for a, b in zip(orig_str, cand_str) if a != b]
        if len(diffs) != 1:
            continue

        old_ch, new_ch = diffs[0]
        if new_ch in OCR_CONFUSABLE_DIGITS.get(old_ch, ()):
            hints.append(
                f"Check '{item.name}': single-digit {old_ch}->{new_ch} confusion "
                f"({orig_str} -> {cand_str}) would exactly resolve the {delta:+.2f} gap."
            )
            if len(hints) >= MAX_DISCREPANCY_HINTS:
                break

    return hints


def round_currency(value: float) -> float:
    """Round a monetary value to two decimal places with positive tie-breaking bias.

    Args:
        value: Raw floating-point currency amount.

    Returns:
        Amount rounded to two decimal places.
    """
    return round(float(value) + ROUNDING_HALF_UP_BIAS, 2)


def _audit_line_item(item: ReceiptItem) -> tuple[list[AuditIssue], bool]:
    """Validate visual confidence, non-negativity, and qty * unit_price for one item.

    Args:
        item: Parsed receipt line item.

    Returns:
        Tuple of (list of discovered AuditIssue objects, True if confidence is low).
    """
    issues: list[AuditIssue] = []
    is_low_conf = item.confidence == "low"

    if is_low_conf:
        note = item.visual_note or "blurry or obscured text"
        issues.append(
            AuditIssue(
                code="LOW_VISUAL_CONFIDENCE",
                severity="warning",
                field=f"item:{item.id}",
                message=f"Low visual confidence on '{item.name}' ({note}).",
            )
        )

    if item.line_total < 0:
        issues.append(
            AuditIssue(
                code="NEGATIVE_LINE_PRICE",
                severity="error",
                field=f"item:{item.id}",
                message=f"Item '{item.name}' has a negative price ({item.line_total:.2f}).",
            )
        )

    if item.unit_price is None or item.quantity <= 0:
        return issues, is_low_conf

    # Verify qty * unit_price matches the printed extended line total
    expected_line = round_currency(item.quantity * item.unit_price)
    delta = round_currency(item.line_total - expected_line)
    if abs(delta) > PRICE_ROUNDING_TOLERANCE:
        issues.append(
            AuditIssue(
                code="LINE_MULTIPLICATION_MISMATCH",
                severity="error",
                field=f"item:{item.id}",
                message=(
                    f"Item '{item.name}': qty ({item.quantity:g}) x unit_price "
                    f"({item.unit_price:.2f}) = {expected_line:.2f}, "
                    f"but line_total is {item.line_total:.2f} (diff {delta:+.2f})."
                ),
                expected_value=expected_line,
                observed_value=round_currency(item.line_total),
                delta=delta,
            )
        )

    return issues, is_low_conf


def audit_receipt(receipt: ParsedReceipt) -> MathAuditReport:
    """Verify line-item math, subtotal consistency, grand total, and visual quality.

    Args:
        receipt: Structured receipt parsed from VisionPsy2-850M or edited by a user.

    Returns:
        MathAuditReport summarizing discrepancies, deltas, and pass/fail status.
    """
    issues: list[AuditIssue] = []
    low_conf_ids: list[str] = []

    if not receipt.items:
        issues.append(
            AuditIssue(
                code="NO_ITEMS_EXTRACTED",
                severity="error",
                field="items",
                message="No line items were extracted from the receipt.",
            )
        )

    items_sum_raw = 0.0
    for item in receipt.items:
        items_sum_raw += item.line_total
        item_issues, is_low_conf = _audit_line_item(item)
        issues.extend(item_issues)
        if is_low_conf:
            low_conf_ids.append(item.id)

    items_sum = round_currency(items_sum_raw)

    # Check whether the sum of extracted items reconciles with the printed subtotal
    subtotal_delta = 0.0
    if receipt.subtotal is not None:
        subtotal_delta = round_currency(items_sum - receipt.subtotal)
        if abs(subtotal_delta) > PRICE_ROUNDING_TOLERANCE:
            issues.append(
                AuditIssue(
                    code="SUBTOTAL_MISMATCH",
                    severity="error",
                    field="subtotal",
                    message=(
                        f"Sum of extracted items ({items_sum:.2f}) does not match reported "
                        f"subtotal ({receipt.subtotal:.2f}); discrepancy is {subtotal_delta:+.2f}."
                    ),
                    expected_value=round_currency(receipt.subtotal),
                    observed_value=items_sum,
                    delta=subtotal_delta,
                )
            )

    # Compute grand total strictly from item sum plus extras minus positive discount magnitude
    computed_grand_total = round_currency(
        items_sum
        + receipt.tax
        + receipt.service_charge
        + receipt.tip
        - abs(receipt.discount)
    )

    total_delta = 0.0
    if receipt.total is None:
        issues.append(
            AuditIssue(
                code="MISSING_GRAND_TOTAL",
                severity="error",
                field="total",
                message="Grand total could not be read from the receipt.",
            )
        )
    else:
        total_delta = round_currency(computed_grand_total - receipt.total)
        if abs(total_delta) > PRICE_ROUNDING_TOLERANCE:
            issues.append(
                AuditIssue(
                    code="GRAND_TOTAL_MISMATCH",
                    severity="error",
                    field="total",
                    message=(
                        f"Computed grand total ({computed_grand_total:.2f}) != reported total "
                        f"({receipt.total:.2f}); discrepancy is {total_delta:+.2f}."
                    ),
                    expected_value=round_currency(receipt.total),
                    observed_value=computed_grand_total,
                    delta=total_delta,
                )
            )

    if receipt.image_quality == "blurry_or_damaged":
        issues.append(
            AuditIssue(
                code="BLURRY_OR_DAMAGED_IMAGE",
                severity="warning",
                field="image_quality",
                message="VisionPsy2 flagged this receipt as blurry, faded, or partially obscured.",
            )
        )

    has_hard_error = any(issue.severity == "error" for issue in issues)
    reported_sub = round_currency(receipt.subtotal) if receipt.subtotal is not None else None
    reported_tot = round_currency(receipt.total) if receipt.total is not None else None

    # Use subtotal discrepancy first (or grand-total gap when subtotal is missing)
    active_delta = subtotal_delta if abs(subtotal_delta) > PRICE_ROUNDING_TOLERANCE else total_delta
    hints = suggest_discrepancy_hints(receipt.items, active_delta) if has_hard_error else []

    return MathAuditReport(
        passed=not has_hard_error,
        computed_items_sum=items_sum,
        computed_grand_total=computed_grand_total,
        reported_subtotal=reported_sub,
        reported_total=reported_tot,
        subtotal_delta=subtotal_delta,
        total_delta=total_delta,
        low_confidence_item_ids=low_conf_ids,
        discrepancy_hints=hints,
        issues=issues,
    )
