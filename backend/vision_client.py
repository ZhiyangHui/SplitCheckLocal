"""Local QVAC VisionPsy2-850M client with multi-view zoomed crop and math reconciliation.

Communicates with a local llama-server OpenAI-compatible endpoint, parses structured
receipt JSON, and triggers a 3x zoomed price-column re-read whenever deterministic math
invariants or visual confidence checks fail.
"""

from __future__ import annotations

import itertools
import json
import logging
import re
import time
from typing import Any

import httpx
from PIL import Image

from backend.config import (
    DEFAULT_REPEAT_PENALTY,
    GREEDY_TEMPERATURE,
    HEALTH_CHECK_TIMEOUT_SECONDS,
    LLAMA_SERVER_MODEL_ALIAS,
    MAX_DISPUTED_ITEMS_FOR_SEARCH,
    PASS1_MAX_TOKENS,
    PASS2_MAX_TOKENS,
    PRICE_EXACT_EPSILON,
    PRICE_ROUNDING_TOLERANCE,
    AppSettings,
    load_settings,
)
from backend.image_ops import (
    crop_and_enhance_price_column,
    encode_image_data_url,
    enhance_full_receipt_shadow_free,
    prepare_receipt_image,
)
from backend.math_audit import audit_receipt, round_currency
from backend.privacy import detect_sensitive_tokens, redact_receipt_to_data_url
from backend.schemas import (
    AnalyzeReceiptResponse,
    CorrectionStep,
    ParsedReceipt,
    PassTrace,
    PreprocessInfo,
    ReceiptItem,
    VisionServerHealth,
)

logger = logging.getLogger(__name__)

# Pass-1 extraction prompt sent after the full receipt image
PASS1_PROMPT = """Read this receipt carefully and return ONLY a single valid JSON object (no markdown fences, no commentary).

Required JSON schema:
{
  "merchant": "string",
  "currency": "USD or HKD or EUR or CNY etc.",
  "date": "YYYY-MM-DD or null",
  "items": [
    {
      "name": "item name without quantity prefix",
      "quantity": 1,
      "unit_price": 12.50,
      "line_total": 12.50,
      "confidence": "high | medium | low",
      "visual_note": "null or brief note if blurry/stained/hard to read"
    }
  ],
  "subtotal": 0.00,
  "tax": 0.00,
  "service_charge": 0.00,
  "tip": 0.00,
  "discount": 0.00,
  "total": 0.00,
  "image_quality": "clear | moderate | blurry_or_damaged",
  "uncertainty_notes": ["list any faded, smudged, or blurry regions"]
}

Strict rules:
- Extract every line item shown on the receipt. Do NOT include subtotal, tax, service charge, tip, discount, or grand total inside "items".
- Normalize currency symbols into 3-letter ISO codes (e.g., HK$ -> HKD, US$ -> USD, RMB -> CNY, EUR, GBP, JPY, MOP).
- For bilingual or international receipts, keep the dish name concise and faithful, and map service fees or tea/table charges cleanly.
- "discount" must be a positive number (e.g., 20.00 if the receipt shows -20.00).
- If a line has "2x Item @ 5.50 ... 11.00", set quantity=2, unit_price=5.50, line_total=11.00.
- If a price digit is blurry, faded, or stained, set confidence="low" on that item and explain in visual_note. Never invent hidden items."""

# Pass-2 prompt targeting only the 3x zoomed right-aligned price strip
PASS2_PRICE_COLUMN_PROMPT = """Read EVERY price number from top to bottom in this zoomed, contrast-enhanced receipt price column.
Inspect each digit carefully under blur (especially 0 vs 8, 3 vs 8, 5 vs 6, 1 vs 7, 2 vs 3).
Return ONLY a JSON array of numbers in exact top-to-bottom order (do not include commentary or markdown), e.g. [18.80, 17.50, 17.20, 76.00, 6.46, 12.00, 94.46]."""

VALID_CONFIDENCE_LEVELS = {"high", "medium", "low"}
VALID_IMAGE_QUALITIES = {"clear", "moderate", "blurry_or_damaged"}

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
    "SGD$": "SGD",
    "S$": "SGD",
    "A$": "AUD",
    "C$": "CAD",
}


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
    if token == "\u00a5" or token == "\uffe5":
        return "CNY"
    if token == "\u20ac":
        return "EUR"
    if token == "\u00a3":
        return "GBP"
    return token[:6]


