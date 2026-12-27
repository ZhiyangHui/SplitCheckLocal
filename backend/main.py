"""FastAPI application entry point for SplitCheckLocal.

Exposes REST endpoints for local VisionPsy2-850M receipt analysis, deterministic math
re-auditing, penny-exact group splitting, multi-receipt settlement, and footer redaction.
Uses lifespan-managed HTTP connection pooling, chunked upload guards, and worker-thread
offloading for CPU-bound Pillow operations.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import io
import json
import logging
from pathlib import Path
import sys

# Ensure repository root is importable regardless of working directory at launch
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import httpx
from PIL import Image, UnidentifiedImageError

from backend.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_FOOTER_REDACT_START_RATIO,
    FRONTEND_DIR,
    MAX_DECODED_PIXELS,
    MAX_FOOTER_REDACT_RATIO,
    MAX_UPLOAD_BYTES,
    MIN_FOOTER_REDACT_RATIO,
    SAMPLES_DIR,
    UPLOAD_CHUNK_BYTES,
    VALID_ROTATION_DEGREES,
    AppSettings,
    load_settings,
)
from backend.image_ops import prepare_receipt_image, register_heif_support
from backend.math_audit import audit_receipt
from backend.privacy import redact_receipt_to_data_url
from backend.schemas import (
    AnalyzeReceiptResponse,
    HealthResponse,
    MathAuditReport,
    ParsedReceipt,
    RedactResponse,
    SampleReceiptMeta,
    SplitRequest,
    SplitResponse,
    TripSettlementRequest,
    TripSettlementResponse,
)
from backend.settlement import compute_trip_settlement
from backend.splitter import compute_split
from backend.vision_client import analyze_receipt_image, check_visionpsy_health

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Guard Pillow against decompression bombs while supporting 48MP smartphone captures
Image.MAX_IMAGE_PIXELS = MAX_DECODED_PIXELS

# Single frozen settings instance injected into route handlers via Depends
SETTINGS = load_settings()
HEIF_ENABLED = register_heif_support()

# Cached sample metadata keyed by ground_truth.json mtime to avoid repeated disk reads
_SAMPLES_CACHE: tuple[float, list[dict]] | None = None


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Maintain a single pooled httpx.AsyncClient for the local llama-server lifetime."""
    async with httpx.AsyncClient(timeout=SETTINGS.inference_timeout_s) as client:
        application.state.http_client = client
        yield


