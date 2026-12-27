"""Unit tests for backend.vision_client cross-pass multi-view price reconciler."""

from __future__ import annotations

from backend.reconciler import (
    extract_json_block as _extract_json_block,
    is_suspect_inclusive_tax_hallucination,
    normalize_currency_code,
    parse_price_array as _parse_price_array,
    parse_receipt_payload,
    parse_single_item as _parse_single_item,
    reconcile_hallucinated_inclusive_tax,
    reconcile_multiview_prices as _reconcile_multiview_prices,
    reconcile_qty_double_count as _reconcile_qty_double_count,
    reconcile_subtotal_copied_from_total,
    reconcile_tax_inclusive as _reconcile_tax_inclusive,
    reconcile_unit_price_copy_error,
)
from backend.schemas import ParsedReceipt, ReceiptItem
from eval.run_benchmark import classify_outcome, is_total_exact, parse_gt_amount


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
    assert normalize_currency_code("Rp.") == "IDR"
    assert normalize_currency_code("CHF") == "CHF"
    assert normalize_currency_code("\u00a5") == "CNY"
    assert normalize_currency_code("\u20ac") == "EUR"
    assert normalize_currency_code("\u00a3") == "GBP"
    assert normalize_currency_code("$") == "USD"


def test_parse_price_array_handles_thousands_and_european_decimals() -> None:
    """Pass-2A array parser must handle thousands commas and European decimal commas."""
    idr_nums = _parse_price_array("[38,000, 55,000, 65,000, 238,000, 1,250,000]")
    assert idr_nums == [38000.0, 55000.0, 65000.0, 238000.0, 1250000.0]

    eu_nums = _parse_price_array("[9,00, 5,00, 22,00, 18,50, 54,50]")
    assert eu_nums == [9.0, 5.0, 22.0, 18.5, 54.5]


def test_qty_double_count_reconciler_resolves_extended_line_price() -> None:
    """Multi-quantity lines doubled by Pass 1 must auto-correct when uniquely math-verified."""
    raw = ParsedReceipt(
        merchant="Bakery",
        currency="IDR",
        items=[
            ReceiptItem(
                id="item_1", name="Egg Tart", quantity=1, unit_price=13000, line_total=13000
            ),
            ReceiptItem(id="item_2", name="Pastry", quantity=2, unit_price=24000, line_total=48000),
            ReceiptItem(id="item_3", name="Bread", quantity=1, unit_price=9000, line_total=9000),
        ],
        subtotal=46000,
        total=46000,
    )
    fixed, step = _reconcile_qty_double_count(raw)

    assert fixed is not None
    assert step is not None
    assert step.action == "resolved_extended_line_price"
    assert fixed.items[1].line_total == 24000.0
    assert fixed.items[1].unit_price == 12000.0


def test_reconciler_confirms_when_both_views_agree_and_pass_math() -> None:
    """Matching Pass-1 and Pass-2 views on a valid receipt must report confirmed, not mismatch."""
    raw = ParsedReceipt(
        merchant="Promo Shop",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="A", quantity=1, unit_price=17500, line_total=17500),
            ReceiptItem(id="item_2", name="B", quantity=1, unit_price=46000, line_total=46000),
            ReceiptItem(id="item_3", name="C", quantity=1, unit_price=27500, line_total=27500),
        ],
        subtotal=91000,
        total=91000,
    )
    reconciled, step = _reconcile_multiview_prices(raw, [17500.0, 46000.0, 27500.0, 91000.0])

    assert reconciled is None
    assert step.action == "views_agreed_confirmed"


def test_parse_single_item_strips_attached_quantity_prefix() -> None:
    """Attached prefixes like '2xLatte Macchiato' must be cleaned to 'Latte Macchiato'."""
    item = _parse_single_item(
        1,
        {"name": "2xLatte Macchiato", "quantity": 2, "unit_price": 4.5, "line_total": 9.0},
    )
    assert item.name == "Latte Macchiato"


