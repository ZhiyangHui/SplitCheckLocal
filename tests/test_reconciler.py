"""Unit tests for backend.vision_client cross-pass multi-view price reconciler."""

from __future__ import annotations

from backend.schemas import ParsedReceipt, ReceiptItem
from backend.vision_client import _reconcile_multiview_prices, normalize_currency_code


def _make_blurry_pass1_receipt() -> ParsedReceipt:
    """Simulate Pass-1 output where 18.80 was misread as 18.00 under blur."""
    return ParsedReceipt(
        merchant="Night Owl Ramen",
        currency="USD",
        items=[
            ReceiptItem(
                id="item_1", name="Spicy Ramen", quantity=1, unit_price=18.00, line_total=18.00
            ),
            ReceiptItem(
                id="item_2", name="Shoyu Ramen", quantity=1, unit_price=17.50, line_total=17.50
            ),
            ReceiptItem(
                id="item_3", name="Gyoza", quantity=2, unit_price=8.60, line_total=17.20
            ),
            ReceiptItem(
                id="item_4", name="Highball", quantity=2, unit_price=9.50, line_total=19.00
            ),
            ReceiptItem(
                id="item_5", name="Egg Extra", quantity=1, unit_price=3.50, line_total=3.50
            ),
        ],
        subtotal=76.00,
        tax=6.46,
        service_charge=0.0,
        tip=12.00,
        discount=0.0,
        total=94.46,
    )


def test_reconciler_recovers_unique_exact_solution() -> None:
    """Reconciler must pick (18.80, 3.50) across Pass-1 and Pass-2 without inventing digits."""
    raw = _make_blurry_pass1_receipt()
    # Pass 2 recovered 18.80 on item 1, while coffee stain perturbed item 5 from 3.50 -> 3.90
    pass2_nums = [18.80, 17.50, 17.20, 19.00, 3.90, 76.00, 6.46, 12.00, 94.46]

    reconciled, step = _reconcile_multiview_prices(raw, pass2_nums)

    assert reconciled is not None
    assert step.action == "unique_math_verified_correction"
    assert reconciled.items[0].line_total == 18.80
    assert reconciled.items[4].line_total == 3.50
    assert len(step.changed_fields) == 1


def test_reconciler_refuses_to_guess_on_ambiguous_solutions() -> None:
    """When two distinct combinations both satisfy math, reconciler must return None."""
    raw = ParsedReceipt(
        merchant="Ambiguous Cafe",
        currency="USD",
        items=[
            ReceiptItem(id="item_1", name="Latte A", quantity=1, unit_price=5.00, line_total=5.00),
            ReceiptItem(id="item_2", name="Latte B", quantity=1, unit_price=5.00, line_total=5.00),
        ],
        subtotal=11.00,
        total=11.00,
    )
    # Both (6.00, 5.00) and (5.00, 6.00) sum to 11.00 -> ambiguous
    reconciled, step = _reconcile_multiview_prices(raw, [6.00, 6.00, 11.00])

    assert reconciled is None
    assert step.action == "ambiguous_multiple_solutions"


def test_reconciler_returns_none_when_no_combination_matches() -> None:
    """When neither Pass 1 nor Pass 2 satisfies math, reconciler flags human review."""
    raw = _make_blurry_pass1_receipt()
    reconciled, step = _reconcile_multiview_prices(raw, [12.00, 17.50, 17.20, 19.00, 3.50])

    assert reconciled is None
    assert step.action == "no_exact_match_found"


def test_normalize_currency_code_handles_common_symbols() -> None:
    """Currency symbols and regional prefixes must normalize to 3-letter ISO codes."""
    assert normalize_currency_code("HK$") == "HKD"
    assert normalize_currency_code("US$") == "USD"
    assert normalize_currency_code("RMB") == "CNY"
    assert normalize_currency_code("\u00a5") == "CNY"
    assert normalize_currency_code("\u20ac") == "EUR"
    assert normalize_currency_code("\u00a3") == "GBP"
    assert normalize_currency_code("$") == "USD"
