"""Unit tests for backend.splitter single-receipt bill allocation and cent reconciliation."""

from __future__ import annotations

import pytest

from backend.schemas import ItemAssignment, ParsedReceipt, ReceiptItem, SplitRequest
from backend.splitter import compute_split


def _make_sample_receipt() -> ParsedReceipt:
    """Build a three-item receipt with tax, service charge, tip, and discount."""
    return ParsedReceipt(
        merchant="Night Owl Ramen",
        currency="USD",
        items=[
            ReceiptItem(
                id="item_1", name="Ramen A", quantity=1, unit_price=18.80, line_total=18.80
            ),
            ReceiptItem(
                id="item_2", name="Ramen B", quantity=1, unit_price=17.50, line_total=17.50
            ),
            ReceiptItem(
                id="item_3", name="Gyoza", quantity=2, unit_price=8.60, line_total=17.20
            ),
        ],
        subtotal=53.50,
        tax=4.55,
        service_charge=0.0,
        tip=8.00,
        discount=0.0,
        total=66.05,
    )


def test_proportional_split_reconciles_to_exact_penny() -> None:
    """Sum of diner totals must equal grand_total exactly even under 3-way splits."""
    req = SplitRequest(
        receipt=_make_sample_receipt(),
        diners=["Alice", "Bob", "Charlie"],
        assignments=[
            ItemAssignment(item_id="item_1", diners=["Alice"]),
            ItemAssignment(item_id="item_2", diners=["Bob"]),
            ItemAssignment(item_id="item_3", diners=["Alice", "Bob", "Charlie"]),
        ],
        extra_split_mode="proportional",
    )
    res = compute_split(req)

    assert res.grand_total == 66.05
    assert res.reconciled_sum == 66.05
    assert round(sum(share.total_owed for share in res.shares), 2) == 66.05
    assert "SplitCheckLocal Summary" in res.summary_text


def test_equal_extra_split_mode() -> None:
    """Equal extra split allocates identical tax and tip shares regardless of item subtotal."""
    req = SplitRequest(
        receipt=_make_sample_receipt(),
        diners=["Alice", "Bob"],
        assignments=[
            ItemAssignment(item_id="item_1", diners=["Alice"]),
            ItemAssignment(item_id="item_2", diners=["Alice"]),
            ItemAssignment(item_id="item_3", diners=["Bob"]),
        ],
        extra_split_mode="equal",
    )
    res = compute_split(req)

    assert res.shares[0].tip_share == res.shares[1].tip_share == 4.00
    assert res.reconciled_sum == res.grand_total == 66.05


def test_empty_diners_raises_value_error() -> None:
    """Blank diner names must be rejected explicitly."""
    req = SplitRequest(receipt=_make_sample_receipt(), diners=["   "])
    with pytest.raises(ValueError, match="diner"):
        compute_split(req)


def test_large_unbalanced_receipt_does_not_repeat_diner_names() -> None:
    """Large bill mismatches must flag unbalanced_delta instead of repeating 499 cent steps."""
    receipt = _make_sample_receipt()
    receipt.items.append(
        ReceiptItem(id="item_4", name="Extra Dish", quantity=1, unit_price=5.00, line_total=5.00)
    )
    req = SplitRequest(receipt=receipt, diners=["Alice", "Bob", "Charlie"])
    res = compute_split(req)

    assert res.unbalanced_delta > 4.95
    assert res.penny_adjustment_cents == 0
    assert res.penny_adjustment_diners == []
    assert res.penny_adjustment_note is not None
    assert "differs" in res.penny_adjustment_note
    assert res.penny_adjustment_note.count("Alice") == 0


def test_small_rounding_adjustment_deduplicates_diner_names() -> None:
    """Normal cent rounding reconciles cleanly and never duplicates diner names."""
    receipt = _make_sample_receipt()
    receipt.total = 66.09
    req = SplitRequest(receipt=receipt, diners=["Alice", "Bob"])
    res = compute_split(req)

    assert res.unbalanced_delta == 0.0
    assert res.reconciled_sum == 66.09
    assert res.penny_adjustment_cents == 3
    assert len(res.penny_adjustment_diners) == 2