def test_extract_json_block_tolerates_unquoted_thousands_commas() -> None:
    """Pass-1 JSON extractor must sanitize unquoted thousands commas like ': 194,000'."""
    raw = '{"merchant": "Cafe", "subtotal": 194,000, "total": 1,174,600}'
    parsed = _extract_json_block(raw)
    assert parsed["subtotal"] == 194000
    assert parsed["total"] == 1174600


def test_reconciler_applies_partial_subtotal_fix_when_tax_missing() -> None:
    """Unique Pass-2 subtotal fix should apply while leaving missing-tax review active."""
    raw = ParsedReceipt(
        merchant="Bistro",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Cake", quantity=1, unit_price=30000, line_total=30000),
            ReceiptItem(id="item_2", name="Rice", quantity=1, unit_price=55000, line_total=55000),
        ],
        subtotal=93000,
        tax=0.0,
        total=102300,
    )
    solved, step = _reconcile_multiview_prices(raw, [38000.0, 55000.0, 93000.0, 102300.0])

    assert solved is not None
    assert step.action == "partial_subtotal_verified_correction"
    assert solved.items[0].line_total == 38000.0


def test_reconcile_tax_inclusive_prevents_vat_double_charge() -> None:
    """Receipts where printed VAT/MwSt is already inside Total must set additive tax to 0."""
    raw = ParsedReceipt(
        merchant="Berghotel Grosse Scheidegg",
        currency="CHF",
        items=[
            ReceiptItem(id="item_1", name="Latte", quantity=2, unit_price=4.5, line_total=9.0),
            ReceiptItem(
                id="item_2", name="Schnitzel", quantity=1, unit_price=22.0, line_total=22.0
            ),
        ],
        subtotal=31.0,
        tax=2.19,
        total=31.0,
    )
    fixed, step = _reconcile_tax_inclusive(raw)

    assert fixed is not None
    assert step is not None
    assert step.action == "detected_tax_inclusive_receipt"
    assert fixed.tax == 0.0
    assert fixed.total == 31.0


def test_reconciler_recovers_missing_footer_tax_observed_in_pass2() -> None:
    """Pass-2A footer price matching missing tax gap must recover omitted local tax (e.g. PB1)."""
    raw = ParsedReceipt(
        merchant="Jakarta Bistro",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Cake", quantity=1, unit_price=38000, line_total=38000),
            ReceiptItem(id="item_2", name="Rice", quantity=1, unit_price=55000, line_total=55000),
        ],
        subtotal=93000,
        service_charge=6975,
        tax=0.0,
        total=109972.5,
    )
    # Pass 2 observed exact item prices plus subtotal, service, and omitted tax 9997.5
    pass2 = [38000.0, 55000.0, 93000.0, 6975.0, 9997.5, 109972.5]
    solved, step = _reconcile_multiview_prices(raw, pass2)

    assert solved is not None
    assert step.action == "recovered_missing_footer_tax"
    assert solved.tax == 9997.5


def test_parse_receipt_payload_extracts_inline_negative_discount_row() -> None:
    """Negative-priced discount rows inside items must move to receipt.discount without doubling."""
    payload = {
        "merchant": "Bistro",
        "currency": "IDR",
        "items": [
            {"name": "Tea", "quantity": 1, "unit_price": 30000, "line_total": 30000},
            {"name": "Discount BCA 15%", "quantity": 1, "unit_price": 0, "line_total": -4500},
        ],
        "subtotal": 25500,
        "discount": 4500,
        "total": 25500,
    }
    receipt = parse_receipt_payload(payload)

    assert len(receipt.items) == 1
    assert receipt.items[0].name == "Tea"
    assert receipt.discount == 4500.0


