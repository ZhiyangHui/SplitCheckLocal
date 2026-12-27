"""Unit tests for backend.settlement multi-receipt aggregation and min-transfer settlement."""

from __future__ import annotations

from backend.schemas import (
    ItemAssignment,
    ParsedReceipt,
    ReceiptItem,
    TripReceiptEntry,
    TripSettlementRequest,
)
from backend.settlement import compute_trip_settlement


def _receipt(merchant: str, currency: str, amount: float) -> ParsedReceipt:
    """Build a single-item receipt fixture with exact total."""
    return ParsedReceipt(
        merchant=merchant,
        currency=currency,
        items=[
            ReceiptItem(
                id="item_1",
                name="Shared Meal",
                quantity=1,
                unit_price=amount,
                line_total=amount,
            )
        ],
        subtotal=amount,
        total=amount,
    )


def test_two_usd_receipts_minimize_transfers() -> None:
    """Two receipts paid by Alice and Bob across 3 diners settle cleanly to zero net sum."""
    req = TripSettlementRequest(
        receipts=[
            TripReceiptEntry(
                receipt_id="r1",
                paid_by="Alice",
                receipt=_receipt("Dinner", "USD", 90.00),
                diners=["Alice", "Bob", "Charlie"],
                assignments=[ItemAssignment(item_id="item_1", diners=["Alice", "Bob", "Charlie"])],
            ),
            TripReceiptEntry(
                receipt_id="r2",
                paid_by="Bob",
                receipt=_receipt("Dessert", "USD", 30.00),
                diners=["Alice", "Bob", "Charlie"],
                assignments=[ItemAssignment(item_id="item_1", diners=["Alice", "Bob", "Charlie"])],
            ),
        ]
    )
    res = compute_trip_settlement(req)

    assert res.receipt_count == 2
    assert len(res.settlements) == 1
    usd = res.settlements[0]
    assert usd.currency == "USD"
    assert usd.total_spend == 120.00

    # Each diner owes 40: Alice paid 90 (+50), Bob paid 30 (-10), Charlie paid 0 (-40)
    balance_by_name = {b.diner: b.net_balance for b in usd.balances}
    assert balance_by_name == {"Alice": 50.00, "Bob": -10.00, "Charlie": -40.00}
    assert len(usd.transfers) == 2
    assert {(tx.from_diner, tx.to_diner, tx.amount) for tx in usd.transfers} == {
        ("Charlie", "Alice", 40.00),
        ("Bob", "Alice", 10.00),
    }


def test_mixed_currencies_remain_strictly_isolated() -> None:
    """USD and HKD receipts must produce two separate CurrencySettlement groups."""
    req = TripSettlementRequest(
        receipts=[
            TripReceiptEntry(
                receipt_id="r1",
                paid_by="Alice",
                receipt=_receipt("US Cafe", "USD", 20.00),
                diners=["Alice", "Bob"],
            ),
            TripReceiptEntry(
                receipt_id="r2",
                paid_by="Bob",
                receipt=_receipt("HK Dim Sum", "HKD", 200.00),
                diners=["Alice", "Bob"],
            ),
        ]
    )
    res = compute_trip_settlement(req)

    currencies = {group.currency: group for group in res.settlements}
    assert set(currencies.keys()) == {"USD", "HKD"}
    assert currencies["USD"].transfers[0].amount == 10.00
    assert currencies["HKD"].transfers[0].amount == 100.00


def test_unbalanced_receipt_preserves_zero_sum_net_balances() -> None:
    """Even if a draft receipt total disagrees with item sums, net balances must sum to 0.00."""
    draft = _receipt("Unbalanced Cafe", "USD", 25.00)
    draft.total = 20.00
    req = TripSettlementRequest(
        receipts=[
            TripReceiptEntry(
                receipt_id="r_unbal",
                paid_by="Alice",
                receipt=draft,
                diners=["Alice", "Bob"],
            )
        ]
    )
    res = compute_trip_settlement(req)
    usd = res.settlements[0]

    assert round(sum(b.net_balance for b in usd.balances), 2) == 0.0
    assert usd.transfers[0].from_diner == "Bob"
    assert usd.transfers[0].to_diner == "Alice"
    assert usd.transfers[0].amount == 12.50
