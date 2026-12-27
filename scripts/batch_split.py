"""Offline batch CLI for processing multiple receipt images through local VisionPsy2-850M.

Runs Pass-1 extraction, deterministic math auditing, Pass-2 zoomed self-healing,
equal-share splitting, and optional multi-receipt trip settlement from the terminal.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys

# Allow direct invocation as python scripts/batch_split.py or python -m scripts.batch_split
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import httpx
from PIL import Image

from backend.config import load_settings
from backend.image_ops import register_heif_support
from backend.schemas import SplitRequest, TripReceiptEntry, TripSettlementRequest
from backend.settlement import compute_trip_settlement
from backend.splitter import compute_split
from backend.vision_client import analyze_receipt_image

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def process_batch(
    image_paths: list[Path],
    diners: list[str],
    paid_by: str,
) -> dict:
    """Analyze, split, and settle a batch of local receipt image files.

    Args:
        image_paths: Ordered list of receipt image file paths.
        diners: Diner names sharing each receipt equally in batch mode.
        paid_by: Default payer credited with paying each receipt upfront.

    Returns:
        Structured dictionary containing per-receipt results and trip settlement summary.
    """
    register_heif_support()
    settings = load_settings()
    per_receipt: list[dict] = []
    trip_entries: list[TripReceiptEntry] = []

    async with httpx.AsyncClient(timeout=settings.inference_timeout_s) as http_client:
        for idx, path in enumerate(image_paths, start=1):
            logger.info("[%d/%d] Processing %s ...", idx, len(image_paths), path.name)
            img = Image.open(path)
            img.load()
            analysis = await analyze_receipt_image(img, settings, http_client=http_client)

            split_res = compute_split(
                SplitRequest(
                    receipt=analysis.final_receipt,
                    diners=diners,
                    assignments=[],
                    extra_split_mode="proportional",
                )
            )
            trip_entries.append(
                TripReceiptEntry(
                    receipt_id=f"batch_{idx}",
                    paid_by=paid_by,
                    receipt=analysis.final_receipt,
                    diners=diners,
                    assignments=[],
                    extra_split_mode="proportional",
                )
            )
            per_receipt.append(
                {
                    "file": str(path),
                    "merchant": analysis.final_receipt.merchant,
                    "currency": analysis.final_receipt.currency,
                    "grand_total": split_res.grand_total,
                    "pass2_triggered": analysis.second_pass_triggered,
                    "math_passed": analysis.final_audit.passed,
                    "needs_human_review": analysis.needs_human_review,
                    "sensitive_fields": analysis.sensitive_fields,
                    "latency_ms": analysis.total_latency_ms,
                    "shares": [share.model_dump() for share in split_res.shares],
                }
            )

    settlement = compute_trip_settlement(TripSettlementRequest(receipts=trip_entries))
    return {
        "receipts_processed": len(per_receipt),
        "diners": diners,
        "paid_by": paid_by,
        "receipts": per_receipt,
        "settlement": settlement.model_dump(),
    }


def main() -> None:
    """Parse CLI arguments, execute local VisionPsy2 batch splitting, and write output."""
    parser = argparse.ArgumentParser(
        description="Batch-process receipt photos locally with VisionPsy2-850M."
    )
    parser.add_argument(
        "images",
        nargs="+",
        type=Path,
        help="One or more receipt image paths (PNG, JPG, WEBP, or HEIC).",
    )
    parser.add_argument(
        "--diners",
        default="Alice,Bob,Charlie",
        help="Comma-separated diner names (default: Alice,Bob,Charlie).",
    )
    parser.add_argument(
        "--paid-by",
        default=None,
        help="Payer credited upfront for batch settlement (default: first diner).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to save full JSON report.",
    )
    args = parser.parse_args()

    diners = [name.strip() for name in args.diners.split(",") if name.strip()]
    if not diners:
        raise SystemExit("At least one diner must be provided via --diners.")

    missing = [str(path) for path in args.images if not path.exists()]
    if missing:
        raise SystemExit(f"Receipt file(s) not found: {', '.join(missing)}")

    payer = (args.paid_by or diners[0]).strip()
    report = asyncio.run(process_batch(args.images, diners, payer))

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Wrote batch report to %s", args.out)

    logger.info("\n%s", report["settlement"]["summary_text"])


if __name__ == "__main__":
    main()