def test_reconciler_chains_subtotal_fix_and_footer_tax_recovery() -> None:
    """Chained recovery must fix a disputed item price AND recover omitted footer tax together."""
    raw = ParsedReceipt(
        merchant="Dining Hall",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Pasta", quantity=1, unit_price=70500, line_total=70500),
            ReceiptItem(id="item_2", name="Tea", quantity=2, unit_price=46000, line_total=92000),
        ],
        subtotal=116500,
        service_charge=6990,
        tax=0.0,
        total=135839,
    )
    # Pass 2 fixes Tea (92000 -> 46000) and observes omitted 10% tax 12349 in footer
    pass2 = [70500.0, 46000.0, 116500.0, 6990.0, 12349.0, 135839.0]
    solved, step = _reconcile_multiview_prices(raw, pass2)

    assert solved is not None
    assert step.action == "unique_math_verified_correction"
    assert solved.items[1].line_total == 46000.0
    assert solved.tax == 12349.0


def test_reconciler_recovers_missing_service_and_tax_pair_from_footer() -> None:
    """When both service_charge and tax were omitted, unique Pass-2 footer pair recovers both."""
    raw = ParsedReceipt(
        merchant="Bistro",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Pasta", quantity=1, unit_price=261000, line_total=261000)
        ],
        subtotal=261000,
        service_charge=0.0,
        tax=0.0,
        total=304326,
    )
    pass2 = [261000.0, 261000.0, 15660.0, 27666.0, 304326.0]
    solved, step = _reconcile_multiview_prices(raw, pass2)

    assert solved is not None
    assert step.action == "recovered_missing_footer_charges"
    assert solved.service_charge == 15660.0
    assert solved.tax == 27666.0


def test_reconciler_corrects_phantom_subtotal_on_no_subtotal_receipt() -> None:
    """Unprinted hallucinated subtotal must auto-correct when items agree and match Total."""
    raw = ParsedReceipt(
        merchant="Bakery",
        currency="IDR",
        items=[
            ReceiptItem(
                id="item_1", name="Bread A", quantity=1, unit_price=30500, line_total=30500
            ),
            ReceiptItem(
                id="item_2", name="Bread B", quantity=1, unit_price=50000, line_total=50000
            ),
        ],
        subtotal=69000,
        total=80500,
    )
    # Strip shows only item prices, Total 80500, Cash 100000, Change 19500 (no 69000 anywhere)
    solved, step = _reconcile_multiview_prices(raw, [30500.0, 50000.0, 80500.0, 100000.0, 19500.0])

    assert solved is not None
    assert step.action == "corrected_phantom_subtotal"
    assert solved.subtotal == 80500.0


def test_parse_price_array_and_to_float_handle_thousands_dot_notation() -> None:
    """3-digit thousands dots (113.636, 15.660) must parse as integers, keeping 2-digit decimals."""
    nums = _parse_price_array("[76.500, 82.500, 56.000, 46.000, 261.000, 15.660, 27.666]")
    assert nums == [76500.0, 82500.0, 56000.0, 46000.0, 261000.0, 15660.0, 27666.0]

    # Standard 2-decimal USD/CHF prices must remain fractional
    usd = _parse_price_array("[18.80, 17.50, 9.00, 54.50]")
    assert usd == [18.8, 17.5, 9.0, 54.5]


def test_reconciler_aligns_pass2_when_pass2_is_1000x_smaller() -> None:
    """Bidirectional 1000x scale alignment must handle Pass-2 readings scaled down by 1000."""
    raw = ParsedReceipt(
        merchant="Dining",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Dish A", quantity=1, unit_price=30000, line_total=30000),
            ReceiptItem(id="item_2", name="Dish B", quantity=1, unit_price=55000, line_total=55000),
        ],
        subtotal=93000,
        total=93000,
    )
    # Pass 2 returns thousands-divided values recovering 38.0 -> 38000
    solved, step = _reconcile_multiview_prices(raw, [38.0, 55.0, 93.0])

    assert solved is not None
    assert step.action == "unique_math_verified_correction"
    assert solved.items[0].line_total == 38000.0


