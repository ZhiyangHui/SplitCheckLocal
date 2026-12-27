"""Large-scale multi-source real-world receipt benchmark for SplitCheckLocal.

Downloads and caches 120 unseen real-world receipts from three public Hugging Face
datasets (CORD-v2 test, WildReceipt test, ICDAR2019 SROIE test), runs each receipt
through the local QVAC VisionPsy2-850M pipeline, and reports Pass-1 vs final
reconciled accuracy, silent-error rate, safe-escalation rate, and latency metrics.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re
import statistics
import sys
import urllib.parse

# Ensure repository root is importable when invoked as a script or module
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import httpx
from PIL import Image

from backend.config import EVAL_DIR, REPO_ROOT, load_settings
from backend.vision_client import analyze_receipt_image

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Local cache directory for downloaded benchmark images and raw JSONL traces (gitignored)
BENCHMARK_CACHE_DIR = REPO_ROOT / "data" / "benchmark_cache"
MANIFEST_PATH = BENCHMARK_CACHE_DIR / "manifest.json"
DEFAULT_RECORDS_PATH = BENCHMARK_CACHE_DIR / "benchmark_120_records.jsonl"
DEFAULT_SUMMARY_PATH = EVAL_DIR / "benchmark_120_summary.json"

# Hugging Face datasets-server pagination and download limits
HF_ROWS_ENDPOINT = "https://datasets-server.huggingface.co/rows"
HF_PAGE_SIZE = 25
IMAGE_DOWNLOAD_CONCURRENCY = 8
HTTP_TIMEOUT_SECONDS = 30.0
MIN_IMAGE_DIM_PX = 120

# Tolerance thresholds when matching predicted totals against ground truth
STRICT_TOTAL_EPSILON = 0.015
RELATIVE_TOTAL_TOLERANCE = 0.001

# Regexes for parsing international numeric formats in dataset ground-truth labels
_RE_THOUSANDS_DOT = re.compile(r"^\d{1,3}(?:\.\d{3})+$")
_RE_EURO_DECIMAL_COMMA = re.compile(r"^\d{1,3}(?:\.\d{3})*,\d{1,2}$")
_RE_SIMPLE_COMMA_DECIMAL = re.compile(r"^\d+,\d{1,2}$")
_RE_THOUSANDS_COMMA = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_RE_NUMERIC_TOKEN = re.compile(r"[-+]?\d[\d.,\s]*\d|[-+]?\d")


@dataclass(frozen=True)
class SourceQuota:
    """Configuration for sampling one public Hugging Face receipt dataset."""

    source_id: str
    hf_dataset: str
    split: str
    target_count: int
    min_items: int


# Default 120-receipt multi-source suite spanning Asian, Western, and Malaysian receipts
DEFAULT_SOURCES: tuple[SourceQuota, ...] = (
    SourceQuota(
        source_id="cord_v2_test",
        hf_dataset="naver-clova-ix/cord-v2",
        split="test",
        target_count=45,
        min_items=1,
    ),
    SourceQuota(
        source_id="wildreceipt_test",
        hf_dataset="podbilabs/wildreceipt-donut",
        split="test",
        target_count=45,
        min_items=2,
    ),
    SourceQuota(
        source_id="sroie_test",
        hf_dataset="podbilabs/sroie-donut",
        split="test",
        target_count=30,
        min_items=0,
    ),
)


def parse_gt_amount(raw: object) -> float | None:
    """Parse an international ground-truth currency string into a positive float.

    Handles spaces injected by OCR labelers (e.g. '248 .60', '2, 424.0 0'),
    European decimal commas ('290,00'), and 3-digit dot thousands ('60.000').

    Args:
        raw: Raw label value from a Hugging Face receipt dataset.

    Returns:
        Parsed positive float amount, or None when unparseable or non-positive.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val if val > 0 else None

    text = str(raw).strip()
    if not text:
        return None

    # Collapse whitespace adjacent to digits/separators before extracting the number
    compact = re.sub(r"(?<=\d)\s+(?=[\d.,])|(?<=[\d.,])\s+(?=\d)", "", text)
    match = _RE_NUMERIC_TOKEN.search(compact)
    if not match:
        return None

    token = match.group(0).replace(" ", "")
    try:
        if _RE_THOUSANDS_DOT.match(token):
            val = float(token.replace(".", ""))
        elif _RE_EURO_DECIMAL_COMMA.match(token):
            val = float(token.replace(".", "").replace(",", "."))
        elif _RE_SIMPLE_COMMA_DECIMAL.match(token):
            val = float(token.replace(",", "."))
        elif _RE_THOUSANDS_COMMA.match(token):
            val = float(token.replace(",", ""))
        else:
            cleaned = token.replace(",", "")
            if cleaned.count(".") > 1:
                return None
            val = float(cleaned)
    except ValueError:
        return None

    return round(val, 2) if val > 0 else None


