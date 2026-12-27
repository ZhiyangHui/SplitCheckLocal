"""Local QVAC VisionPsy2-850M inference orchestrator over pooled async HTTP.

Sends normalized receipt images to a local llama-server OpenAI-compatible endpoint,
offloads CPU-bound Pillow operations to worker threads, and coordinates Pass-1 parsing
with deterministic audits and Pass-2A/2B multi-view reconciliation.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx
from PIL import Image

from backend.config import (
    DEFAULT_FOOTER_REDACT_START_RATIO,
    DEFAULT_REPEAT_PENALTY,
    GREEDY_TEMPERATURE,
    HEALTH_CHECK_TIMEOUT_SECONDS,
    LLAMA_SERVER_MODEL_ALIAS,
    MAX_CONCURRENT_INFERENCES,
    PASS1_MAX_TOKENS,
    PASS2_MAX_TOKENS,
    AppSettings,
    load_settings,
)
from backend.image_ops import (
    crop_and_enhance_price_column,
    encode_image_data_url,
    enhance_full_receipt_shadow_free,
    prepare_receipt_image,
)
from backend.math_audit import audit_receipt
from backend.privacy import detect_sensitive_tokens, redact_receipt_to_data_url
from backend.reconciler import (
    THOUSANDS_RATIO_MAX,
    THOUSANDS_RATIO_MIN,
    extract_json_block as _extract_json_block,
    is_suspect_inclusive_tax_hallucination as _is_suspect_inclusive_tax_hallucination,
    normalize_currency_code,
    parse_price_array as _parse_price_array,
    parse_receipt_payload as _parse_receipt_payload,
    parse_single_item as _parse_single_item,
    reconcile_hallucinated_inclusive_tax as _reconcile_hallucinated_inclusive_tax,
    reconcile_multiview_prices as _reconcile_multiview_prices,
    reconcile_qty_double_count as _reconcile_qty_double_count,
    reconcile_subtotal_copied_from_total as _reconcile_subtotal_copied_from_total,
    reconcile_tax_inclusive as _reconcile_tax_inclusive,
    reconcile_unit_price_copy_error as _reconcile_unit_price_copy_error,
)
from backend.schemas import (
    AnalyzeReceiptResponse,
    CorrectionStep,
    MathAuditReport,
    ParsedReceipt,
    PassTrace,
    PreprocessInfo,
    VisionServerHealth,
)

logger = logging.getLogger(__name__)

# Per-event-loop semaphore serializing GPU inference calls against local llama-server
_LOOP_SEMAPHORES: dict[int, asyncio.Semaphore] = {}


def _get_inference_semaphore() -> asyncio.Semaphore:
    """Return a concurrency semaphore bound to the active asyncio event loop."""
    loop_id = id(asyncio.get_running_loop())
    sem = _LOOP_SEMAPHORES.get(loop_id)
    if sem is None:
        sem = asyncio.Semaphore(MAX_CONCURRENT_INFERENCES)
        _LOOP_SEMAPHORES[loop_id] = sem
    return sem

# Pass-1 extraction prompt sent after the full receipt image
PASS1_PROMPT = (
    "Read this receipt carefully and return ONLY a single valid JSON object "
    "(no markdown fences, no commentary).\n\n"
    "Required JSON schema:\n"
    "{\n"
    '  "merchant": "string",\n'
    '  "currency": "USD or HKD or EUR or CNY etc.",\n'
    '  "date": "YYYY-MM-DD or null",\n'
    '  "items": [\n'
    "    {\n"
    '      "name": "item name without quantity prefix",\n'
    '      "quantity": 1,\n'
    '      "unit_price": 12.50,\n'
    '      "line_total": 12.50,\n'
    '      "confidence": "high | medium | low",\n'
    '      "visual_note": "null or brief note if blurry/stained/hard to read"\n'
    "    }\n"
    "  ],\n"
    '  "subtotal": 0.00,\n'
    '  "tax": 0.00,\n'
    '  "service_charge": 0.00,\n'
    '  "tip": 0.00,\n'
    '  "discount": 0.00,\n'
    '  "total": 0.00,\n'
    '  "image_quality": "clear | moderate | blurry_or_damaged",\n'
    '  "uncertainty_notes": ["list any faded, smudged, or blurry regions"]\n'
    "}\n\n"
    "Strict rules:\n"
    "- Extract every food/drink line item only (never put subtotal/tax/service/tip/discount/total "
    'inside "items").\n'
    "- Currency: use the primary 3-letter ISO code printed next to items/Total "
    "(HK$->HKD, US$->USD, Rp->IDR, CHF, EUR, GBP, JPY, RMB->CNY); "
    "ignore secondary exchange lines.\n"
    "- Numbers: write valid JSON numbers WITHOUT thousands separators (write 38000, NEVER "
    "38,000 or 38.000). Write plain numeric quantities (write 6, NEVER 6EA).\n"
    "- Total: NEVER compute total yourself by adding subtotal + tax. Copy the exact printed "
    "payable amount (Total / Nett Total / Amount Due / Balance Due) verbatim from the receipt.\n"
    "- Tax: copy added tax lines (Tax, VAT, GST, PB1, SST) into 'tax'. If GST/VAT/MwSt is "
    "marked 'Incl.'/'Inclusive' or shown only in a bottom tax summary table (already inside "
    "the printed Total/Nett Total), set tax=0.00.\n"
    '- "discount" must be positive (e.g., 20.00 if printed as -20.00); never put cash/card '
    "payment amounts into discount.\n"
    '- Multi-qty lines: if explicit "@ unit_price" is printed, compute line_total=qty*unit_price. '
    "If only ONE right-aligned price is printed ('2 PASTRY 24000'), it is ALREADY line_total "
    "(set unit_price=line_total/qty; do NOT multiply by qty again).\n"
    '- Mark blurry/stained prices confidence="low" with visual_note. Never invent hidden items.'
)

# Pass-2A prompt targeting only the 3x zoomed right-aligned price strip
PASS2_PRICE_COLUMN_PROMPT = (
    "Read EVERY price number from top to bottom in this zoomed, contrast-enhanced "
    "receipt price column.\n"
    "Inspect each digit carefully under blur "
    "(especially 0 vs 8, 3 vs 8, 5 vs 6, 1 vs 7, 2 vs 3).\n"
    "Remove thousands commas inside numbers (write 38000 instead of 38,000) and use '.' "
    "only for decimals.\n"
    "Return ONLY a JSON array of plain numbers in exact top-to-bottom order "
    "(no commentary or markdown), e.g. [18.80, 17.50, 17.20, 76.00, 6.46, 12.00, 94.46]."
)

__all__ = [
    "PASS1_PROMPT",
    "PASS2_PRICE_COLUMN_PROMPT",
    "analyze_receipt_image",
    "check_visionpsy_health",
    "normalize_currency_code",
    "_extract_json_block",
    "_parse_price_array",
    "_parse_single_item",
    "_reconcile_multiview_prices",
    "_reconcile_qty_double_count",
    "_reconcile_tax_inclusive",
]


async def _call_visionpsy(
    client: httpx.AsyncClient,
    img: Image.Image,
    prompt: str,
    settings: AppSettings,
    max_tokens: int = PASS1_MAX_TOKENS,
    img_fmt: str = "PNG",
) -> tuple[str, float]:
    """Send one image-first completion request over a shared local HTTP client.

    Args:
        client: Active httpx.AsyncClient for connection reuse across passes.
        img: PIL image to encode and place before the prompt text.
        prompt: Instruction text following the image block.
        settings: Runtime settings providing local llama-server base URL.
        max_tokens: Maximum output tokens allowed for the response.
        img_fmt: Image wire encoding ("JPEG" for fast full photos, "PNG" for sharp crops).

    Returns:
        Tuple of (raw assistant text, elapsed latency in milliseconds).
    """
    data_url = await asyncio.to_thread(encode_image_data_url, img, img_fmt)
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
    async with _get_inference_semaphore():
        response = await client.post(
            f"{settings.visionpsy_base_url}/v1/chat/completions",
            json=payload,
        )
    response.raise_for_status()
    body = response.json()

    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
    choice = body["choices"][0]["message"]
    content = (choice.get("content") or "").strip()
    if not content and choice.get("reasoning_content"):
        content = str(choice["reasoning_content"]).strip()
    return content, elapsed_ms


async def _run_pass2a_price_strip(
    client: httpx.AsyncClient,
    prepared_img: Image.Image,
    raw_receipt: ParsedReceipt,
    settings: AppSettings,
    check_inclusive_hallucination: bool = False,
) -> tuple[ParsedReceipt | None, CorrectionStep, PassTrace, str]:
    """Crop and re-read the right-aligned price strip, then reconcile against Pass 1.

    Args:
        client: Active HTTP client connected to local llama-server.
        prepared_img: Normalized receipt PIL image.
        raw_receipt: Pass-1 ParsedReceipt result.
        settings: Active runtime settings.
        check_inclusive_hallucination: When True, verify suspected tax-added totals visually.

    Returns:
        Tuple of (reconciled receipt or None, CorrectionStep, PassTrace, crop PNG data URL).
    """
    strip_img = await asyncio.to_thread(crop_and_enhance_price_column, prepared_img)
    crop_url = await asyncio.to_thread(encode_image_data_url, strip_img, "PNG")
    raw_text, lat_ms = await _call_visionpsy(
        client,
        strip_img,
        PASS2_PRICE_COLUMN_PROMPT,
        settings,
        PASS2_MAX_TOKENS,
        img_fmt="PNG",
    )
    trace = PassTrace(
        pass_name="Pass 2A - 3x Zoomed & Sharpened Price-Column Re-Read",
        prompt_used=PASS2_PRICE_COLUMN_PROMPT,
        raw_model_text=raw_text,
        latency_ms=lat_ms,
        image_variant="cropped_3x_enhanced_price_column",
    )

    try:
        clean_nums = _parse_price_array(raw_text)
        if check_inclusive_hallucination:
            reconciled, step = _reconcile_hallucinated_inclusive_tax(raw_receipt, clean_nums)
            return reconciled, step, trace, crop_url
        reconciled, step = _reconcile_multiview_prices(raw_receipt, clean_nums)
        return reconciled, step, trace, crop_url
    except ValueError as exc:
        logger.warning("Failed to parse Pass-2A zoomed price array: %s", exc)
        step = CorrectionStep(
            stage="Pass 2A (Zoomed Price-Column Re-Read)",
            action="parse_error",
            detail=f"Could not parse zoomed price list ({exc}); retained Pass 1.",
            changed_fields=[],
        )
        return None, step, trace, crop_url


async def _run_pass2b_shadow_fallback(
    client: httpx.AsyncClient,
    prepared_img: Image.Image,
    settings: AppSettings,
    pass1_total: float | None = None,
) -> tuple[ParsedReceipt | None, MathAuditReport | None, CorrectionStep, PassTrace]:
    """Run shadow-normalized full-receipt fallback when Pass 2A still fails math checks.

    Args:
        client: Active HTTP client connected to local llama-server.
        prepared_img: Normalized receipt PIL image.
        settings: Active runtime settings.
        pass1_total: Optional Pass-1 total used to reject 1000x scale collapses in Pass 2B.

    Returns:
        Tuple of (verified receipt or None, its audit or None, CorrectionStep, PassTrace).
    """
    shadow_free = await asyncio.to_thread(enhance_full_receipt_shadow_free, prepared_img)
    raw_text, lat_ms = await _call_visionpsy(
        client,
        shadow_free,
        PASS1_PROMPT,
        settings,
        PASS1_MAX_TOKENS,
        img_fmt="PNG",
    )
    trace = PassTrace(
        pass_name="Pass 2B - Shadow-Normalized Full-Receipt Fallback",
        prompt_used=PASS1_PROMPT,
        raw_model_text=raw_text,
        latency_ms=lat_ms,
        image_variant="shadow_normalized_full_receipt",
    )

    try:
        parsed = _extract_json_block(raw_text)
        if not isinstance(parsed, dict):
            raise ValueError("Pass 2B did not return a JSON object")
        cand = _parse_receipt_payload(parsed)
        cand, cand_audit, _ = _apply_deterministic_fixes(cand, audit_receipt(cand))
        # Reject 1000x scale collapses (e.g. Pass 1 read 118000, Pass 2B shrank to 118.0)
        if (
            pass1_total is not None
            and pass1_total > 0
            and cand.total is not None
            and cand.total > 0
        ):
            ratio = pass1_total / cand.total
            if THOUSANDS_RATIO_MIN <= ratio <= THOUSANDS_RATIO_MAX:
                step = CorrectionStep(
                    stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
                    action="rejected_scale_collapse",
                    detail=(
                        f"Rejected Pass-2B 1000x scale drop ({cand.total:.2f} vs "
                        f"Pass-1 {pass1_total:.2f}); flagged for human review."
                    ),
                    changed_fields=[],
                )
                return None, None, step, trace

        if cand_audit.passed and cand.items:
            step = CorrectionStep(
                stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
                action="adopted_shadow_free_pass",
                detail="Shadow-normalized full re-read passed every deterministic math invariant.",
                changed_fields=["Adopted verified shadow-normalized parse"],
            )
            return cand, cand_audit, step, trace

        step = CorrectionStep(
            stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
            action="kept_human_review",
            detail="Shadow-normalized fallback also failed math; flagged for human edit.",
            changed_fields=[],
        )
        return None, None, step, trace
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Pass-2B shadow-normalized parse failed: %s", exc)
        step = CorrectionStep(
            stage="Pass 2B (Shadow-Normalized Full-Receipt Fallback)",
            action="parse_error",
            detail=f"Shadow-normalized JSON parse failed ({exc}).",
            changed_fields=[],
        )
        return None, None, step, trace


def _apply_deterministic_fixes(
    receipt: ParsedReceipt,
    audit: MathAuditReport,
) -> tuple[ParsedReceipt, MathAuditReport, list[CorrectionStep]]:
    """Run zero-latency deterministic audits iteratively until no rule applies or math passes.

    Args:
        receipt: Raw Pass-1 ParsedReceipt.
        audit: Initial MathAuditReport for receipt.

    Returns:
        Tuple of (updated receipt, updated audit, list of applied CorrectionStep records).
    """
    current_receipt = receipt.model_copy(deep=True)
    current_audit = audit
    steps: list[CorrectionStep] = []
    reconcilers = (
        _reconcile_unit_price_copy_error,
        _reconcile_qty_double_count,
        _reconcile_tax_inclusive,
        _reconcile_subtotal_copied_from_total,
    )

    # Iterate at most twice so chaining (e.g. qty fix -> tax-inclusive fix) converges cleanly
    for _ in range(2):
        changed_in_round = False
        for reconciler in reconcilers:
            if current_audit.passed or not current_receipt.items:
                return current_receipt, current_audit, steps
            fixed, step = reconciler(current_receipt)
            if fixed is not None and step is not None:
                current_receipt = fixed
                current_audit = audit_receipt(current_receipt)
                steps.append(step)
                changed_in_round = True
        if not changed_in_round:
            break

    return current_receipt, current_audit, steps


async def _run_inference_pipeline(
    client: httpx.AsyncClient,
    prepared_img: Image.Image,
    active: AppSettings,
) -> tuple[
    ParsedReceipt,
    MathAuditReport,
    ParsedReceipt,
    MathAuditReport,
    bool,
    list[CorrectionStep],
    list[PassTrace],
    str | None,
    str,
]:
    """Execute Pass 1, deterministic audits, and optional Pass 2A/2B over one HTTP client.

    Args:
        client: Pooled httpx.AsyncClient connected to llama-server.
        prepared_img: Normalized receipt PIL image.
        active: Active runtime settings.

    Returns:
        Tuple of raw/final receipts and audits, Pass-2 flag, corrections, traces, crop URL,
        and raw Pass-1 text.
    """
    traces: list[PassTrace] = []
    pass2_crop_url: str | None = None

    raw_text_1, lat_1 = await _call_visionpsy(
        client,
        prepared_img,
        PASS1_PROMPT,
        active,
        PASS1_MAX_TOKENS,
        img_fmt="PNG",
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
        parsed_1 = _extract_json_block(raw_text_1)
        if not isinstance(parsed_1, dict):
            raise ValueError("Pass 1 did not return a JSON object")
        raw_receipt = _parse_receipt_payload(parsed_1)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse Pass-1 VisionPsy2 JSON output: %s", exc)
        raw_receipt = ParsedReceipt(
            merchant="Parse Failed",
            image_quality="blurry_or_damaged",
            uncertainty_notes=[f"Raw JSON parse error: {exc}"],
        )

    raw_audit = audit_receipt(raw_receipt)
    final_receipt, final_audit, corrections = _apply_deterministic_fixes(raw_receipt, raw_audit)

    suspect_inclusive_hallucination = (
        final_audit.passed and _is_suspect_inclusive_tax_hallucination(final_receipt)
    )
    trigger_pass2 = (
        not final_audit.passed
        or bool(final_audit.low_confidence_item_ids)
        or final_receipt.image_quality == "blurry_or_damaged"
        or suspect_inclusive_hallucination
    )
    if trigger_pass2 and final_receipt.items:
        rec_2a, step_2a, trace_2a, pass2_crop_url = await _run_pass2a_price_strip(
            client,
            prepared_img,
            final_receipt,
            active,
            check_inclusive_hallucination=suspect_inclusive_hallucination,
        )
        traces.append(trace_2a)
        corrections.append(step_2a)
        if rec_2a is not None:
            final_receipt = rec_2a
            final_audit = audit_receipt(final_receipt)
            if not final_audit.passed:
                final_receipt, final_audit, extra_steps = _apply_deterministic_fixes(
                    final_receipt,
                    final_audit,
                )
                corrections.extend(extra_steps)

        if not final_audit.passed:
            rec_2b, aud_2b, step_2b, trace_2b = await _run_pass2b_shadow_fallback(
                client,
                prepared_img,
                active,
                pass1_total=final_receipt.total,
            )
            traces.append(trace_2b)
            corrections.append(step_2b)
            if rec_2b is not None and aud_2b is not None:
                final_receipt = rec_2b
                final_audit = aud_2b

    return (
        raw_receipt,
        raw_audit,
        final_receipt,
        final_audit,
        trigger_pass2,
        corrections,
        traces,
        pass2_crop_url,
        raw_text_1,
    )


async def analyze_receipt_image(
    img: Image.Image,
    settings: AppSettings | None = None,
    rotate_clockwise_deg: int = 0,
    http_client: httpx.AsyncClient | None = None,
) -> AnalyzeReceiptResponse:
    """Normalize photo, run Pass-1 extraction, math audit, and optional Pass-2 reconciliation.

    Args:
        img: Raw receipt PIL image to analyze locally.
        settings: Optional injected AppSettings; loaded from environment if omitted.
        rotate_clockwise_deg: Optional clockwise rotation degrees (0, 90, 180, 270).
        http_client: Optional shared httpx.AsyncClient for connection pooling.

    Returns:
        AnalyzeReceiptResponse containing raw outputs, corrections, traces, and audit reports.
    """
    active = settings or load_settings()
    t_start = time.perf_counter()

    prepared_img, prep = await asyncio.to_thread(
        prepare_receipt_image,
        img,
        rotate_clockwise_deg,
    )
    preprocess_info = PreprocessInfo(
        original_width=prep.original_size[0],
        original_height=prep.original_size[1],
        processed_width=prep.processed_size[0],
        processed_height=prep.processed_size[1],
        exif_transposed=prep.exif_transposed,
        manual_rotation_deg=prep.manual_rotation_deg,
        deskew_angle_deg=prep.deskew_angle_deg,
        border_trimmed=prep.border_trimmed,
        resized=prep.resized,
    )

    if http_client is not None:
        result = await _run_inference_pipeline(http_client, prepared_img, active)
    else:
        async with httpx.AsyncClient(timeout=active.inference_timeout_s) as owned_client:
            result = await _run_inference_pipeline(owned_client, prepared_img, active)

    (
        raw_receipt,
        raw_audit,
        final_receipt,
        final_audit,
        trigger_pass2,
        corrections,
        traces,
        pass2_crop_url,
        raw_text_1,
    ) = result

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

    unresolved_tax_guard = any(
        c.action in {"inclusive_tax_check_inconclusive", "parse_error"}
        and "Inclusive-Tax" in c.stage
        for c in corrections
    ) or (
        trigger_pass2
        and _is_suspect_inclusive_tax_hallucination(final_receipt)
        and not any(c.action == "confirmed_additive_tax_on_receipt" for c in corrections)
    )
    redacted_url = await asyncio.to_thread(
        redact_receipt_to_data_url,
        prepared_img,
        DEFAULT_FOOTER_REDACT_START_RATIO,
        "blur",
    )
    return AnalyzeReceiptResponse(
        model_name=active.visionpsy_model_name,
        raw_receipt=raw_receipt,
        raw_audit=raw_audit,
        final_receipt=final_receipt,
        final_audit=final_audit,
        second_pass_triggered=trigger_pass2,
        auto_corrections=corrections,
        needs_human_review=(
            not final_audit.passed
            or bool(final_audit.low_confidence_item_ids)
            or unresolved_tax_guard
        ),
        traces=traces,
        pass2_crop_data_url=pass2_crop_url,
        redacted_preview_data_url=redacted_url,
        sensitive_fields=detect_sensitive_tokens(raw_text_1, final_receipt),
        preprocess=preprocess_info,
        total_latency_ms=round((time.perf_counter() - t_start) * 1000.0, 1),
    )


async def check_visionpsy_health(
    settings: AppSettings | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> VisionServerHealth:
    """Probe the local llama-server /health endpoint.

    Args:
        settings: Optional injected AppSettings; loaded from environment if omitted.
        http_client: Optional shared httpx.AsyncClient for connection reuse.

    Returns:
        VisionServerHealth reporting reachability and HTTP status.
    """
    active = settings or load_settings()
    try:
        if http_client is not None:
            response = await http_client.get(
                f"{active.visionpsy_base_url}/health",
                timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
            )
        else:
            async with httpx.AsyncClient(timeout=HEALTH_CHECK_TIMEOUT_SECONDS) as client:
                response = await client.get(f"{active.visionpsy_base_url}/health")
        return VisionServerHealth(
            ok=response.status_code == 200,
            status_code=response.status_code,
            url=active.visionpsy_base_url,
        )
    except httpx.HTTPError as exc:
        logger.warning("Local VisionPsy2 health check failed: %s", exc)
        return VisionServerHealth(ok=False, url=active.visionpsy_base_url, error=str(exc))