def _extract_json_block(raw_text: str) -> Any:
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
    if fence_match:
        return json.loads(fence_match.group(1))

    obj_start, obj_end = text.find("{"), text.rfind("}")
    arr_start, arr_end = text.find("["), text.rfind("]")
    if arr_start != -1 and (obj_start == -1 or arr_start < obj_start) and arr_end > arr_start:
        return json.loads(text[arr_start : arr_end + 1])

    if obj_start != -1 and obj_end > obj_start:
        return json.loads(text[obj_start : obj_end + 1])

    return json.loads(text)


def _to_float(val: Any, default: float | None = 0.0) -> float | None:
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

    cleaned = re.sub(r"[^0-9.\-]", "", str(val))
    if not cleaned or cleaned in {"-", ".", "-."}:
        return default

    try:
        return float(cleaned)
    except ValueError:
        return default


def _parse_receipt_payload(data: dict[str, Any]) -> ParsedReceipt:
    """Normalize a raw JSON dictionary from VisionPsy2 into a validated ParsedReceipt.

    Args:
        data: Decoded Pass-1 JSON object.

    Returns:
        Validated ParsedReceipt with stable item IDs and positive discount magnitude.
    """
    raw_items = data.get("items") or []
    items: list[ReceiptItem] = []

    for idx, entry in enumerate(raw_items, start=1):
        if not isinstance(entry, dict):
            continue

        name = str(entry.get("name") or f"Item {idx}").strip()
        qty = _to_float(entry.get("quantity"), 1.0)
        if qty is None or qty <= 0:
            qty = 1.0

        unit_price = _to_float(entry.get("unit_price"), None)
        line_total = _to_float(entry.get("line_total"), None)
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

        items.append(
            ReceiptItem(
                id=f"item_{idx}",
                name=name,
                quantity=qty,
                unit_price=round_currency(unit_price) if unit_price is not None else None,
                line_total=round_currency(line_total),
                confidence=conf,  # type: ignore[arg-type]
                visual_note=clean_note,
            )
        )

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
        subtotal=_to_float(data.get("subtotal"), None),
        tax=_to_float(data.get("tax"), 0.0) or 0.0,
        service_charge=_to_float(data.get("service_charge"), 0.0) or 0.0,
        tip=_to_float(data.get("tip"), 0.0) or 0.0,
        discount=abs(_to_float(data.get("discount"), 0.0) or 0.0),
        total=_to_float(data.get("total"), None),
        image_quality=img_quality,  # type: ignore[arg-type]
        uncertainty_notes=notes,
    )