app = FastAPI(
    title=APP_NAME,
    description=(
        "100% local, privacy-first group receipt splitter powered by QVAC VisionPsy2-850M "
        "with deterministic math-invariant auditing and blurry-receipt self-healing."
    ),
    version=APP_VERSION,
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if SAMPLES_DIR.exists():
    app.mount("/samples", StaticFiles(directory=str(SAMPLES_DIR)), name="samples")
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


def get_settings() -> AppSettings:
    """Provide the frozen application settings for FastAPI dependency injection.

    Returns:
        AppSettings loaded at application startup.
    """
    return SETTINGS


def get_http_client(request: Request) -> httpx.AsyncClient | None:
    """Return the lifespan-managed httpx.AsyncClient if initialized.

    Args:
        request: Incoming FastAPI Request object.

    Returns:
        Shared httpx.AsyncClient or None when invoked without lifespan context.
    """
    return getattr(request.app.state, "http_client", None)


def _load_samples_meta() -> list[dict]:
    """Load bundled Track 01 benchmark metadata with mtime-based in-memory caching.

    Returns:
        List of raw sample metadata dictionaries, or empty list if missing.
    """
    global _SAMPLES_CACHE
    gt_path = SAMPLES_DIR / "ground_truth.json"
    if not gt_path.exists():
        return []

    mtime = gt_path.stat().st_mtime
    if _SAMPLES_CACHE is not None and _SAMPLES_CACHE[0] == mtime:
        return _SAMPLES_CACHE[1]

    data = json.loads(gt_path.read_text(encoding="utf-8"))
    _SAMPLES_CACHE = (mtime, data)
    return data


def _decode_pil_bytes(raw_bytes: bytes) -> Image.Image:
    """Decode raw image bytes in a worker thread while preserving EXIF metadata.

    Args:
        raw_bytes: Uploaded image payload within size limits.

    Returns:
        Loaded PIL Image instance.
    """
    img = Image.open(io.BytesIO(raw_bytes))
    img.load()
    return img


def _load_pil_path(path: Path) -> Image.Image:
    """Open and fully load a local image file in a worker thread.

    Args:
        path: Path to an on-disk image file.

    Returns:
        Loaded PIL Image with original EXIF tags preserved.
    """
    img = Image.open(path)
    img.load()
    return img


async def _read_uploaded_image(file: UploadFile, rotate: int) -> Image.Image:
    """Validate rotation, enforce chunked size cap, and decode an uploaded PIL image.

    Args:
        file: FastAPI UploadFile submitted by the client.
        rotate: Requested clockwise rotation degrees.

    Returns:
        Loaded PIL Image with original EXIF metadata preserved.

    Raises:
        HTTPException: 400 for invalid rotation/empty/corrupt file, 413 if oversized.
    """
    if rotate not in VALID_ROTATION_DEGREES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid rotate={rotate}; must be one of {VALID_ROTATION_DEGREES}.",
        )

    # Stream in chunks so oversized payloads abort immediately before exhausting memory
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.",
            )
        chunks.append(chunk)

    if total_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded receipt file is empty.")

    raw_bytes = b"".join(chunks)
    try:
        return await asyncio.to_thread(_decode_pil_bytes, raw_bytes)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}") from exc


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the self-contained offline HTML interface.

    Returns:
        FileResponse pointing to frontend/index.html.
    """
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_path))


@app.get("/api/health", response_model=HealthResponse)
async def health(
    settings: AppSettings = Depends(get_settings),
    http_client: httpx.AsyncClient | None = Depends(get_http_client),
) -> HealthResponse:
    """Report backend metadata and live health of the local VisionPsy2 llama-server.

    Args:
        settings: Injected application settings.
        http_client: Optional shared httpx.AsyncClient from lifespan.

    Returns:
        HealthResponse with server status and active model display name.
    """
    vlm_status = await check_visionpsy_health(settings, http_client=http_client)
    return HealthResponse(
        app=APP_NAME,
        version=APP_VERSION,
        model=settings.visionpsy_model_name,
        visionpsy_server=vlm_status,
    )


@app.get("/api/samples", response_model=list[SampleReceiptMeta])
async def list_samples() -> list[SampleReceiptMeta]:
    """List bundled sample receipts along with their static image URLs.

    Returns:
        List of SampleReceiptMeta items matching samples/ground_truth.json.
    """
    return [
        SampleReceiptMeta(**item, image_url=f"/samples/{item['filename']}")
        for item in _load_samples_meta()
    ]


@app.post("/api/analyze", response_model=AnalyzeReceiptResponse)
async def analyze_uploaded_receipt(
    file: UploadFile = File(...),
    rotate: int = Query(default=0, description="Extra clockwise rotation (0, 90, 180, 270)"),
    settings: AppSettings = Depends(get_settings),
    http_client: httpx.AsyncClient | None = Depends(get_http_client),
) -> AnalyzeReceiptResponse:
    """Analyze a user-uploaded receipt image through local VisionPsy2 and math audit.

    Args:
        file: Uploaded multipart image file (PNG, JPEG, WebP, or HEIC).
        rotate: Optional clockwise rotation in degrees if EXIF orientation was stripped.
        settings: Injected application settings.
        http_client: Shared httpx.AsyncClient for connection reuse.

    Returns:
        AnalyzeReceiptResponse containing raw and reconciled receipt data.
    """
    img = await _read_uploaded_image(file, rotate)
    try:
        return await analyze_receipt_image(
            img,
            settings,
            rotate_clockwise_deg=rotate,
            http_client=http_client,
        )
    except httpx.HTTPError as exc:
        logger.error("Local VisionPsy2 inference error on upload '%s': %s", file.filename, exc)
        raise HTTPException(
            status_code=503,
            detail=f"Local VisionPsy2 inference failed (check llama-server on port 8081): {exc}",
        ) from exc


@app.post("/api/analyze-sample/{sample_id}", response_model=AnalyzeReceiptResponse)
async def analyze_sample_receipt(
    sample_id: str,
    settings: AppSettings = Depends(get_settings),
    http_client: httpx.AsyncClient | None = Depends(get_http_client),
) -> AnalyzeReceiptResponse:
    """Run local VisionPsy2 analysis on one of the bundled reproducible sample receipts.

    Args:
        sample_id: Identifier from samples/ground_truth.json (e.g., "sample_03").
        settings: Injected application settings.
        http_client: Shared httpx.AsyncClient for connection reuse.

    Returns:
        AnalyzeReceiptResponse with Pass-1 raw data and any Pass-2 reconciliation.
    """
    match = next((s for s in _load_samples_meta() if s["id"] == sample_id), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Sample '{sample_id}' not found.")

    img_path = SAMPLES_DIR / match["filename"]
    if not img_path.exists():
        raise HTTPException(status_code=404, detail=f"Sample image missing: {img_path.name}")

    img = await asyncio.to_thread(_load_pil_path, img_path)
    try:
        return await analyze_receipt_image(img, settings, http_client=http_client)
    except httpx.HTTPError as exc:
        logger.error("Local VisionPsy2 inference error on sample '%s': %s", sample_id, exc)
        raise HTTPException(
            status_code=503,
            detail=f"Local VisionPsy2 inference failed for sample '{sample_id}': {exc}",
        ) from exc


@app.post("/api/audit", response_model=MathAuditReport)
async def reaudit_receipt(receipt: ParsedReceipt) -> MathAuditReport:
    """Re-run deterministic arithmetic checks after inline human edits.

    Args:
        receipt: User-modified ParsedReceipt payload.

    Returns:
        Updated MathAuditReport reflecting the edited values.
    """
    return audit_receipt(receipt)


@app.post("/api/split", response_model=SplitResponse)
async def split_receipt(req: SplitRequest) -> SplitResponse:
    """Compute penny-exact diner shares for a receipt.

    Args:
        req: SplitRequest with receipt, diners, assignments, and extra split mode.

    Returns:
        SplitResponse with per-diner totals and summary text.
    """
    try:
        return compute_split(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/settle", response_model=TripSettlementResponse)
async def settle_trip(req: TripSettlementRequest) -> TripSettlementResponse:
    """Aggregate multiple receipts by currency and compute minimal Who-Pays-Whom transfers.

    Args:
        req: TripSettlementRequest with one or more receipt entries and payers.

    Returns:
        TripSettlementResponse with per-currency balances and transfer instructions.
    """
    try:
        return compute_trip_settlement(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/redact", response_model=RedactResponse)
async def redact_uploaded_receipt(
    file: UploadFile = File(...),
    mode: str = Query(default="blur", pattern="^(blur|solid)$"),
    start_ratio: float = Query(
        default=DEFAULT_FOOTER_REDACT_START_RATIO,
        ge=MIN_FOOTER_REDACT_RATIO,
        le=MAX_FOOTER_REDACT_RATIO,
    ),
    rotate: int = Query(default=0),
) -> RedactResponse:
    """Locally mask the lower payment/footer band of an uploaded receipt before sharing.

    Args:
        file: Uploaded receipt image (PNG, JPEG, WebP, or HEIC).
        mode: Mask style ("blur" or "solid").
        start_ratio: Vertical ratio (0.40..0.95) where redaction begins.
        rotate: Optional clockwise rotation degrees (0, 90, 180, 270).

    Returns:
        RedactResponse holding a PNG data URL of the locally redacted receipt.
    """
    img = await _read_uploaded_image(file, rotate)
    prepared, _ = await asyncio.to_thread(prepare_receipt_image, img, rotate)
    redacted_url = await asyncio.to_thread(
        redact_receipt_to_data_url,
        prepared,
        start_ratio,
        mode,
    )
    return RedactResponse(
        mode=mode,  # type: ignore[arg-type]
        start_ratio=start_ratio,
        redacted_data_url=redacted_url,
    )