def _extract_gt_record(source_id: str, row: dict) -> dict | None:
    """Extract normalized ground-truth metadata from one Hugging Face row.

    Args:
        source_id: Identifier matching one of DEFAULT_SOURCES.
        row: Raw row dictionary returned by the datasets-server API.

    Returns:
        Dictionary with image URL, dimensions, gt_total, gt_subtotal, and item_count,
        or None if the row lacks valid ground-truth totals or image metadata.
    """
    img_meta = row.get("image")
    if not isinstance(img_meta, dict) or not img_meta.get("src"):
        return None
    width = int(img_meta.get("width") or 0)
    height = int(img_meta.get("height") or 0)
    if width < MIN_IMAGE_DIM_PX or height < MIN_IMAGE_DIM_PX:
        return None

    try:
        gt_parse = json.loads(row["ground_truth"]).get("gt_parse", {})
    except (KeyError, TypeError, ValueError):
        return None

    if source_id == "cord_v2_test":
        menu = gt_parse.get("menu", [])
        item_count = len(menu) if isinstance(menu, list) else (1 if isinstance(menu, dict) else 0)
        total_block = gt_parse.get("total", {})
        raw_total = total_block.get("total_price") if isinstance(total_block, dict) else None
        sub_block = gt_parse.get("sub_total", {})
        raw_sub = sub_block.get("subtotal_price") if isinstance(sub_block, dict) else None
        merchant = "CORD Restaurant"
    elif source_id == "wildreceipt_test":
        prod_list = gt_parse.get("Prod_list", [])
        item_count = len(prod_list) if isinstance(prod_list, list) else 0
        raw_total = gt_parse.get("Total_value")
        raw_sub = gt_parse.get("Subtotal_value")
        merchant = str(gt_parse.get("Store_name_value") or "WildReceipt Store")[:60]
    elif source_id == "sroie_test":
        item_count = 0
        raw_total = gt_parse.get("total")
        raw_sub = None
        merchant = str(gt_parse.get("company") or "SROIE Merchant")[:60]
    else:
        return None

    gt_total = parse_gt_amount(raw_total)
    if gt_total is None or gt_total <= 0:
        return None

    return {
        "image_src": img_meta["src"],
        "width": width,
        "height": height,
        "gt_total": gt_total,
        "gt_total_raw": str(raw_total),
        "gt_subtotal": parse_gt_amount(raw_sub),
        "gt_item_count": item_count,
        "gt_merchant": merchant,
    }


async def _fetch_source_samples(
    client: httpx.AsyncClient,
    quota: SourceQuota,
) -> list[dict]:
    """Fetch deterministic objective samples for one dataset source.

    Samples are selected strictly in dataset index order whenever ground-truth
    total and minimum item-count preconditions hold, avoiding cherry-picking.

    Args:
        client: Shared HTTP client for Hugging Face API requests.
        quota: Dataset quota specification.

    Returns:
        List of manifest entry dictionaries with image URLs and normalized ground truth.
    """
    selected: list[dict] = []
    offset = 0

    while len(selected) < quota.target_count:
        params = urllib.parse.urlencode(
            {
                "dataset": quota.hf_dataset,
                "config": "default",
                "split": quota.split,
                "offset": offset,
                "length": HF_PAGE_SIZE,
            }
        )
        resp = await client.get(f"{HF_ROWS_ENDPOINT}?{params}")
        resp.raise_for_status()
        payload = resp.json()
        rows = payload.get("rows", [])
        if not rows:
            break

        for wrapped in rows:
            row_idx = wrapped["row_idx"]
            parsed = _extract_gt_record(quota.source_id, wrapped["row"])
            if parsed is None:
                continue
            if parsed["gt_item_count"] < quota.min_items:
                continue

            sample_id = f"{quota.source_id}_{row_idx:04d}"
            parsed["sample_id"] = sample_id
            parsed["source_id"] = quota.source_id
            parsed["hf_dataset"] = quota.hf_dataset
            parsed["split"] = quota.split
            parsed["row_idx"] = row_idx
            parsed["local_file"] = f"{quota.source_id}/{sample_id}.jpg"
            selected.append(parsed)
            if len(selected) >= quota.target_count:
                break

        offset += len(rows)
        if offset >= int(payload.get("num_rows_total", 0)):
            break

    logger.info(
        "Selected %d/%d samples from %s [%s]",
        len(selected),
        quota.target_count,
        quota.hf_dataset,
        quota.split,
    )
    return selected