def test_extract_json_block_fixes_unquoted_thousands_dots_decimal_commas_and_units() -> None:
    """JSON sanitizer must fix 63.000 dot thousands, 63,000.00 commas, and bare 6EA tokens."""
    raw = (
        '{"merchant": "Cafe", "currency": "IDR", '
        '"items": [{"name": "Bananas", "quantity": 6EA, "unit_price": 25.000, '
        '"line_total": 25.000}], "subtotal": 25.000, "total": 63,000.00}'
    )
    parsed = _extract_json_block(raw)
    assert parsed["items"][0]["quantity"] == "6EA"
    assert parsed["items"][0]["line_total"] == 25000
    assert parsed["total"] == 63000.0

    item = _parse_single_item(1, parsed["items"][0])
    assert item.quantity == 6.0


def test_inclusive_tax_hallucination_detector_and_visual_reversion() -> None:
    """Suspected Pass-1 inclusive tax addition must revert when Pass 2 omits added total."""
    raw = ParsedReceipt(
        merchant="Unihakka International",
        currency="MYR",
        items=[ReceiptItem(id="item_1", name="Vege", quantity=1, unit_price=6.60, line_total=6.60)],
        subtotal=6.60,
        tax=0.37,
        total=6.97,
    )
    assert is_suspect_inclusive_tax_hallucination(raw)

    # Paper strip actually prints 6.60 and 0.37, never 6.97
    fixed, step = reconcile_hallucinated_inclusive_tax(raw, [6.60, 6.60, 0.37, 6.60])
    assert fixed is not None
    assert step.action == "reverted_hallucinated_tax_addition"
    assert fixed.total == 6.60
    assert fixed.tax == 0.0

    # Genuine additive 6% tax (100 + 6 = 106) and US fractional sales tax (9.23%) must NOT trigger
    additive = ParsedReceipt(
        merchant="US Diner",
        currency="MYR",
        items=[ReceiptItem(id="item_1", name="Steak", quantity=1, unit_price=100, line_total=100)],
        subtotal=100.0,
        tax=6.0,
        total=106.0,
    )
    assert not is_suspect_inclusive_tax_hallucination(additive)

    us_sales_tax = ParsedReceipt(
        merchant="Chipotle",
        currency="USD",
        items=[ReceiptItem(id="item_1", name="Bowl", quantity=1, unit_price=14.3, line_total=14.3)],
        subtotal=14.30,
        tax=1.32,
        total=15.62,
    )
    assert not is_suspect_inclusive_tax_hallucination(us_sales_tax)


def test_reconciler_upscales_entire_receipt_1000x_when_pass2_confirms_thousands() -> None:
    """When Pass 1 dropped '.000' across all fields and Pass 2 confirms 1000x, upscale all."""
    raw = ParsedReceipt(
        merchant="XXI Cafe",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Tea", quantity=1, unit_price=25.0, line_total=25.0),
            ReceiptItem(id="item_2", name="Caramel", quantity=1, unit_price=38.0, line_total=38.0),
        ],
        subtotal=63.0,
        total=63.0,
    )
    solved, step = _reconcile_multiview_prices(raw, [25000.0, 38000.0, 63000.0, 70000.0])

    assert solved is not None
    assert step.action == "rescaled_receipt_1000x_from_pass2"
    assert solved.total == 63000.0
    assert solved.items[0].line_total == 25000.0


