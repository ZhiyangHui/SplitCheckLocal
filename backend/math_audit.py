"""Deterministic math-invariant audit engine for receipt verification."""

from __future__ import annotations

from backend.schemas import AuditIssue, MathAuditReport, ParsedReceipt

TOLERANCE = 0.02  # Allow up to 2 cents rounding tolerance


def round2(value: float) -> float:
    return round(float(value) + 1e-9, 2)


def audit_receipt(receipt: ParsedReceipt) -> MathAuditReport:
    """Verify line-item math, subtotal consistency, grand total, and visual confidence."""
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

    items_sum = 0.0
    for item in receipt.items:
        items_sum += item.line_total
        if item.confidence == "low":
            low_conf_ids.append(item.id)
            issues.append(
                AuditIssue(
                    code="LOW_VISUAL_CONFIDENCE",
                    severity="warning",
                    field=f"item:{item.id}",
                    message=f"Low visual confidence on '{item.name}' ({item.visual_note or 'blurry/obscured text'}).",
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
        if item.unit_price is not None and item.quantity > 0:
            expected_line = round2(item.quantity * item.unit_price)
            delta = round2(item.line_total - expected_line)
            if abs(delta) > TOLERANCE:
                issues.append(
                    AuditIssue(
                        code="LINE_MULTIPLICATION_MISMATCH",
                        severity="error",
                        field=f"item:{item.id}",
                        message=(
                            f"Item '{item.name}': qty ({item.quantity:g}) x unit_price ({item.unit_price:.2f}) "
                            f"= {expected_line:.2f}, but line_total is {item.line_total:.2f} (diff {delta:+.2f})."
                        ),
                        expected_value=expected_line,
                        observed_value=round2(item.line_total),
                        delta=delta,
                    )
                )

    items_sum = round2(items_sum)
    subtotal_delta = 0.0
    if receipt.subtotal is not None:
        subtotal_delta = round2(items_sum - receipt.subtotal)
        if abs(subtotal_delta) > TOLERANCE:
            issues.append(
                AuditIssue(
                    code="SUBTOTAL_MISMATCH",
                    severity="error",
                    field="subtotal",
                    message=(
                        f"Sum of extracted items ({items_sum:.2f}) does not match reported subtotal "
                        f"({receipt.subtotal:.2f}); discrepancy is {subtotal_delta:+.2f}."
                    ),
                    expected_value=round2(receipt.subtotal),
                    observed_value=items_sum,
                    delta=subtotal_delta,
                )
            )

    base_for_total = items_sum
    computed_grand_total = round2(
        base_for_total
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
        total_delta = round2(computed_grand_total - receipt.total)
        if abs(total_delta) > TOLERANCE:
            issues.append(
                AuditIssue(
                    code="GRAND_TOTAL_MISMATCH",
                    severity="error",
                    field="total",
                    message=(
                        f"Computed grand total ({computed_grand_total:.2f}) != reported total "
                        f"({receipt.total:.2f}); discrepancy is {total_delta:+.2f}."
                    ),
                    expected_value=round2(receipt.total),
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
    return MathAuditReport(
        passed=not has_hard_error,
        computed_items_sum=items_sum,
        computed_grand_total=computed_grand_total,
        reported_subtotal=round2(receipt.subtotal) if receipt.subtotal is not None else None,
        reported_total=round2(receipt.total) if receipt.total is not None else None,
        subtotal_delta=subtotal_delta,
        total_delta=total_delta,
        low_confidence_item_ids=low_conf_ids,
        issues=issues,
    )
