"""Unit tests for backend.math_audit deterministic arithmetic and visual confidence checks."""

from __future__ import annotations

from backend.math_audit import audit_receipt, round_currency
from backend.schemas import ParsedReceipt, ReceiptItem


def _make_valid_receipt() -> ParsedReceipt:
    """Create a balanced USD receipt fixture passing every invariant."""
    return ParsedReceipt(
        merchant="Harbor Bistro",
        currency="USD",
        items=[
            ReceiptItem(
                id="item_1", name="Pasta", quantity=1, unit_price=24.50, line_total=24.50
            ),
            ReceiptItem(
                id="item_2", name="Soda", quantity=2, unit_price=5.50, line_total=11.00
            ),
        ],
        subtotal=35.50,
        tax=3.20,
        service_charge=0.0,
        tip=6.00,
        discount=0.0,
        total=44.70,
    )


def test_round_currency_half_up() -> None:
    """Ensure midpoint values round cleanly to two decimal places."""
    assert round_currency(1.005) == 1.01
    assert round_currency(10.234) == 10.23


def test_valid_receipt_passes_all_invariants() -> None:
    """A balanced receipt with high-confidence items must pass with zero issues."""
    report = audit_receipt(_make_valid_receipt())
    assert report.passed is True
    assert report.computed_items_sum == 35.50
    assert report.computed_grand_total == 44.70
    assert report.subtotal_delta == 0.0
    assert report.total_delta == 0.0
    assert report.issues == []


def test_subtotal_and_total_mismatch_detected() -> None:
    """Misreading 18.80 as 18.00 must fail both subtotal and grand-total invariants."""
    receipt = _make_valid_receipt()
    receipt.items[0].line_total = 23.70
    receipt.items[0].unit_price = 23.70

    report = audit_receipt(receipt)
    codes = {issue.code for issue in report.issues}
    assert report.passed is False
    assert "SUBTOTAL_MISMATCH" in codes
    assert "GRAND_TOTAL_MISMATCH" in codes
    assert report.subtotal_delta == -0.80
    assert report.total_delta == -0.80


def test_line_multiplication_mismatch_detected() -> None:
    """Discrepancy between qty * unit_price and line_total must emit a hard error."""
    receipt = _make_valid_receipt()
    receipt.items[1].unit_price = 6.50  # 2 * 6.50 = 13.00 != 11.00

    report = audit_receipt(receipt)
    codes = {issue.code for issue in report.issues}
    assert report.passed is False
    assert "LINE_MULTIPLICATION_MISMATCH" in codes


def test_discount_subtracted_as_positive_magnitude() -> None:
    """Positive discount values must reduce the computed grand total accurately."""
    receipt = _make_valid_receipt()
    receipt.discount = 5.00
    receipt.total = 39.70

    report = audit_receipt(receipt)
    assert report.passed is True
    assert report.computed_grand_total == 39.70


def test_low_confidence_item_recorded_as_warning() -> None:
    """A low-confidence item triggers a warning and appears in low_confidence_item_ids."""
    receipt = _make_valid_receipt()
    receipt.items[0].confidence = "low"
    receipt.items[0].visual_note = "coffee stain over cents"

    report = audit_receipt(receipt)
    assert report.passed is True
    assert report.low_confidence_item_ids == ["item_1"]
    assert any(issue.code == "LOW_VISUAL_CONFIDENCE" for issue in report.issues)


def test_discrepancy_hints_detect_single_digit_ocr_confusion() -> None:
    """Misreading 18.80 as 18.00 must emit a targeted 0->8 OCR fix hint."""
    receipt = ParsedReceipt(
        merchant="Ramen Shop",
        currency="USD",
        items=[
            ReceiptItem(
                id="item_1", name="Spicy Ramen", quantity=1, unit_price=18.00, line_total=18.00
            ),
            ReceiptItem(
                id="item_2", name="Tea", quantity=1, unit_price=4.00, line_total=4.00
            ),
        ],
        subtotal=22.80,
        total=22.80,
    )
    report = audit_receipt(receipt)
    assert report.passed is False
    assert any("Spicy Ramen" in hint and "0->8" in hint for hint in report.discrepancy_hints)


def test_post_discount_net_subtotal_passes_audit() -> None:
    """Receipts printing post-discount Net Total as subtotal must pass without false error."""
    receipt = ParsedReceipt(
        merchant="Jakarta Cafe",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Tea", quantity=1, unit_price=29090, line_total=29090),
            ReceiptItem(
                id="item_2", name="Sliders", quantity=1, unit_price=113636, line_total=113636
            ),
            ReceiptItem(id="item_3", name="Bowl", quantity=1, unit_price=86363, line_total=86363),
        ],
        subtotal=194726,
        discount=34363,
        service_charge=9736,
        tax=20446,
        total=224908,
    )
    report = audit_receipt(receipt)
    assert report.passed is True
    assert report.computed_grand_total == 224908.0
