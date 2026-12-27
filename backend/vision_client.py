"""Local QVAC VisionPsy2-850M client (via llama-server) with multi-view zoomed crop & math reconciliation."""

from __future__ import annotations

import base64
import io
import itertools
import json
import os
import re
import time
from typing import Any

import httpx
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from backend.math_audit import TOLERANCE, audit_receipt, round2
from backend.schemas import (
    AnalyzeReceiptResponse,
    CorrectionStep,
    ParsedReceipt,
    PassTrace,
    ReceiptItem,
)

VISIONPSY_BASE_URL = os.getenv("VISIONPSY_BASE_URL", "http://127.0.0.1:8081")
VISIONPSY_MODEL_NAME = os.getenv("VISIONPSY_MODEL_NAME", "qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)")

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
- "discount" must be a positive number (e.g., 20.00 if the receipt shows -20.00).
- If a line has "2x Item @ 5.50 ... 11.00", set quantity=2, unit_price=5.50, line_total=11.00.
- If a price digit is blurry, faded, or stained, set confidence="low" on that item and explain in visual_note. Never invent hidden items."""

PASS2_PRICE_COLUMN_PROMPT = """Read EVERY price number from top to bottom in this zoomed, contrast-enhanced receipt price column.
Inspect each digit carefully under blur (especially 0 vs 8, 3 vs 8, 5 vs 6, 1 vs 7, 2 vs 3).
Return ONLY a JSON array of numbers in exact top-to-bottom order (do not include commentary or markdown), e.g. [18.80, 17.50, 17.20, 76.00, 6.46, 12.00, 94.46]."""


def _encode_image_data_url(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format=fmt)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    mime = "image/png" if fmt.upper() == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


def crop_and_enhance_price_column(img: Image.Image) -> Image.Image:
    """Crop the right-aligned price column, upscale 3x, boost contrast, and sharpen blurry strokes."""
    w, h = img.size
    strip = img.crop((int(w * 0.65), int(h * 0.20), int(w * 0.97), int(h * 0.85)))
    gray = ImageOps.grayscale(strip)
    auto = ImageOps.autocontrast(gray, cutoff=2)
    scale = 3.0 if auto.width < 320 else 2.0
    upscaled = auto.resize((int(auto.width * scale), int(auto.height * scale)), Image.Resampling.LANCZOS)
    sharpened = upscaled.filter(ImageFilter.UnsharpMask(radius=2.5, percent=220, threshold=2))
    boosted = ImageEnhance.Contrast(sharpened).enhance(1.6)
    return boosted.convert("RGB")


def _extract_json_block(raw_text: str) -> Any:
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\{\[].*?[\}\]])\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        obj_start, obj_end = text.find("{"), text.rfind("}")
        arr_start, arr_end = text.find("["), text.rfind("]")
        if arr_start != -1 and (obj_start == -1 or arr_start < obj_start) and arr_end > arr_start:
            text = text[arr_start : arr_end + 1]
        elif obj_start != -1 and obj_end > obj_start:
            text = text[obj_start : obj_end + 1]
    return json.loads(text)


def _to_float(val: Any, default: float | None = 0.0) -> float | None:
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
            line_total = round2(qty * unit_price)
        if line_total is None:
            line_total = 0.0
        if unit_price is None and qty > 0:
            unit_price = round2(line_total / qty)

        conf = str(entry.get("confidence") or "high").lower()
        if conf not in {"high", "medium", "low"}:
            conf = "medium"

        vnote = entry.get("visual_note")
        if vnote is not None:
            vnote = str(vnote).strip() or None

        items.append(
            ReceiptItem(
                id=f"item_{idx}",
                name=name,
                quantity=qty,
                unit_price=round2(unit_price) if unit_price is not None else None,
                line_total=round2(line_total),
                confidence=conf,  # type: ignore[arg-type]
                visual_note=vnote,
            )
        )

    img_quality = str(data.get("image_quality") or "clear").lower()
    if img_quality not in {"clear", "moderate", "blurry_or_damaged"}:
        img_quality = "moderate"

    notes = data.get("uncertainty_notes") or []
    if isinstance(notes, str):
        notes = [notes] if notes.strip() else []
    notes = [str(n).strip() for n in notes if str(n).strip()]

    return ParsedReceipt(
        merchant=str(data.get("merchant") or "Unknown Merchant").strip(),
        currency=str(data.get("currency") or "USD").strip().upper(),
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


async def _call_visionpsy(img: Image.Image, prompt: str, max_tokens: int = 1536) -> tuple[str, float]:
    """Call local llama-server OpenAI-compatible endpoint with image BEFORE text."""
    data_url = _encode_image_data_url(img, fmt="PNG")
    payload = {
        "model": "VisionPsy2-850M",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "temperature": 0.0,
        "repeat_penalty": 1.0,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{VISIONPSY_BASE_URL}/v1/chat/completions", json=payload)
        resp.raise_for_status()
        body = resp.json()
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    choice = body["choices"][0]["message"]
    content = (choice.get("content") or "").strip()
    if not content and choice.get("reasoning_content"):
        content = str(choice["reasoning_content"]).strip()
    return content, elapsed_ms


def _reconcile_multiview_prices(
    raw_receipt: ParsedReceipt,
    pass2_numbers: list[float],
) -> tuple[ParsedReceipt | None, CorrectionStep]:
    """
    Cross-pass deterministic reconciler:
    Given Pass-1 item prices and Pass-2 zoomed price-column numbers (both directly read by VisionPsy2-850M),
    identify disputed line items where Pass 1 != Pass 2, and search ONLY the combinations of actually
    observed VisionPsy2 values for a UNIQUE combination that satisfies every math invariant.
    Never invents numbers that VisionPsy2 did not observe.
    """
    n_items = len(raw_receipt.items)
    if n_items == 0 or len(pass2_numbers) < n_items:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="insufficient_numbers",
            detail=f"Zoomed strip returned {len(pass2_numbers)} numbers for {n_items} line items; kept Pass 1 for review.",
            changed_fields=[],
        )

    pass2_item_prices = [round2(x) for x in pass2_numbers[:n_items]]
    disputed_indices: list[int] = []
    choices_per_item: list[list[float]] = []

    for idx, item in enumerate(raw_receipt.items):
        p1 = round2(item.line_total)
        p2 = pass2_item_prices[idx]
        if abs(p1 - p2) > 0.005:
            disputed_indices.append(idx)
            choices_per_item.append([p1, p2])
        else:
            choices_per_item.append([p1])

    if not disputed_indices:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="views_agreed_still_mismatched",
            detail="Both full-page and 3x zoomed price strip agreed on every item price, yet math still fails; human check required.",
            changed_fields=[],
        )

    if len(disputed_indices) > 10:
        return None, CorrectionStep(
            stage="Pass 2 (Zoomed Price-Column Reconciliation)",
            action="too_many_disputed_items",
            detail=f"{len(disputed_indices)} items differed between Pass 1 and Pass 2; flagging for human review.",
            changed_fields=[],
        )

    # Search exact combinations using ONLY observed Pass-1 / Pass-2 readings
    valid_solutions: list[tuple[ParsedReceipt, list[str]]] = []
    for combo in itertools.product(*choices_per_item):
        candidate = raw_receipt.model_copy(deep=True)
        changed: list[str] = []
        for idx, chosen_price in enumerate(combo):
            orig_item = candidate.items[idx]
            if abs(orig_item.line_total - chosen_price) > 0.005:
                old_val = orig_item.line_total
                orig_item.line_total = chosen_price
                if orig_item.quantity > 0:
                    orig_item.unit_price = round2(chosen_price / orig_item.quantity)
                orig_item.confidence = "medium"
                orig_item.visual_note = (
                    f"Auto-corrected from Pass-1 {old_val:.2f} -> Pass-2 zoomed crop {chosen_price:.2f} "
                    f"(verified by subtotal/total math invariant)"
                )
                changed.append(f"{orig_item.name}: {old_val:.2f} -> {chosen_price:.2f} (from 3x zoomed strip)")

        # Check if subtotal & grand total invariants BOTH pass cleanly
        audit = audit_receipt(candidate)
        if audit.passed:
            valid_solutions.append((candidate, changed))

    if len(valid_solutions) == 1:
        solved_receipt, changed_fields = valid_solutions[0]
        disputed_desc = ", ".join(
            f"item[{i+1}] ({raw_receipt.items[i].line_total:.2f} vs {pass2_item_prices[i]:.2f})"
            for i in disputed_indices
        )
        return solved_receipt, CorrectionStep(
            stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
            action="unique_math_verified_correction",
            detail=(
                f"Disputed readings between full-page Pass 1 and 3x zoomed price strip: {disputed_desc}. "
                f"Exactly 1 combination satisfied both subtotal ({solved_receipt.subtotal:.2f}) and "
                f"grand total ({solved_receipt.total:.2f}) invariants with zero invented digits."
            ),
            changed_fields=changed_fields,
        )

    if len(valid_solutions) > 1:
        return None, CorrectionStep(
            stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
            action="ambiguous_multiple_solutions",
            detail=f"Found {len(valid_solutions)} valid combinations across disputed views; refusing to guess and requiring human confirmation.",
            changed_fields=[],
        )

    return None, CorrectionStep(
        stage="Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)",
        action="no_exact_match_found",
        detail=(
            f"Tested {2 ** len(disputed_indices)} combinations from Pass-1 and Pass-2 readings; "
            f"none satisfied the subtotal/total invariant within +/-{TOLERANCE:.2f}. Flagged for human edit."
        ),
        changed_fields=[],
    )


async def analyze_receipt_image(img: Image.Image) -> AnalyzeReceiptResponse:
    """Run Pass-1 local VisionPsy2 extraction, math audit, and optional Pass-2 zoomed-crop reconciliation."""
    t_start = time.perf_counter()
    traces: list[PassTrace] = []
    corrections: list[CorrectionStep] = []
    pass2_crop_url: str | None = None

    raw_text_1, lat_1 = await _call_visionpsy(img, PASS1_PROMPT)
    traces.append(
        PassTrace(
            pass_name="Pass 1 — Full Receipt Extraction",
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
    except Exception as exc:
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
        strip_img = crop_and_enhance_price_column(img)
        pass2_crop_url = _encode_image_data_url(strip_img, fmt="PNG")
        raw_text_2, lat_2 = await _call_visionpsy(strip_img, PASS2_PRICE_COLUMN_PROMPT, max_tokens=256)
        traces.append(
            PassTrace(
                pass_name="Pass 2 — 3x Zoomed & Sharpened Price-Column Re-Read",
                prompt_used=PASS2_PRICE_COLUMN_PROMPT,
                raw_model_text=raw_text_2,
                latency_ms=lat_2,
                image_variant="cropped_3x_enhanced_price_column",
            )
        )

        try:
            parsed_nums = _extract_json_block(raw_text_2)
            if not isinstance(parsed_nums, list):
                raise ValueError("Pass 2 did not return a JSON array of numbers")
            clean_nums = [v for v in (_to_float(x, None) for x in parsed_nums) if v is not None]
            reconciled, step = _reconcile_multiview_prices(raw_receipt, clean_nums)
            corrections.append(step)
            if reconciled is not None:
                final_receipt = reconciled
                final_audit = audit_receipt(final_receipt)
        except Exception as exc:
            corrections.append(
                CorrectionStep(
                    stage="Pass 2 (Zoomed Price-Column Re-Read)",
                    action="parse_error",
                    detail=f"Could not parse zoomed price list ({exc}); retained Pass 1 for human review.",
                    changed_fields=[],
                )
            )

    # Safe deterministic fill if subtotal was omitted on receipt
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

    # Only require blocking human review if hard math errors or low-confidence items remain
    needs_human_review = not final_audit.passed or bool(final_audit.low_confidence_item_ids)
    total_ms = round((time.perf_counter() - t_start) * 1000.0, 1)

    return AnalyzeReceiptResponse(
        model_name=VISIONPSY_MODEL_NAME,
        raw_receipt=raw_receipt,
        raw_audit=raw_audit,
        final_receipt=final_receipt,
        final_audit=final_audit,
        second_pass_triggered=should_trigger_pass2,
        auto_corrections=corrections,
        needs_human_review=needs_human_review,
        traces=traces,
        pass2_crop_data_url=pass2_crop_url,
        total_latency_ms=total_ms,
    )


async def check_visionpsy_health() -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{VISIONPSY_BASE_URL}/health")
            return {"ok": r.status_code == 200, "status_code": r.status_code, "url": VISIONPSY_BASE_URL}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "url": VISIONPSY_BASE_URL}