async def _call_visionpsy(
    img: Image.Image,
    prompt: str,
    settings: AppSettings,
    max_tokens: int = PASS1_MAX_TOKENS,
) -> tuple[str, float]:
    """Send a single image-first completion request to the local llama-server endpoint.

    Args:
        img: PIL image to encode and place before the prompt text.
        prompt: Instruction text following the image block.
        settings: Injected runtime configuration holding base URL and timeout.
        max_tokens: Maximum output tokens allowed for the response.

    Returns:
        Tuple of (raw assistant text, elapsed latency in milliseconds).

    Raises:
        httpx.HTTPError: If the local llama-server request fails or times out.
    """
    data_url = encode_image_data_url(img, fmt="PNG")
    # VisionPsy2 requires image content before text and non-thinking template mode
    payload = {
        "model": LLAMA_SERVER_MODEL_ALIAS,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "temperature": GREEDY_TEMPERATURE,
        "repeat_penalty": DEFAULT_REPEAT_PENALTY,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    t_start = time.perf_counter()
    async with httpx.AsyncClient(timeout=settings.inference_timeout_s) as client:
        response = await client.post(
            f"{settings.visionpsy_base_url}/v1/chat/completions",
            json=payload,
        )
        response.raise_for_status()
        body = response.json()

    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
    choice = body["choices"][0]["message"]
    content = (choice.get("content") or "").strip()

    # Fallback if a server build routes output to reasoning_content despite template kwargs
    if not content and choice.get("reasoning_content"):
        content = str(choice["reasoning_content"]).strip()

    return content, elapsed_ms


def _reconcile_multiview_prices(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
) -> tuple[ParsedReceipt | None, CorrectionStep]:
    """Resolve disputed line prices across Pass-1 and Pass-2 using exact math invariants.

    Searches only combinations of values directly observed by VisionPsy2-850M in Pass 1
    or Pass 2 so no ungrounded digits are ever invented.

    Args:
        raw_receipt: Pass-1 full-receipt parse result.
        pass2_numbers: Top-to-bottom numbers read from the 3x zoomed price column.

    Returns:
        Tuple of (uniquely reconciled ParsedReceipt or None, CorrectionStep audit entry).
    """
    n_items = len(raw_receipt.items)
    if n_items == 0 or len(pass2_numbers) < n_items:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="insufficient_numbers",
            detail=(
                f"Zoomed strip returned {len(pass2_numbers)} numbers for {n_items} line items; "
                "kept Pass 1 for review."
            ),
            changed_fields=[],
        )

    pass2_item_prices = [round_currency(num) for num in pass2_numbers[:n_items]]
    disputed_indices: list[int] = []
    choices_per_item: list[list[float]] = []

    for idx, item in enumerate(raw_receipt.items):
        p1 = round_currency(item.line_total)
        p2 = pass2_item_prices[idx]
        if abs(p1 - p2) > PRICE_EXACT_EPSILON:
            disputed_indices.append(idx)
            choices_per_item.append([p1, p2])
        else:
            choices_per_item.append([p1])

    if not disputed_indices:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="views_agreed_still_mismatched",
            detail=(
                "Both full-page and 3x zoomed price strip agreed on every item price, "
                "yet math still fails; human check required."
            ),
            changed_fields=[],
        )

    if len(disputed_indices) > MAX_DISPUTED_ITEMS_FOR_SEARCH:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="too_many_disputed_items",
            detail=(
                f"{len(disputed_indices)} items differed between Pass 1 and Pass 2; "
                "flagging for human review."
            ),
            changed_fields=[],
        )

    valid_solutions: list[tuple[ParsedReceipt, list[str]]] = []
    for combo in itertools.product(*choices_per_item):
        candidate = raw_receipt.model_copy(deep=True)
        changed: list[str] = []

        for idx, chosen_price in enumerate(combo):
            orig_item = candidate.items[idx]
            if abs(orig_item.line_total - chosen_price) <= PRICE_EXACT_EPSILON:
                continue

            old_val = orig_item.line_total
            orig_item.line_total = chosen_price
            if orig_item.quantity > 0:
                orig_item.unit_price = round_currency(chosen_price / orig_item.quantity)
            orig_item.confidence = "medium"
            orig_item.visual_note = (
                f"Auto-corrected from Pass-1 {old_val:.2f} -> Pass-2 zoomed crop "
                f"{chosen_price:.2f} (verified by subtotal/total math invariant)"
            )
            changed.append(
                f"{orig_item.name}: {old_val:.2f} -> {chosen_price:.2f} (from 3x zoomed strip)"
            )

        if audit_receipt(candidate).passed:
            valid_solutions.append((candidate, changed))

    if len(valid_solutions) == 1:
        solved_receipt, changed_fields = valid_solutions[0]
        disputed_desc = ", ".join(
            f"item[{idx + 1}] ({raw_receipt.items[idx].line_total:.2f} vs "
            f"{pass2_item_prices[idx]:.2f})"
            for idx in disputed_indices
        )
        return solved_receipt, CorrectionStep(
            stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
            action="unique_math_verified_correction",
            detail=(
                f"Disputed readings between full-page Pass 1 and 3x zoomed price strip: "
                f"{disputed_desc}. Exactly 1 combination satisfied both subtotal "
                f"({solved_receipt.subtotal:.2f}) and grand total ({solved_receipt.total:.2f}) "
                "invariants with zero invented digits."
            ),
            changed_fields=changed_fields,
        )

    if len(valid_solutions) > 1:
        return None, CorrectionStep(
            stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
            action="ambiguous_multiple_solutions",
            detail=(
                f"Found {len(valid_solutions)} valid combinations across disputed views; "
                "refusing to guess and requiring human confirmation."
            ),
            changed_fields=[],
        )

    return None, CorrectionStep(
        stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
        action="no_exact_match_found",
        detail=(
            f"Tested {2 ** len(disputed_indices)} combinations from Pass-1 and Pass-2 readings; "
            f"none satisfied invariants within +/-{PRICE_ROUNDING_TOLERANCE:.2f}."
        ),
        changed_fields=[],
    )


