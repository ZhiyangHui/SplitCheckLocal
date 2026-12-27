"""FastAPI backend for SplitCheckLocal — Offline VisionPsy2 Receipt Audit & Group Splitter."""

from __future__ import annotations

import io
import json
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from backend.math_audit import audit_receipt
from backend.schemas import (
    AnalyzeReceiptResponse,
    MathAuditReport,
    ParsedReceipt,
    SplitRequest,
    SplitResponse,
)
from backend.splitter import compute_split
from backend.vision_client import (
    VISIONPSY_MODEL_NAME,
    analyze_receipt_image,
    check_visionpsy_health,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLES_DIR = ROOT_DIR / "samples"
FRONTEND_DIR = ROOT_DIR / "frontend"

app = FastAPI(
    title="SplitCheckLocal",
    description="100% local, privacy-first group receipt splitter powered by QVAC VisionPsy2-850M with math-invariant audit and blurry-receipt self-healing.",
    version="0.1.0",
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


def _load_samples_meta() -> list[dict]:
    gt_path = SAMPLES_DIR / "ground_truth.json"
    if not gt_path.exists():
        return []
    return json.loads(gt_path.read_text(encoding="utf-8"))


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not built yet.")
    return FileResponse(str(index_path))


@app.get("/api/health")
async def health() -> dict:
    vlm = await check_visionpsy_health()
    return {
        "app": "SplitCheckLocal",
        "version": "0.1.0",
        "model": VISIONPSY_MODEL_NAME,
        "visionpsy_server": vlm,
    }


@app.get("/api/samples")
async def list_samples() -> list[dict]:
    items = _load_samples_meta()
    return [
        {
            **item,
            "image_url": f"/samples/{item['filename']}",
        }
        for item in items
    ]


@app.post("/api/analyze", response_model=AnalyzeReceiptResponse)
async def analyze_uploaded_receipt(file: UploadFile = File(...)) -> AnalyzeReceiptResponse:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty file uploaded.")
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}") from exc
    try:
        return await analyze_receipt_image(img)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Local VisionPsy2 inference failed (is llama-server running on port 8081?): {exc}",
        ) from exc


@app.post("/api/analyze-sample/{sample_id}", response_model=AnalyzeReceiptResponse)
async def analyze_sample_receipt(sample_id: str) -> AnalyzeReceiptResponse:
    samples = _load_samples_meta()
    match = next((s for s in samples if s["id"] == sample_id), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Sample '{sample_id}' not found.")
    img_path = SAMPLES_DIR / match["filename"]
    if not img_path.exists():
        raise HTTPException(status_code=404, detail=f"Sample image missing: {img_path.name}")
    img = Image.open(img_path).convert("RGB")
    try:
        return await analyze_receipt_image(img)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Local VisionPsy2 inference failed: {exc}",
        ) from exc


@app.post("/api/audit", response_model=MathAuditReport)
async def reaudit_receipt(receipt: ParsedReceipt) -> MathAuditReport:
    """Re-run deterministic math audit after human-in-the-loop edits."""
    return audit_receipt(receipt)


@app.post("/api/split", response_model=SplitResponse)
async def split_receipt(req: SplitRequest) -> SplitResponse:
    try:
        return compute_split(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
