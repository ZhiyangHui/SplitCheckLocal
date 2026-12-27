"""Reproducible Track 01 evaluation runner: evaluates all 3 sample receipts and generates RESULTS.md."""

from __future__ import annotations

import asyncio
import json
import platform
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.math_audit import round2
from backend.schemas import AnalyzeReceiptResponse, ParsedReceipt
from backend.vision_client import VISIONPSY_MODEL_NAME, analyze_receipt_image

SAMPLES_DIR = ROOT_DIR / "samples"
EVAL_DIR = ROOT_DIR / "eval"


def _get_device_info() -> str:
    chip = platform.processor() or platform.machine()
    try:
        out = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        if out:
            chip = out
    except Exception:
        pass
    mem_gb = ""
    try:
        mem_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
        mem_gb = f", {mem_bytes // (1024**3)} GB Unified Memory"
    except Exception:
        pass
    return f"{chip}{mem_gb} ({platform.system()} {platform.release()})"


def _compare_to_expected(receipt: ParsedReceipt, expected: dict) -> dict:
    exp_items = expected["items"]
    item_count_match = len(receipt.items) == len(exp_items)

    matched_item_prices = 0
    for idx, exp_it in enumerate(exp_items):
        if idx < len(receipt.items):
            if abs(receipt.items[idx].line_total - exp_it["line_total"]) <= 0.01:
                matched_item_prices += 1

    subtotal_exact = (
        receipt.subtotal is not None and abs(receipt.subtotal - expected["subtotal"]) <= 0.01
    )
    total_exact = receipt.total is not None and abs(receipt.total - expected["total"]) <= 0.01
    extras_exact = (
        abs(receipt.tax - expected["tax"]) <= 0.01
        and abs(receipt.service_charge - expected["service_charge"]) <= 0.01
        and abs(receipt.tip - expected["tip"]) <= 0.01
        and abs(receipt.discount - expected["discount"]) <= 0.01
    )
    exact_match = item_count_match and matched_item_prices == len(exp_items) and subtotal_exact and total_exact and extras_exact

    return {
        "exact_match": exact_match,
        "item_count_match": item_count_match,
        "matched_item_prices": f"{matched_item_prices}/{len(exp_items)}",
        "subtotal_exact": subtotal_exact,
        "extras_exact": extras_exact,
        "total_exact": total_exact,
    }