async def analyze_receipt_image(
    img: Image.Image,
    settings: AppSettings | None = None,
    rotate_clockwise_deg: int = 0,
) -> AnalyzeReceiptResponse:
    """Normalize photo, run Pass-1 extraction, math audit, and optional Pass-2 reconciliation.

    Args:
        img: Raw receipt PIL image to analyze locally.
        settings: Optional injected AppSettings; loaded from environment if omitted.
        rotate_clockwise_deg: Optional clockwise rotation degrees (0, 90, 180, 270).

    Returns:
        AnalyzeReceiptResponse containing raw outputs, corrections, traces, and audit reports.
    """
    active_settings = settings or load_settings()
    t_start = time.perf_counter()
    traces: list[PassTrace] = []
    corrections: list[CorrectionStep] = []
    pass2_crop_url: str | None = None

    # Normalize smartphone EXIF rotation, desk margins, and oversized resolutions first
    prepared_img, prep_summary = prepare_receipt_image(
        img,
        rotate_clockwise_deg=rotate_clockwise_deg,
    )
    preprocess_info = PreprocessInfo(
        original_width=prep_summary.original_size[0],
        original_height=prep_summary.original_size[1],
        processed_width=prep_summary.processed_size[0],
        processed_height=prep_summary.processed_size[1],
        exif_transposed=prep_summary.exif_transposed,
        manual_rotation_deg=prep_summary.manual_rotation_deg,
        border_trimmed=prep_summary.border_trimmed,
        resized=prep_summary.resized,
    )

    raw_text_1, lat_1 = await _call_visionpsy(
        prepared_img,
        PASS1_PROMPT,
        active_settings,
        PASS1_MAX_TOKENS,
    )
    traces.append(
        PassTrace(
            pass_name="Pass 1 - Full Receipt Extraction",
            prompt_used=PASS1_PROMPT,
            raw_model_text=raw_text_1,
            latency_ms=lat_1,
            image_variant="original_full_receipt",
        )
    )

    try:
        parsed_dict_1 = _extract_json_block(raw_text_1)
        if not isinstance(parsed_dict_1, dict):
            raise ValueError("Pass 1 did not return a JSON object")
        raw_receipt = _parse_receipt_payload(parsed_dict_1)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse Pass-1 VisionPsy2 JSON output: %s", exc)
        raw_receipt = ParsedReceipt(
            merchant="Parse Failed",
            image_quality="blurry_or_damaged",
            uncertainty_notes=[f"Raw JSON parse error: {exc}"],
        )

    raw_audit = audit_receipt(raw_receipt)
    final_receipt = raw_receipt.model_copy(deep=True)
    final_audit = raw_audit

    should_trigger_pass2 = (
        not raw_audit.passed
        or bool(raw_audit.low_confidence_item_ids)
        or raw_receipt.image_quality == "blurry_or_damaged"
    )

    if should_trigger_pass2 and raw_receipt.items:
        strip_img = crop_and_enhance_price_column(prepared_img)
        pass2_crop_url = encode_image_data_url(strip_img, fmt="PNG")
        raw_text_2, lat_2 = await _call_visionpsy(
            strip_img,
            PASS2_PRICE_COLUMN_PROMPT,
            active_settings,
            PASS2_MAX_TOKENS,
        )
        traces.append(
            PassTrace(
                pass_name="Pass 2A - 3x Zoomed & Sharpened Price-Column Re-Read",
                prompt_used=PASS2_PRICE_COLUMN_PROMPT,
                raw_model_text=raw_text_2,
                latency_ms=lat_2,
                image_variant="cropped_3x_enhanced_price_column",
            )
        )

        try:
            parsed_nums = _extract_json_block(raw_text_2)
            if not isinstance(parsed_nums, list):
                raise ValueError("Pass 2A did not return a JSON array of numbers")
            clean_nums = [v for v in (_to_float(x, None) for x in parsed_nums) if v is not None]
            reconciled, step = _reconcile_multiview_prices(raw_receipt, clean_nums)
            corrections.append(step)
            if reconciled is not None:
                final_receipt = reconciled
                final_audit = audit_receipt(final_receipt)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Failed to parse Pass-2A zoomed price array: %s", exc)
            corrections.append(
                CorrectionStep(
                    stage="Pass 2A (Zoomed Price-Column Re-Read)",
                    action="parse_error",
                    detail=(
                        f"Could not parse zoomed price list ({exc}); "
                        "retained Pass 1 for fallback or review."
                    ),
                    changed_fields=[],
                )
            )

        # Pass 2B fallback: if math still fails, try a shadow-normalized full receipt re-read
        if not final_audit.passed:
            shadow_free = enhance_full_receipt_shadow_free(prepared_img)
            raw_text_2b, lat_2b = await _call_visionpsy(
                shadow_free,
                PASS1_PROMPT,
                active_settings,
                PASS1_MAX_TOKENS,
            )
            traces.append(
                PassTrace(
                    pass_name="Pass 2B - Shadow-Normalized Full-Receipt Fallback",
                    prompt_used=PASS1_PROMPT,
                    raw_model_text=raw_text_2b,
                    latency_ms=lat_2b,
                    image_variant="shadow_normalized_full_receipt",
                )
            )
            try:
                parsed_2b = _extract_json_block(raw_text_2b)
                if not isinstance(parsed_2b, dict):
                    raise ValueError("Pass 2B did not return a JSON object")
                cand_2b = _parse_receipt_payload(parsed_2b)
                audit_2b = audit_receipt(cand_2b)
                if audit_2b.passed and cand_2b.items:
                    final_receipt = cand_2b
                    final_audit = audit_2b
                    corrections.append(
                        CorrectionStep(
                            stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
                            action="adopted_shadow_free_pass",
                            detail=(
                                "Shadow-normalized full re-read passed every deterministic "
                                "math invariant."
                            ),
                            changed_fields=["Adopted verified shadow-normalized parse"],
                        )
                    )
                else:
                    corrections.append(
                        CorrectionStep(
                            stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
                            action="kept_human_review",
                            detail=(
                                "Shadow-normalized fallback also failed math invariants; "
                                "refusing to hallucinate digits and flagging for human edit."
                            ),
                            changed_fields=[],
                        )
                    )
            except (json.JSONDecodeError, ValueError) as exc:
                logger.warning("Pass-2B shadow-normalized parse failed: %s", exc)

    # Fill an omitted subtotal directly from verified item totals
    if final_receipt.subtotal is None and final_receipt.items:
        computed_sub = final_audit.computed_items_sum
        final_receipt.subtotal = computed_sub
        final_audit = audit_receipt(final_receipt)
        corrections.append(
            CorrectionStep(
                stage="Deterministic Subtotal Fill",
                action="filled_missing_subtotal",
                detail=f"Filled missing subtotal from item sum ({computed_sub:.2f}).",
                changed_fields=[f"subtotal: None -> {computed_sub:.2f}"],
            )
        )

    needs_human_review = not final_audit.passed or bool(final_audit.low_confidence_item_ids)
    sensitive_fields = detect_sensitive_tokens(raw_text_1, final_receipt)
    redacted_preview_url = redact_receipt_to_data_url(prepared_img, mode="blur")
    total_ms = round((time.perf_counter() - t_start) * 1000.0, 1)

    return AnalyzeReceiptResponse(
        model_name=active_settings.visionpsy_model_name,
        raw_receipt=raw_receipt,
        raw_audit=raw_audit,
        final_receipt=final_receipt,
        final_audit=final_audit,
        second_pass_triggered=should_trigger_pass2,
        auto_corrections=corrections,
        needs_human_review=needs_human_review,
        traces=traces,
        pass2_crop_data_url=pass2_crop_url,
        redacted_preview_data_url=redacted_preview_url,
        sensitive_fields=sensitive_fields,
        preprocess=preprocess_info,
        total_latency_ms=total_ms,
    )


async def check_visionpsy_health(settings: AppSettings | None = None) -> VisionServerHealth:
    """Probe the local llama-server /health endpoint.

    Args:
        settings: Optional injected AppSettings; loaded from environment if omitted.

    Returns:
        VisionServerHealth reporting reachability and HTTP status.
    """
    active_settings = settings or load_settings()
    try:
        async with httpx.AsyncClient(timeout=HEALTH_CHECK_TIMEOUT_SECONDS) as client:
            response = await client.get(f"{active_settings.visionpsy_base_url}/health")
            return VisionServerHealth(
                ok=response.status_code == 200,
                status_code=response.status_code,
                url=active_settings.visionpsy_base_url,
            )
    except httpx.HTTPError as exc:
        logger.warning("Local VisionPsy2 health check failed: %s", exc)
        return VisionServerHealth(
            ok=False,
            url=active_settings.visionpsy_base_url,
            error=str(exc),
        )
