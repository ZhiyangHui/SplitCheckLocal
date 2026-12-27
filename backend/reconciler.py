"""Pure-Python receipt JSON parsing and deterministic multi-view math reconciliation.

Contains zero network or image I/O so parsing, currency normalization, tax-inclusive
detection, multi-quantity extended-price correction, and cross-pass reconciliation can
be tested and reused independently of the local VisionPsy2 HTTP client.
"""

from __future__ import annotations

import itertools
import json
import re
from typing import Any

from backend.config import (
    MAX_DISPUTED_ITEMS_FOR_SEARCH,
    PRICE_EXACT_EPSILON,
    PRICE_ROUNDING_TOLERANCE,
)
from backend.math_audit import audit_receipt, round_currency
from backend.schemas import CorrectionStep, ParsedReceipt, ReceiptItem

VALID_CONFIDENCE_LEVELS = {"high", "medium", "low"}
VALID_IMAGE_QUALITIES = {"clear", "moderate", "blurry_or_damaged"}
THOUSANDS_SCALE_FACTOR = 1000.0
THOUSANDS_RATIO_MIN = 900.0
THOUSANDS_RATIO_MAX = 1100.0

# Common printed currency labels mapped to standard 3-letter ISO codes
CURRENCY_ALIASES: dict[str, str] = {
    "$": "USD",
    "US$": "USD",
    "USD$": "USD",
    "HK$": "HKD",
    "HKD$": "HKD",
    "MOP$": "MOP",
    "NT$": "TWD",
    "RMB": "CNY",
    "CNY": "CNY",
    "YEN": "JPY",
    "EUR": "EUR",
    "GBP": "GBP",
    "CHF": "CHF",
    "RP": "IDR",
    "RP.": "IDR",
    "IDR": "IDR",
    "KRW": "KRW",
    "THB": "THB",
    "RM": "MYR",
    "MYR": "MYR",
    "SGD$": "SGD",
    "S$": "SGD",
    "A$": "AUD",
    "C$": "CAD",
}

_UNQUOTED_THOUSANDS_RE = re.compile(r"(:\s*-?\d+),(\d{3})(?=\s*(?:[,}\]]|\r?\n))")
_THOUSANDS_GROUP_RE = re.compile(r"(\d),(\d{3})(?!\d)")
_THOUSANDS_DOT_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})+$")
_THOUSANDS_DOT_INLINE_RE = re.compile(r"(?<![\d.])(-?\d{1,3}(?:\.\d{3})+)(?![\d.])")
_EUROPEAN_DECIMAL_RE = re.compile(r"(\d),(\d{2})(?!\d)")
_QTY_PREFIX_RE = re.compile(r"^\s*\d+\s*[xX\u00d7]\s*")
_DISCOUNT_LINE_RE = re.compile(
    r"\b(?:discount|disc|promo|voucher|coupon|rebate|savings?|off)\b",
    re.I,
)


def normalize_currency_code(raw_currency: Any) -> str:
    """Normalize printed currency symbols or aliases into an uppercase 3-letter code.

    Args:
        raw_currency: Raw currency field emitted by VisionPsy2-850M.

    Returns:
        Standardized uppercase currency string (defaults to "USD" if blank).
    """
    token = str(raw_currency or "USD").strip().upper().replace(" ", "")
    if not token:
        return "USD"
    if token in CURRENCY_ALIASES:
        return CURRENCY_ALIASES[token]
    if token in {"\u00a5", "\uffe5"}:
        return "CNY"
    if token == "\u20ac":
        return "EUR"
    if token == "\u00a3":
        return "GBP"
    return token[:6]


def sanitize_unquoted_thousands(json_text: str) -> str:
    """Strip unquoted thousands commas inside JSON numeric values (e.g. ': 194,000').

    Args:
        json_text: Raw JSON text that may contain comma-grouped numbers emitted by a VLM.

    Returns:
        Sanitized JSON string with unquoted numeric thousands commas removed.
    """
    cleaned = json_text
    while _UNQUOTED_THOUSANDS_RE.search(cleaned):
        cleaned = _UNQUOTED_THOUSANDS_RE.sub(r"\1\2", cleaned)
    return cleaned