async def _download_single_image(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    entry: dict,
) -> bool:
    """Download and normalize one benchmark receipt image into the local cache.

    Args:
        client: Shared HTTP client.
        sem: Concurrency limiter for polite downloading.
        entry: Manifest entry containing image_src and local_file.

    Returns:
        True when the local JPEG file exists and opens cleanly via Pillow.
    """
    out_path = BENCHMARK_CACHE_DIR / entry["local_file"]
    if out_path.exists() and out_path.stat().st_size > 0:
        return True

    out_path.parent.mkdir(parents=True, exist_ok=True)
    async with sem:
        try:
            resp = await client.get(entry["image_src"])
            resp.raise_for_status()
            out_path.write_bytes(resp.content)
            # Verify the cached file is a decodable image
            with Image.open(out_path) as probe:
                probe.verify()
            return True
        except Exception as exc:
            logger.warning("Failed to download %s: %s", entry["sample_id"], exc)
            out_path.unlink(missing_ok=True)
            return False


async def ensure_benchmark_dataset(
    quotas: tuple[SourceQuota, ...],
    refresh_manifest: bool = False,
) -> list[dict]:
    """Ensure all 120 benchmark receipt images and manifest exist locally.

    Args:
        quotas: Dataset quotas to assemble.
        refresh_manifest: Re-query Hugging Face even if manifest.json already exists.

    Returns:
        List of verified manifest entries whose local image files are present.
    """
    BENCHMARK_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if MANIFEST_PATH.exists() and not refresh_manifest:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        present = [
            e for e in manifest if (BENCHMARK_CACHE_DIR / e["local_file"]).exists()
        ]
        if len(present) == len(manifest) and manifest:
            logger.info("Using cached benchmark manifest (%d receipts)", len(manifest))
            return manifest

    headers = {"User-Agent": "SplitCheckLocal-Benchmark/1.0"}
    async with httpx.AsyncClient(
        timeout=HTTP_TIMEOUT_SECONDS,
        follow_redirects=True,
        headers=headers,
    ) as client:
        all_entries: list[dict] = []
        for quota in quotas:
            all_entries.extend(await _fetch_source_samples(client, quota))

        sem = asyncio.Semaphore(IMAGE_DOWNLOAD_CONCURRENCY)
        results = await asyncio.gather(
            *[_download_single_image(client, sem, entry) for entry in all_entries]
        )

    verified: list[dict] = []
    for entry, ok in zip(all_entries, results):
        if ok:
            # Drop ephemeral signed Hugging Face URLs before persisting cache manifest
            clean_entry = {k: v for k, v in entry.items() if k != "image_src"}
            verified.append(clean_entry)

    MANIFEST_PATH.write_text(
        json.dumps(verified, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Cached %d/%d benchmark images to %s", len(verified), len(all_entries),
                BENCHMARK_CACHE_DIR)
    return verified


def is_total_exact(predicted: float | None, gt_total: float) -> bool:
    """Check whether predicted receipt total matches ground truth within tolerance.

    Args:
        predicted: Model-extracted or reconciled grand total.
        gt_total: Ground-truth total from dataset annotation.

    Returns:
        True when predicted total is within max(0.015, 0.1% * gt_total).
    """
    if predicted is None:
        return False
    tol = max(STRICT_TOTAL_EPSILON, abs(gt_total) * RELATIVE_TOTAL_TOLERANCE)
    return abs(predicted - gt_total) <= tol


def classify_outcome(needs_human_review: bool, final_exact: bool) -> str:
    """Classify one receipt result into a mutually exclusive safety bucket.

    Args:
        needs_human_review: Whether SplitCheckLocal escalated the bill to a human.
        final_exact: Whether final_receipt.total matched ground truth.

    Returns:
        One of VERIFIED_EXACT, REVIEW_EXACT, SAFE_ESCALATED, or SILENT_WRONG_TOTAL.
    """
    if not needs_human_review and final_exact:
        return "VERIFIED_EXACT"
    if needs_human_review and final_exact:
        return "REVIEW_EXACT"
    if needs_human_review and not final_exact:
        return "SAFE_ESCALATED"
    return "SILENT_WRONG_TOTAL"


def summarize_records(records: list[dict]) -> dict:
    """Compute global and per-source benchmark metrics from evaluated records.

    Args:
        records: List of per-receipt evaluation dictionaries.

    Returns:
        Structured summary dictionary ready for JSON serialization and reporting.
    """
    def _agg(subset: list[dict]) -> dict:
        n = len(subset)
        if n == 0:
            return {"count": 0}
        buckets = Counter(r["outcome"] for r in subset)
        pass1_exact = sum(1 for r in subset if r.get("pass1_total_exact"))
        final_exact = sum(1 for r in subset if r.get("final_total_exact"))
        pass1_math = sum(1 for r in subset if r.get("pass1_math_passed"))
        final_math = sum(1 for r in subset if r.get("final_math_passed"))
        pass2_trig = sum(1 for r in subset if r.get("second_pass_triggered"))
        auto_verified = buckets["VERIFIED_EXACT"] + buckets["SILENT_WRONG_TOTAL"]
        latencies = [r["latency_ms"] for r in subset if r.get("latency_ms") is not None]
        sorted_lat = sorted(latencies)
        p95_idx = min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat))) if sorted_lat else 0

        return {
            "count": n,
            "pass1_total_exact": pass1_exact,
            "pass1_total_exact_pct": round(100.0 * pass1_exact / n, 1),
            "final_total_exact": final_exact,
            "final_total_exact_pct": round(100.0 * final_exact / n, 1),
            "pass1_math_passed": pass1_math,
            "final_math_passed": final_math,
            "final_math_passed_pct": round(100.0 * final_math / n, 1),
            "second_pass_triggered": pass2_trig,
            "verified_exact": buckets["VERIFIED_EXACT"],
            "verified_exact_pct": round(100.0 * buckets["VERIFIED_EXACT"] / n, 1),
            "review_exact": buckets["REVIEW_EXACT"],
            "safe_escalated": buckets["SAFE_ESCALATED"],
            "silent_wrong_total": buckets["SILENT_WRONG_TOTAL"],
            "silent_wrong_total_pct": round(100.0 * buckets["SILENT_WRONG_TOTAL"] / n, 1),
            "errors": buckets["ERROR"],
            "verified_precision_pct": (
                round(100.0 * buckets["VERIFIED_EXACT"] / auto_verified, 1)
                if auto_verified
                else 100.0
            ),
            "median_latency_ms": round(statistics.median(latencies), 0) if latencies else 0,
            "p95_latency_ms": round(sorted_lat[p95_idx], 0) if sorted_lat else 0,
        }

    by_source: dict[str, dict] = {}
    for src in sorted({r["source_id"] for r in records}):
        by_source[src] = _agg([r for r in records if r["source_id"] == src])

    silent_cases = [
        {
            "sample_id": r["sample_id"],
            "source_id": r["source_id"],
            "gt_total": r["gt_total"],
            "pass1_total": r.get("pass1_total"),
            "final_total": r.get("final_total"),
            "final_subtotal": r.get("final_subtotal"),
            "item_count": r.get("final_item_count"),
            "actions": r.get("correction_actions", []),
        }
        for r in records
        if r["outcome"] == "SILENT_WRONG_TOTAL"
    ]
    escalated_cases = [
        {
            "sample_id": r["sample_id"],
            "source_id": r["source_id"],
            "gt_total": r["gt_total"],
            "pass1_total": r.get("pass1_total"),
            "final_total": r.get("final_total"),
            "item_count": r.get("final_item_count"),
            "issue_codes": r.get("final_issue_codes", []),
            "actions": r.get("correction_actions", []),
        }
        for r in records
        if r["outcome"] in {"SAFE_ESCALATED", "REVIEW_EXACT"}
    ]

    return {
        "overall": _agg(records),
        "by_source": by_source,
        "silent_wrong_cases": silent_cases,
        "escalated_cases": escalated_cases,
    }