def _format_receipt_table(r: ParsedReceipt) -> str:
    lines = [
        f"- **Merchant:** {r.merchant} | **Currency:** {r.currency} | **Image Quality Flag:** `{r.image_quality}`",
        "",
        "| # | Item | Qty | Unit Price | Line Total | Confidence | Note |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for idx, it in enumerate(r.items, start=1):
        up = f"{it.unit_price:.2f}" if it.unit_price is not None else "-"
        note = it.visual_note or "-"
        lines.append(f"| {idx} | {it.name} | {it.quantity:g} | {up} | {it.line_total:.2f} | `{it.confidence}` | {note} |")
    lines.append("")
    lines.append(
        f"- **Totals:** Subtotal=`{r.subtotal}` | Tax=`{r.tax:.2f}` | Service=`{r.service_charge:.2f}` | "
        f"Tip=`{r.tip:.2f}` | Discount=`-{r.discount:.2f}` | **Grand Total=`{r.total}`**"
    )
    return "\n".join(lines)


def _format_expected_table(exp: dict) -> str:
    lines = [
        f"- **Merchant:** {exp['merchant']} | **Currency:** {exp['currency']}",
        "",
        "| # | Item | Qty | Unit Price | Line Total |",
        "|---|---|---:|---:|---:|",
    ]
    for idx, it in enumerate(exp["items"], start=1):
        lines.append(f"| {idx} | {it['name']} | {it['quantity']:g} | {it['unit_price']:.2f} | {it['line_total']:.2f} |")
    lines.append("")
    lines.append(
        f"- **Expected Totals:** Subtotal=`{exp['subtotal']:.2f}` | Tax=`{exp['tax']:.2f}` | "
        f"Service=`{exp['service_charge']:.2f}` | Tip=`{exp['tip']:.2f}` | Discount=`-{exp['discount']:.2f}` | "
        f"**Grand Total=`{exp['total']:.2f}`**"
    )
    return "\n".join(lines)


async def main() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    gt_items = json.loads((SAMPLES_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    device_info = _get_device_info()

    records: list[dict] = []
    md_sections: list[str] = [
        "# SplitCheckLocal — Track 01 Evaluation Results (`RESULTS.md`)",
        "",
        "## Test Environment & Model Setup",
        f"- **Device:** {device_info}",
        f"- **Model:** `{VISIONPSY_MODEL_NAME}` (100% local offline inference, `temperature=0.0`, `repeat_penalty=1.0`, `enable_thinking=False`, `--image-min-tokens 64 --image-max-tokens 16384`)",
        "- **Verification Architecture:** Local VisionPsy2-850M Pass-1 Extraction → Deterministic Math-Invariant Audit (`qty * unit_price`, `sum(items) == subtotal`, `subtotal + tax + service + tip - discount == total`) → Automatic Contrast-Enhanced Pass-2 Re-Read when discrepancies or low visual confidence are detected → Human-in-the-Loop Highlighted Review.",
        "- **How to Reproduce:** Run `./scripts/start_visionpsy.sh` in terminal 1, then `.venv/bin/python eval/run_eval.py` in terminal 2.",
        "",
        "## Summary Table",
        "",
        "| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Needs Human Review | Total Latency |",
        "|---|---|---|---|---|---|---|---|---:|",
    ]

    detail_blocks: list[str] = []

    for idx, sample in enumerate(gt_items, start=1):
        img_path = SAMPLES_DIR / sample["filename"]
        img = Image.open(img_path).convert("RGB")
        print(f"[{idx}/{len(gt_items)}] Running local VisionPsy2 evaluation on {sample['filename']} ...")
        res: AnalyzeReceiptResponse = await analyze_receipt_image(img)

        raw_cmp = _compare_to_expected(res.raw_receipt, sample["expected"])
        final_cmp = _compare_to_expected(res.final_receipt, sample["expected"])

        records.append(
            {
                "sample": sample,
                "raw_comparison": raw_cmp,
                "final_comparison": final_cmp,
                "response": res.model_dump(),
            }
        )

        md_sections.append(
            f"| {idx}. {sample['title']} | `{sample['difficulty']}` | "
            f"{'PASS' if raw_cmp['exact_match'] else 'FAIL'} ({raw_cmp['matched_item_prices']} items) | "
            f"{'PASS' if res.raw_audit.passed else 'FAIL'} | "
            f"{'Yes' if res.second_pass_triggered else 'No'} | "
            f"{'PASS' if final_cmp['exact_match'] else 'FAIL'} ({final_cmp['matched_item_prices']} items) | "
            f"{'PASS' if res.final_audit.passed else 'FAIL'} | "
            f"{'Yes' if res.needs_human_review else 'No'} | "
            f"{res.total_latency_ms:.0f} ms |"
        )

        # Detailed Track-01 required 4-part block
        correction_lines = []
        if res.auto_corrections:
            for c in res.auto_corrections:
                changed = "; ".join(c.changed_fields) if c.changed_fields else "No field values changed"
                correction_lines.append(f"- **{c.stage}** (`{c.action}`): {c.detail} | Changes: {changed}")
        else:
            correction_lines.append("- None needed — Pass 1 passed all deterministic math checks with high confidence.")

        audit_notes = [f"- `[{i.severity.upper()}] {i.code}`: {i.message}" for i in res.raw_audit.issues]
        if not audit_notes:
            audit_notes = ["- All math invariants satisfied on Pass 1."]

        raw_model_text = res.traces[0].raw_model_text if res.traces else ""
        detail_blocks.extend(
            [
                f"---",
                f"## Example {idx}: {sample['title']}",
                f"**Scenario:** {sample['description']}",
                "",
                f"### 1. Input Image",
                f"![{sample['title']}](samples/{sample['filename']})",
                "",
                f"### 2. Expected Result",
                _format_expected_table(sample["expected"]),
                "",
                f"### 3. Original VisionPsy2-850M Answer (Pass 1 — {res.traces[0].latency_ms:.0f} ms)",
                _format_receipt_table(res.raw_receipt),
                "",
                "**Pass-1 Deterministic Audit Findings:**",
                *audit_notes,
                "",
                "<details>",
                "<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>",
                "",
                "```json",
                raw_model_text,
                "```",
                "</details>",
                "",
                f"### 4. Final Result & Corrections Applied (Total {res.total_latency_ms:.0f} ms)",
                _format_receipt_table(res.final_receipt),
                "",
                "**Corrections & Safeguards Marked:**",
                *correction_lines,
                f"- **Final Status:** `{'NEEDS HUMAN REVIEW (flagged in UI)' if res.needs_human_review else 'VERIFIED READY TO SPLIT'}` | "
                f"Exact Match vs Ground Truth: `{'YES' if final_cmp['exact_match'] else 'NO'}`",
                "",
            ]
        )

    md_sections.append("")
    md_sections.extend(detail_blocks)
    md_sections.extend(
        [
            "---",
            "## What Might Still Go Wrong (Failure Modes & Limitations)",
            "1. **Compensating OCR Errors (Silent Math Pass):** If two separate line items are misread by equal and opposite amounts (e.g., `+1.00` on item A and `-1.00` on item B), the subtotal sum invariant still passes even though individual diner shares would be slightly off. Mitigation: highlight low-confidence items individually and support quick inline visual review.",
            "2. **Handwritten Tips & Overlapping Pen Scribbles:** Bar/restaurant receipts with messy cursive handwritten tip additions and poorly written grand totals can confuse both OCR and subtotal math if the diner wrote an arithmetic mistake by hand.",
            "3. **Multi-Page, Folded, or Heavily Skewed Receipts:** Extreme perspective distortion (>15 deg) or tightly folded lines can hide an entire item row; if both an item and the subtotal are missing, deterministic checks cannot detect the omitted row.",
            "4. **Non-Standard Tax-Inclusive / Dual-Currency Layouts:** Receipts mixing tax-inclusive items with tax-exclusive items or multi-currency loyalty points can trigger false-positive math warnings until explicitly modeled.",
            "",
            "## One Difficult Case We'd Like QVAC Research to Improve",
            "- **Case:** `samples/03_blurry_stained.png` (low-contrast faded thermal receipt with coffee-ring stain over right-aligned prices, diagonal crease shadow, slight camera rotation, and Gaussian blur).",
            "- **Observation:** Even when `VisionPsy2-850M` achieves strong OCR on clean and multi-quantity receipts, small stained/blurry price digits and subtle visual-uncertainty calibration (`confidence: \"low\"` vs `\"high\"`) remain challenging for an 850M model without explicit bounding-box localization.",
            "- **Research Request:** Native lightweight **region grounding / bounding boxes** for key-value pairs and better-calibrated **per-token/per-field uncertainty signals** on degraded/low-contrast documents would let local edge apps automatically crop only the exact uncertain price cell instead of re-reading the full receipt.",
            "",
        ]
    )

    (EVAL_DIR / "eval_results.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (ROOT_DIR / "RESULTS.md").write_text("\n".join(md_sections), encoding="utf-8")
    print(f"\nSaved {ROOT_DIR / 'RESULTS.md'} and {EVAL_DIR / 'eval_results.json'}")


if __name__ == "__main__":
    asyncio.run(main())