def test_reconciler_corrects_misread_tax_and_zero_priced_topping_offset() -> None:
    """Footer recovery must handle zero-priced add-ons and correct misread non-zero taxes."""
    raw_zero = ParsedReceipt(
        merchant="Yogurt Bar",
        currency="IDR",
        items=[
            ReceiptItem(id="item_1", name="Sakura", quantity=1, unit_price=45455, line_total=45455),
            ReceiptItem(
                id="item_2", name="Sauce", quantity=1, unit_price=0, line_total=0, confidence="low"
            ),
        ],
        subtotal=45455,
        tax=0.0,
        total=50000,
    )
    solved, step = _reconcile_multiview_prices(raw_zero, [45455.0, 4545.0, 50000.0])
    assert solved is not None
    assert step.action == "recovered_missing_footer_tax"
    assert solved.tax == 4545.0
    assert solved.items[1].confidence == "medium"

    raw_tax = ParsedReceipt(
        merchant="Sushi Bistro",
        currency="USD",
        items=[
            ReceiptItem(id="item_1", name="Tea", quantity=1, unit_price=1.50, line_total=1.50),
            ReceiptItem(id="item_2", name="Buffet", quantity=1, unit_price=53.98, line_total=53.98),
        ],
        subtotal=55.48,
        tax=4.43,
        total=59.97,
    )
    solved_tax, step_tax = _reconcile_multiview_prices(
        raw_tax,
        [1.50, 53.98, 55.48, 4.49, 59.97],
    )
    assert solved_tax is not None
    assert step_tax.action == "corrected_footer_tax"
    assert solved_tax.tax == 4.49


def test_reconciler_fixes_unit_price_copy_error_and_subtotal_copied_from_total() -> None:
    """Deterministic audits must fix copied unit_price and post-tax subtotal copies."""
    raw_unit = ParsedReceipt(
        merchant="Tapas",
        currency="EUR",
        items=[
            ReceiptItem(id="item_1", name="Drink", quantity=3, unit_price=15.0, line_total=15.0),
        ],
        subtotal=15.0,
        total=15.0,
    )
    fixed_unit, step_unit = reconcile_unit_price_copy_error(raw_unit)
    assert fixed_unit is not None
    assert step_unit is not None
    assert fixed_unit.items[0].unit_price == 5.0

    raw_sub = ParsedReceipt(
        merchant="Bistro",
        currency="USD",
        items=[
            ReceiptItem(id="item_1", name="Dinner", quantity=1, unit_price=81.52, line_total=81.52)
        ],
        subtotal=90.52,
        tax=9.00,
        total=90.52,
    )
    fixed_sub, step_sub = reconcile_subtotal_copied_from_total(raw_sub)
    assert fixed_sub is not None
    assert step_sub is not None
    assert fixed_sub.subtotal == 81.52


def test_benchmark_gt_amount_parser_and_outcome_buckets() -> None:
    """Benchmark helpers must parse international ground-truth formats accurately."""
    assert parse_gt_amount("2, 424.0 0") == 2424.0
    assert parse_gt_amount("290, 00") == 290.0
    assert parse_gt_amount("60.000") == 60000.0
    assert parse_gt_amount("£ 136.95") == 136.95
    assert is_total_exact(169.78, 169.80)
    assert classify_outcome(False, True) == "VERIFIED_EXACT"
    assert classify_outcome(True, False) == "SAFE_ESCALATED"
    assert classify_outcome(False, False) == "SILENT_WRONG_TOTAL"


def test_qty_double_count_reconciles_when_vlm_also_summed_doubled_subtotal() -> None:
    """When VLM doubles a multi-qty row AND recomputes subtotal from it, grand total solves it."""
    raw = ParsedReceipt(
        merchant="CORD Cafe",
        currency="IDR",
        items=[
            ReceiptItem(
                id="item_1", name="Black Coffee", quantity=2, unit_price=82000, line_total=164000
            ),
            ReceiptItem(
                id="item_2", name="Avocado", quantity=1, unit_price=61000, line_total=61000
            ),
            ReceiptItem(
                id="item_3", name="Katsu", quantity=1, unit_price=51000, line_total=51000
            ),
        ],
        subtotal=276000,
        discount=19400,
        total=174600,
    )
    fixed, step = _reconcile_qty_double_count(raw)
    assert fixed is not None
    assert step is not None
    assert fixed.items[0].line_total == 82000.0
    assert fixed.subtotal == 194000.0