def _print_summary_report(summary: dict) -> None:
    """Print a compact tabular report of benchmark outcomes to stdout."""
    ov = summary["overall"]
    print("\n" + "=" * 88)
    print(f"SPLITCHECKLOCAL LARGE-SCALE REAL-WORLD BENCHMARK (N = {ov.get('count', 0)})")
    print("=" * 88)
    print(
        f"{'Source':<20} {'N':>4} {'P1 Tot':>8} {'Fin Tot':>8} {'MathOK':>8} "
        f"{'VerEx':>7} {'SafeEsc':>8} {'Silent!':>8} {'MedMs':>7}"
    )
    print("-" * 88)
    for src, m in summary["by_source"].items():
        print(
            f"{src:<20} {m['count']:>4} {m['pass1_total_exact_pct']:>7.1f}% "
            f"{m['final_total_exact_pct']:>7.1f}% {m['final_math_passed_pct']:>7.1f}% "
            f"{m['verified_exact']:>7} {m['safe_escalated']:>8} "
            f"{m['silent_wrong_total']:>8} {m['median_latency_ms']:>7.0f}"
        )
    print("-" * 88)
    print(
        f"{'OVERALL':<20} {ov['count']:>4} {ov['pass1_total_exact_pct']:>7.1f}% "
        f"{ov['final_total_exact_pct']:>7.1f}% {ov['final_math_passed_pct']:>7.1f}% "
        f"{ov['verified_exact']:>7} {ov['safe_escalated']:>8} "
        f"{ov['silent_wrong_total']:>8} {ov['median_latency_ms']:>7.0f}"
    )
    print(
        f"Auto-Verified Precision: {ov['verified_precision_pct']:.1f}% | "
        f"Silent Wrong-Total Rate: {ov['silent_wrong_total_pct']:.1f}% | "
        f"P95 Latency: {ov['p95_latency_ms']:.0f} ms"
    )
    print("=" * 88)