def extract_json_block(raw_text: str) -> Any:
    """Extract and parse the first JSON object or array from raw model text.

    Args:
        raw_text: Raw assistant message content from VisionPsy2-850M.

    Returns:
        Parsed JSON value (dict or list).

    Raises:
        json.JSONDecodeError: If no valid JSON payload can be decoded.
    """
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\{\[].*?[\}\]])\s*```", text, flags=re.DOTALL)
    candidate = fence_match.group(1) if fence_match else text

    if not fence_match:
        obj_start, obj_end = text.find("{"), text.rfind("}")
        arr_start, arr_end = text.find("["), text.rfind("]")
        if arr_start != -1 and (obj_start == -1 or arr_start < obj_start) and arr_end > arr_start:
            candidate = text[arr_start : arr_end + 1]
        elif obj_start != -1 and obj_end > obj_start:
            candidate = text[obj_start : obj_end + 1]

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return json.loads(sanitize_unquoted_thousands(candidate))


def to_float(val: Any, default: float | None = 0.0) -> float | None:
    """Coerce numeric or currency-formatted strings into float safely.

    Args:
        val: Raw JSON value (int, float, string, or None).
        default: Fallback returned when parsing fails or value is empty.

    Returns:
        Parsed float or the provided default.
    """
    if val is None or val == "":
        return default
    if isinstance(val, (int, float)):
        return float(val)

    text = str(val).strip()
    while _THOUSANDS_GROUP_RE.search(text):
        text = _THOUSANDS_GROUP_RE.sub(r"\1\2", text)
    text = _EUROPEAN_DECIMAL_RE.sub(r"\1.\2", text)

    cleaned = re.sub(r"[^0-9.\-]", "", text)
    # Collapse 3-digit thousands-dot grouping (e.g. '113.636' or '29.090' -> integer)
    if _THOUSANDS_DOT_RE.match(cleaned):
        cleaned = cleaned.replace(".", "")
    if not cleaned or cleaned in {"-", ".", "-."}:
        return default

    try:
        return float(cleaned)
    except ValueError:
        return default


def parse_price_array(raw_text: str) -> list[float]:
    """Parse a Pass-2A price list, tolerating thousands commas and European decimals.

    Args:
        raw_text: Raw model response expected to contain a JSON-like array of numbers.

    Returns:
        Ordered list of parsed float values.

    Raises:
        ValueError: If no numeric array can be extracted from raw_text.
    """
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, flags=re.DOTALL)
    segment = fence_match.group(1) if fence_match else text
    arr_start, arr_end = segment.find("["), segment.rfind("]")
    if arr_start != -1 and arr_end > arr_start:
        segment = segment[arr_start : arr_end + 1]

    # Collapse thousands commas (38,000), thousands dots (15.660), and EU decimals (12,50)
    sanitized = segment
    while _THOUSANDS_GROUP_RE.search(sanitized):
        sanitized = _THOUSANDS_GROUP_RE.sub(r"\1\2", sanitized)
    sanitized = _THOUSANDS_DOT_INLINE_RE.sub(
        lambda m: m.group(1).replace(".", ""),
        sanitized,
    )
    sanitized = _EUROPEAN_DECIMAL_RE.sub(r"\1.\2", sanitized)

    try:
        parsed = json.loads(sanitized)
        if isinstance(parsed, list):
            return [v for v in (to_float(x, None) for x in parsed) if v is not None]
    except json.JSONDecodeError:
        pass

    tokens = re.findall(r"-?\d+(?:\.\d+)?", sanitized)
    if not tokens:
        raise ValueError("Pass 2A returned no readable numeric prices")
    return [float(tok) for tok in tokens]


def parse_single_item(idx: int, entry: dict[str, Any]) -> ReceiptItem:
    """Normalize one raw item dictionary into a validated ReceiptItem.

    Args:
        idx: 1-based line item position on the receipt.
        entry: Raw dictionary from the Pass-1 JSON items list.

    Returns:
        Validated ReceiptItem with reconciled unit_price and confidence level.
    """
    raw_name = str(entry.get("name") or f"Item {idx}").strip()
    stripped_name = _QTY_PREFIX_RE.sub("", raw_name).strip()
    name = stripped_name or raw_name

    qty = to_float(entry.get("quantity"), 1.0)
    if qty is None or qty <= 0:
        qty = 1.0

    unit_price = to_float(entry.get("unit_price"), None)
    line_total = to_float(entry.get("line_total"), None)
    if line_total is None and unit_price is not None:
        line_total = round_currency(qty * unit_price)
    if line_total is None:
        line_total = 0.0
    if unit_price is None and qty > 0:
        unit_price = round_currency(line_total / qty)

    conf = str(entry.get("confidence") or "high").lower()
    if conf not in VALID_CONFIDENCE_LEVELS:
        conf = "medium"

    vnote = entry.get("visual_note")
    clean_note = str(vnote).strip() or None if vnote is not None else None

    return ReceiptItem(
        id=f"item_{idx}",
        name=name,
        quantity=qty,
        unit_price=round_currency(unit_price) if unit_price is not None else None,
        line_total=round_currency(line_total),
        confidence=conf,  # type: ignore[arg-type]
        visual_note=clean_note,
    )


def _extract_inline_discount_items(
    items: list[ReceiptItem],
    reported_discount: float,
) -> tuple[list[ReceiptItem], float]:
    """Move negative-priced discount rows out of items into the receipt discount field.

    Args:
        items: Parsed ReceiptItem list that may include an inline negative discount row.
        reported_discount: Non-negative discount magnitude already parsed from footer.

    Returns:
        Tuple of (cleaned items with sequential IDs, reconciled discount magnitude).
    """
    kept: list[ReceiptItem] = []
    inline_disc = 0.0

    for item in items:
        if item.line_total < -PRICE_EXACT_EPSILON and _DISCOUNT_LINE_RE.search(item.name):
            inline_disc = round_currency(inline_disc + abs(item.line_total))
        else:
            kept.append(item)

    if inline_disc <= PRICE_EXACT_EPSILON:
        return items, reported_discount

    # Re-index kept items cleanly and avoid double-counting if footer already reported it
    reindexed = [item.model_copy(update={"id": f"item_{i}"}) for i, item in enumerate(kept, 1)]
    if reported_discount <= PRICE_EXACT_EPSILON:
        final_disc = inline_disc
    elif abs(reported_discount - inline_disc) <= PRICE_ROUNDING_TOLERANCE:
        final_disc = reported_discount
    else:
        final_disc = round_currency(reported_discount + inline_disc)
    return reindexed, final_disc


def parse_receipt_payload(data: dict[str, Any]) -> ParsedReceipt:
    """Normalize a raw JSON dictionary from VisionPsy2 into a validated ParsedReceipt.

    Args:
        data: Decoded Pass-1 JSON object.

    Returns:
        Validated ParsedReceipt with stable item IDs and positive discount magnitude.
    """
    raw_items = data.get("items") or []
    items = [
        parse_single_item(idx, entry)
        for idx, entry in enumerate(raw_items, start=1)
        if isinstance(entry, dict)
    ]
    reported_disc = abs(to_float(data.get("discount"), 0.0) or 0.0)
    items, final_disc = _extract_inline_discount_items(items, reported_disc)

    img_quality = str(data.get("image_quality") or "clear").lower()
    if img_quality not in VALID_IMAGE_QUALITIES:
        img_quality = "moderate"

    raw_notes = data.get("uncertainty_notes") or []
    if isinstance(raw_notes, str):
        raw_notes = [raw_notes] if raw_notes.strip() else []
    notes = [str(note).strip() for note in raw_notes if str(note).strip()]

    return ParsedReceipt(
        merchant=str(data.get("merchant") or "Unknown Merchant").strip(),
        currency=normalize_currency_code(data.get("currency")),
        date=str(data.get("date")).strip() if data.get("date") else None,
        items=items,
        subtotal=to_float(data.get("subtotal"), None),
        tax=to_float(data.get("tax"), 0.0) or 0.0,
        service_charge=to_float(data.get("service_charge"), 0.0) or 0.0,
        tip=to_float(data.get("tip"), 0.0) or 0.0,
        discount=final_disc,
        total=to_float(data.get("total"), None),
        image_quality=img_quality,  # type: ignore[arg-type]
        uncertainty_notes=notes,
    )


def _apply_price_combo(
    raw_receipt: ParsedReceipt,
    combo: tuple[float, ...],
) -> tuple[ParsedReceipt, list[str]]:
    """Build a candidate ParsedReceipt by substituting one combination of observed prices.

    Args:
        raw_receipt: Pass-1 ParsedReceipt template.
        combo: Tuple of candidate line totals aligned with raw_receipt.items.

    Returns:
        Tuple of (updated candidate ParsedReceipt, list of human-readable field diffs).
    """
    candidate = raw_receipt.model_copy(deep=True)
    changed: list[str] = []

    for idx, chosen_price in enumerate(combo):
        item = candidate.items[idx]
        if abs(item.line_total - chosen_price) <= PRICE_EXACT_EPSILON:
            continue

        old_val = item.line_total
        item.line_total = chosen_price
        if item.quantity > 0:
            item.unit_price = round_currency(chosen_price / item.quantity)
        item.confidence = "medium"
        item.visual_note = (
            f"Auto-corrected from Pass-1 {old_val:.2f} -> Pass-2 zoomed crop "
            f"{chosen_price:.2f} (verified by subtotal/total math invariant)"
        )
        changed.append(f"{item.name}: {old_val:.2f} -> {chosen_price:.2f} (from 3x zoomed strip)")

    return candidate, changed


def _detect_pass2_divisor(
    raw_receipt: ParsedReceipt,
    pass2_item_prices: list[float],
) -> float:
    """Detect 1000x scale mismatch in either direction between Pass 1 and Pass 2.

    Args:
        raw_receipt: Pass-1 parsed receipt whose scale anchors subtotal/total fields.
        pass2_item_prices: Raw Pass-2 prices aligned to receipt items.

    Returns:
        1000.0 if Pass 2 is 1000x larger, 0.001 if Pass 2 is 1000x smaller, else 1.0.
    """
    ratios = [
        p2 / item.line_total
        for item, p2 in zip(raw_receipt.items, pass2_item_prices)
        if item.line_total > 0 and p2 > 0
    ]
    if not ratios:
        return 1.0

    majority = max(1, len(ratios) // 2 + len(ratios) % 2)
    k_up = sum(1 for r in ratios if THOUSANDS_RATIO_MIN <= r <= THOUSANDS_RATIO_MAX)
    if k_up >= majority:
        return THOUSANDS_SCALE_FACTOR
    k_down = sum(
        1 for r in ratios if (1.0 / THOUSANDS_RATIO_MAX) <= r <= (1.0 / THOUSANDS_RATIO_MIN)
    )
    if k_down >= majority:
        return 1.0 / THOUSANDS_SCALE_FACTOR
    return 1.0


def reconcile_tax_inclusive(
    raw_receipt: ParsedReceipt,
) -> tuple[ParsedReceipt | None, CorrectionStep | None]:
    """Detect VAT/GST/MwSt-inclusive receipts where printed tax is already inside item prices.

    Args:
        raw_receipt: ParsedReceipt that failed grand-total check by approximately +tax.

    Returns:
        Tuple of (normalized receipt with additive tax=0.0, CorrectionStep) or (None, None).
    """
    if raw_receipt.tax <= PRICE_ROUNDING_TOLERANCE or raw_receipt.total is None:
        return None, None
    if audit_receipt(raw_receipt).passed:
        return None, None

    cand = raw_receipt.model_copy(deep=True)
    included_tax = round_currency(cand.tax)
    cand.tax = 0.0
    if not audit_receipt(cand).passed:
        return None, None

    note = f"Tax-inclusive receipt: {included_tax:.2f} tax already included in printed total."
    if note not in cand.uncertainty_notes:
        cand.uncertainty_notes.append(note)

    step = CorrectionStep(
        stage="Deterministic Tax-Inclusive Audit",
        action="detected_tax_inclusive_receipt",
        detail=(
            f"Printed tax ({included_tax:.2f}) is already included inside item prices and "
            f"grand total ({cand.total:.2f}); set additive tax to 0.00 to avoid double-charging."
        ),
        changed_fields=[f"tax: {included_tax:.2f} -> 0.00 (already included in Total)"],
    )
    return cand, step


def reconcile_qty_double_count(
    raw_receipt: ParsedReceipt,
) -> tuple[ParsedReceipt | None, CorrectionStep | None]:
    """Resolve multi-quantity lines where a printed line_total was mistakenly multiplied by qty.

    Args:
        raw_receipt: Pass-1 ParsedReceipt that failed deterministic math checks.

    Returns:
        Tuple of (reconciled receipt, CorrectionStep) if a unique exact fix exists,
        otherwise (None, None).
    """
    if audit_receipt(raw_receipt).passed:
        return None, None

    suspect_indices = [
        idx
        for idx, item in enumerate(raw_receipt.items)
        if item.quantity > 1
        and item.unit_price is not None
        and item.unit_price > 0
        and abs(item.line_total - round_currency(item.quantity * item.unit_price))
        <= PRICE_ROUNDING_TOLERANCE
    ]
    if not suspect_indices or len(suspect_indices) > MAX_DISPUTED_ITEMS_FOR_SEARCH:
        return None, None

    full_valid: list[tuple[ParsedReceipt, list[str]]] = []
    sub_valid: list[tuple[ParsedReceipt, list[str]]] = []

    for mask in itertools.product((False, True), repeat=len(suspect_indices)):
        if not any(mask):
            continue
        cand = raw_receipt.model_copy(deep=True)
        changes: list[str] = []
        for idx, convert in zip(suspect_indices, mask):
            if not convert:
                continue
            item = cand.items[idx]
            old_total = item.line_total
            printed_total = round_currency(item.unit_price or old_total)
            item.line_total = printed_total
            item.unit_price = round_currency(printed_total / item.quantity)
            item.visual_note = (
                f"Auto-corrected extended line price: {old_total:.2f} -> {printed_total:.2f} "
                "(printed price already includes quantity)"
            )
            changes.append(
                f"{item.name}: {old_total:.2f} -> {printed_total:.2f} (extended price, not unit)"
            )
        if audit_receipt(cand).passed:
            full_valid.append((cand, changes))
        elif (
            raw_receipt.subtotal is not None
            and abs(
                round_currency(sum(it.line_total for it in cand.items))
                - round_currency(raw_receipt.subtotal)
            )
            <= PRICE_ROUNDING_TOLERANCE
        ):
            sub_valid.append((cand, changes))

    chosen = full_valid if len(full_valid) == 1 else (sub_valid if len(sub_valid) == 1 else [])
    if len(chosen) != 1:
        return None, None

    solved, changed_fields = chosen[0]
    step = CorrectionStep(
        stage="Deterministic Qty-Column Audit",
        action="resolved_extended_line_price",
        detail=(
            "Resolved multi-quantity extended-price ambiguity using receipt math invariants "
            "(printed rightmost price already reflected total for quantity)."
        ),
        changed_fields=changed_fields,
    )
    return solved, step


def _recover_missing_footer_charges(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
    scale_div: float,
    stage: str,
) -> tuple[ParsedReceipt, CorrectionStep] | None:
    """Recover omitted footer tax (or Service + Tax pair) observed verbatim in Pass 2.

    Args:
        raw_receipt: Receipt whose line items already match subtotal.
        pass2_numbers: Full top-to-bottom number sequence from the 3x zoomed strip.
        scale_div: Scale divisor aligning Pass-2 magnitudes with raw_receipt.
        stage: Audit trail stage label.

    Returns:
        Tuple of (reconciled receipt, CorrectionStep), or None if no exact match exists.
    """
    current_audit = audit_receipt(raw_receipt)
    if raw_receipt.total is None or abs(current_audit.subtotal_delta) > PRICE_ROUNDING_TOLERANCE:
        return None

    missing = round_currency(raw_receipt.total - current_audit.computed_grand_total)
    if missing <= PRICE_ROUNDING_TOLERANCE:
        return None

    footer_nums = [
        round_currency(num / scale_div) for num in pass2_numbers[len(raw_receipt.items) :]
    ]
    # Single omitted tax line (e.g., local PB1/VAT) observed verbatim in footer
    if raw_receipt.tax <= PRICE_EXACT_EPSILON and any(
        abs(val - missing) <= PRICE_ROUNDING_TOLERANCE for val in footer_nums
    ):
        solved = raw_receipt.model_copy(deep=True)
        solved.tax = missing
        if audit_receipt(solved).passed:
            return solved, CorrectionStep(
                stage=stage,
                action="recovered_missing_footer_tax",
                detail=(
                    f"Items matched subtotal, and 3x zoomed strip observed footer tax "
                    f"({missing:.2f}) completing grand total ({solved.total:.2f})."
                ),
                changed_fields=[f"tax: 0.00 -> {missing:.2f} (from 3x zoomed footer)"],
            )

    # Pair of omitted footer charges (Service Charge + Tax) observed in order in footer
    if (
        raw_receipt.tax <= PRICE_EXACT_EPSILON
        and raw_receipt.service_charge <= PRICE_EXACT_EPSILON
    ):
        pairs: list[tuple[float, float]] = []
        for i, first in enumerate(footer_nums):
            if first <= PRICE_ROUNDING_TOLERANCE or first >= missing:
                continue
            for second in footer_nums[i + 1 :]:
                if second <= PRICE_ROUNDING_TOLERANCE:
                    continue
                if abs(round_currency(first + second) - missing) <= PRICE_ROUNDING_TOLERANCE:
                    pair = (first, second)
                    if pair not in pairs:
                        pairs.append(pair)
        if len(pairs) == 1:
            svc_val, tax_val = pairs[0]
            solved = raw_receipt.model_copy(deep=True)
            solved.service_charge = svc_val
            solved.tax = tax_val
            if audit_receipt(solved).passed:
                return solved, CorrectionStep(
                    stage=stage,
                    action="recovered_missing_footer_charges",
                    detail=(
                        f"3x zoomed strip observed omitted service ({svc_val:.2f}) and "
                        f"tax ({tax_val:.2f}) completing grand total ({solved.total:.2f})."
                    ),
                    changed_fields=[
                        f"service_charge: 0.00 -> {svc_val:.2f} (from 3x zoomed footer)",
                        f"tax: 0.00 -> {tax_val:.2f} (from 3x zoomed footer)",
                    ],
                )
    return None


def _correct_phantom_subtotal(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
    scale_div: float,
    stage: str,
) -> tuple[ParsedReceipt, CorrectionStep] | None:
    """Fix hallucinated subtotal on receipts that print only items + TOTAL (no subtotal line).

    Args:
        raw_receipt: Receipt whose Pass-1 and Pass-2 item prices agreed completely.
        pass2_numbers: Full top-to-bottom number sequence from the 3x zoomed strip.
        scale_div: Scale divisor aligning Pass-2 magnitudes with raw_receipt.
        stage: Audit trail stage label.

    Returns:
        Tuple of (reconciled receipt, CorrectionStep) if subtotal was demonstrably unprinted.
    """
    if raw_receipt.subtotal is None or raw_receipt.total is None:
        return None
    has_extras = any(
        abs(v) > PRICE_EXACT_EPSILON
        for v in (
            raw_receipt.tax,
            raw_receipt.service_charge,
            raw_receipt.tip,
            raw_receipt.discount,
        )
    )
    if has_extras:
        return None

    items_sum = round_currency(sum(it.line_total for it in raw_receipt.items))
    if abs(items_sum - round_currency(raw_receipt.total)) > PRICE_ROUNDING_TOLERANCE:
        return None
    if abs(items_sum - round_currency(raw_receipt.subtotal)) <= PRICE_ROUNDING_TOLERANCE:
        return None

    # Confirm the mismatched subtotal was NOT actually printed in the zoomed price strip
    strip_vals = [round_currency(num / scale_div) for num in pass2_numbers]
    if any(abs(v - raw_receipt.subtotal) <= PRICE_ROUNDING_TOLERANCE for v in strip_vals):
        return None

    old_sub = round_currency(raw_receipt.subtotal)
    solved = raw_receipt.model_copy(deep=True)
    solved.subtotal = items_sum
    if not audit_receipt(solved).passed:
        return None

    return solved, CorrectionStep(
        stage=stage,
        action="corrected_phantom_subtotal",
        detail=(
            f"All items agreed across Pass 1 and 3x strip and matched Total ({items_sum:.2f}); "
            f"replaced unprinted Pass-1 subtotal ({old_sub:.2f}) with {items_sum:.2f}."
        ),
        changed_fields=[f"subtotal: {old_sub:.2f} -> {items_sum:.2f} (not printed on receipt)"],
    )


def _try_partial_subtotal_recovery(
    raw_receipt: ParsedReceipt,
    combos: list[tuple[ParsedReceipt, list[str]]],
    pass2_numbers: list[float],
    scale_div: float,
    stage: str,
) -> tuple[ParsedReceipt, CorrectionStep] | None:
    """Apply a unique subtotal-matching line fix and chain footer charge recovery if possible.

    Args:
        raw_receipt: Pass-1 ParsedReceipt with a reported subtotal.
        combos: Candidate receipts and change lists across disputed Pass-1/Pass-2 readings.
        pass2_numbers: Full top-to-bottom number sequence from the 3x zoomed strip.
        scale_div: Scale divisor aligning Pass-2 magnitudes with raw_receipt.
        stage: Audit trail stage label.

    Returns:
        Tuple of (healed receipt, CorrectionStep) when exactly 1 combo matches subtotal.
    """
    if raw_receipt.subtotal is None:
        return None

    sub_valid = [
        (cand, diffs)
        for cand, diffs in combos
        if diffs
        and abs(
            round_currency(sum(it.line_total for it in cand.items))
            - round_currency(raw_receipt.subtotal)
        )
        <= PRICE_ROUNDING_TOLERANCE
    ]
    if len(sub_valid) != 1:
        return None

    solved, changed_fields = sub_valid[0]
    chained = _recover_missing_footer_charges(solved, pass2_numbers, scale_div, stage)
    if chained is not None:
        full_solved, charge_step = chained
        return full_solved, CorrectionStep(
            stage=stage,
            action="unique_math_verified_correction",
            detail=(
                f"Matched subtotal ({solved.subtotal:.2f}) from 3x zoomed strip and "
                f"{charge_step.detail}"
            ),
            changed_fields=changed_fields + charge_step.changed_fields,
        )

    return solved, CorrectionStep(
        stage=stage,
        action="partial_subtotal_verified_correction",
        detail=(
            f"Fixed line items to match printed subtotal ({solved.subtotal:.2f}) from "
            "3x zoomed strip; remaining total/tax discrepancy still requires review."
        ),
        changed_fields=changed_fields,
    )


def _reconcile_agreed_views(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
    scale_div: float,
    stage: str,
) -> tuple[ParsedReceipt | None, CorrectionStep]:
    """Handle cases where Pass-1 and Pass-2 item prices agreed completely.

    Args:
        raw_receipt: Pass-1 ParsedReceipt.
        pass2_numbers: Full Pass-2 number list.
        scale_div: Scale divisor aligning Pass-2 magnitudes with raw_receipt.
        stage: Audit trail stage label.

    Returns:
        Tuple of (optional reconciled receipt, CorrectionStep).
    """
    if audit_receipt(raw_receipt).passed:
        return None, CorrectionStep(
            stage=stage,
            action="views_agreed_confirmed",
            detail=(
                "Both full-page Pass 1 and 3x zoomed price strip agreed on every price "
                "and satisfied all math invariants."
            ),
            changed_fields=[],
        )

    for helper in (_recover_missing_footer_charges, _correct_phantom_subtotal):
        recovered = helper(raw_receipt, pass2_numbers, scale_div, stage)
        if recovered is not None:
            return recovered

    return None, CorrectionStep(
        stage=stage,
        action="views_agreed_still_mismatched",
        detail="Both full-page and 3x zoomed strip agreed on prices; human check required.",
        changed_fields=[],
    )


def reconcile_multiview_prices(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
) -> tuple[ParsedReceipt | None, CorrectionStep]:
    """Resolve disputed line prices across Pass-1 and Pass-2 using exact math invariants.

    Args:
        raw_receipt: Pass-1 full-receipt parse result.
        pass2_numbers: Top-to-bottom numbers read from the 3x zoomed price column.

    Returns:
        Tuple of (uniquely reconciled ParsedReceipt or None, CorrectionStep audit entry).
    """
    n_items = len(raw_receipt.items)
    stage = "Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)"
    if n_items == 0 or len(pass2_numbers) < n_items:
        return None, CorrectionStep(
            stage=stage,
            action="insufficient_numbers",
            detail=(
                f"Zoomed strip returned {len(pass2_numbers)} numbers for {n_items} line items; "
                "kept Pass 1 for review."
            ),
            changed_fields=[],
        )

    scale_div = _detect_pass2_divisor(raw_receipt, pass2_numbers[:n_items])
    pass2_prices = [round_currency(num / scale_div) for num in pass2_numbers[:n_items]]
    disputed_indices: list[int] = []
    choices: list[list[float]] = []

    for idx, item in enumerate(raw_receipt.items):
        p1, p2 = round_currency(item.line_total), pass2_prices[idx]
        if abs(p1 - p2) > PRICE_EXACT_EPSILON:
            disputed_indices.append(idx)
            choices.append([p1, p2])
        else:
            choices.append([p1])

    if not disputed_indices:
        return _reconcile_agreed_views(raw_receipt, pass2_numbers, scale_div, stage)

    if len(disputed_indices) > MAX_DISPUTED_ITEMS_FOR_SEARCH:
        return None, CorrectionStep(
            stage=stage,
            action="too_many_disputed_items",
            detail=f"{len(disputed_indices)} items differed between Pass 1 and Pass 2.",
            changed_fields=[],
        )

    combos = [_apply_price_combo(raw_receipt, combo) for combo in itertools.product(*choices)]
    valid = [(cand, diffs) for cand, diffs in combos if audit_receipt(cand).passed]

    if len(valid) == 1:
        solved, changed_fields = valid[0]
        disputed_desc = ", ".join(
            f"item[{i + 1}] ({raw_receipt.items[i].line_total:.2f} vs {pass2_prices[i]:.2f})"
            for i in disputed_indices
        )
        sub_txt = f"{solved.subtotal:.2f}" if solved.subtotal is not None else "N/A"
        tot_txt = f"{solved.total:.2f}" if solved.total is not None else "N/A"
        return solved, CorrectionStep(
            stage=stage,
            action="unique_math_verified_correction",
            detail=(
                f"Disputed readings between Pass 1 and 3x zoomed strip: {disputed_desc}. "
                f"Exactly 1 combination satisfied subtotal ({sub_txt}) and "
                f"grand total ({tot_txt}) with zero invented digits."
            ),
            changed_fields=changed_fields,
        )

    if len(valid) == 0:
        # First check if Pass-1 items already match subtotal and only footer charges were omitted
        direct_footer = _recover_missing_footer_charges(
            raw_receipt,
            pass2_numbers,
            scale_div,
            stage,
        )
        if direct_footer is not None:
            return direct_footer
        partial = _try_partial_subtotal_recovery(
            raw_receipt,
            combos,
            pass2_numbers,
            scale_div,
            stage,
        )
        if partial is not None:
            return partial

    action = "ambiguous_multiple_solutions" if len(valid) > 1 else "no_exact_match_found"
    detail = (
        f"Found {len(valid)} valid combinations across disputed views; refusing to guess."
        if len(valid) > 1
        else f"Tested {2 ** len(disputed_indices)} combinations; none matched within "
        f"+/-{PRICE_ROUNDING_TOLERANCE:.2f}."
    )
    return None, CorrectionStep(stage=stage, action=action, detail=detail, changed_fields=[])