async def run_benchmark(args: argparse.Namespace) -> None:
    """Download/load cached receipts, execute local inference, and save results."""
    manifest = await ensure_benchmark_dataset(
        DEFAULT_SOURCES,
        refresh_manifest=args.refresh_manifest,
    )
    if args.sources:
        allowed = set(args.sources.split(","))
        manifest = [e for e in manifest if e["source_id"] in allowed]
    if args.limit > 0:
        manifest = manifest[: args.limit]

    if args.download_only:
        counts = Counter(e["source_id"] for e in manifest)
        logger.info("Download-only complete: %s (total=%d)", dict(counts), len(manifest))
        return

    records_path = Path(args.records)
    summary_path = Path(args.summary)
    records_path.parent.mkdir(parents=True, exist_ok=True)

    done_by_id: dict[str, dict] = {}
    if args.resume and records_path.exists():
        for line in records_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            done_by_id[rec["sample_id"]] = rec
        logger.info("Resuming benchmark with %d cached records", len(done_by_id))
    elif not args.resume and records_path.exists():
        records_path.unlink()

    settings = load_settings()
    all_records: list[dict] = []

    async with httpx.AsyncClient(timeout=settings.inference_timeout_s) as client:
        for idx, entry in enumerate(manifest, start=1):
            sample_id = entry["sample_id"]
            if sample_id in done_by_id:
                all_records.append(done_by_id[sample_id])
                continue

            img_path = BENCHMARK_CACHE_DIR / entry["local_file"]
            try:
                with Image.open(img_path) as raw_img:
                    img = raw_img.convert("RGB")
                res = await analyze_receipt_image(img, settings, http_client=client)

                p1_exact = is_total_exact(res.raw_receipt.total, entry["gt_total"])
                fin_exact = is_total_exact(res.final_receipt.total, entry["gt_total"])
                outcome = classify_outcome(res.needs_human_review, fin_exact)
                record = {
                    "sample_id": sample_id,
                    "source_id": entry["source_id"],
                    "local_file": entry["local_file"],
                    "gt_total": entry["gt_total"],
                    "gt_total_raw": entry["gt_total_raw"],
                    "gt_subtotal": entry["gt_subtotal"],
                    "gt_item_count": entry["gt_item_count"],
                    "pass1_total": res.raw_receipt.total,
                    "pass1_subtotal": res.raw_receipt.subtotal,
                    "pass1_item_count": len(res.raw_receipt.items),
                    "pass1_math_passed": res.raw_audit.passed,
                    "pass1_total_exact": p1_exact,
                    "final_total": res.final_receipt.total,
                    "final_subtotal": res.final_receipt.subtotal,
                    "final_tax": res.final_receipt.tax,
                    "final_service": res.final_receipt.service_charge,
                    "final_discount": res.final_receipt.discount,
                    "final_item_count": len(res.final_receipt.items),
                    "final_math_passed": res.final_audit.passed,
                    "final_total_exact": fin_exact,
                    "final_issue_codes": [i.code for i in res.final_audit.issues],
                    "needs_human_review": res.needs_human_review,
                    "second_pass_triggered": res.second_pass_triggered,
                    "deskew_angle_deg": (
                        res.preprocess.deskew_angle_deg if res.preprocess else 0.0
                    ),
                    "correction_actions": [c.action for c in res.auto_corrections],
                    "latency_ms": round(res.total_latency_ms, 1),
                    "outcome": outcome,
                    "raw_items": [
                        {"n": it.name, "q": it.quantity, "p": it.line_total}
                        for it in res.raw_receipt.items
                    ],
                    "final_items": [
                        {"n": it.name, "q": it.quantity, "p": it.line_total}
                        for it in res.final_receipt.items
                    ],
                }
            except Exception as exc:
                logger.exception("Error evaluating %s", sample_id)
                record = {
                    "sample_id": sample_id,
                    "source_id": entry["source_id"],
                    "local_file": entry["local_file"],
                    "gt_total": entry["gt_total"],
                    "outcome": "ERROR",
                    "error": str(exc),
                    "latency_ms": None,
                }

            with records_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            all_records.append(record)

            logger.info(
                "[%03d/%03d] %-22s gt=%-9.2f p1=%-9s fin=%-9s %-18s %.0fms %s",
                idx,
                len(manifest),
                sample_id,
                entry["gt_total"],
                str(record.get("pass1_total")),
                str(record.get("final_total")),
                record["outcome"],
                record.get("latency_ms") or 0.0,
                ",".join(record.get("correction_actions", [])),
            )

    summary = summarize_records(all_records)
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    _print_summary_report(summary)
    logger.info("Saved records to %s and summary to %s", records_path, summary_path)


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments for the multi-source benchmark harness."""
    parser = argparse.ArgumentParser(
        description="Run SplitCheckLocal against 120 unseen multi-source real-world receipts.",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download and verify the 120-receipt local cache without running inference.",
    )
    parser.add_argument(
        "--refresh-manifest",
        action="store_true",
        help="Force re-fetching dataset metadata from Hugging Face.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip sample IDs already present in the JSONL records file.",
    )
    parser.add_argument(
        "--sources",
        type=str,
        default="",
        help="Optional comma-separated source_id filter (e.g. cord_v2_test,sroie_test).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Optional cap on number of receipts evaluated (0 = all cached samples).",
    )
    parser.add_argument(
        "--records",
        type=str,
        default=str(DEFAULT_RECORDS_PATH),
        help="Path for per-receipt JSONL evaluation records.",
    )
    parser.add_argument(
        "--summary",
        type=str,
        default=str(DEFAULT_SUMMARY_PATH),
        help="Path for aggregate benchmark JSON summary.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(run_benchmark(_parse_args()))
