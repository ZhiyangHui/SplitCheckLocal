# SplitCheckLocal

[![Offline Quality Gate](https://github.com/ZhiyangHui/SplitCheckLocal/actions/workflows/ci.yml/badge.svg)](https://github.com/ZhiyangHui/SplitCheckLocal/actions/workflows/ci.yml)

**100% Local, Privacy-First Group Receipt Auditor, Multi-Receipt Ledger & Bill Splitter powered by QVAC VisionPsy2-850M.**

> Built for the **VisionPsy Hackathon: Build Agents That See** - **Track 01: Everyday Apps**.

## Why SplitCheckLocal?

Splitting group restaurant or grocery receipts is an everyday headache, especially when thermal paper is faded, wrinkled, or coffee-stained. Uploading personal receipts (which often carry timestamps, locations, partial card digits, and spending habits) to cloud LLM APIs sacrifices privacy, while naive single-pass OCR silently splits wrong totals when a blurry digit like `18.80` gets misread as `18.00`.

**SplitCheckLocal** runs **100% offline** on a consumer laptop using **QVAC VisionPsy2-850M** and wraps it in a **Multi-View Visual Re-Read + Deterministic Math-Invariant Verification** loop:

1. **Smartphone Photo Normalization & Privacy Shield (`backend/image_ops.py`, `backend/privacy.py`)**: Supports native iPhone **HEIC/HEIF** plus PNG/JPG/WebP, applies EXIF portrait orientation, trims dark tabletop margins, caps oversized captures at 1600 px, flags sensitive payment/PII patterns locally, and lets users blur/download a redacted payment footer before sharing in group chats.
2. **Pass 1 - Local Full-Receipt Extraction (`VisionPsy2-850M`)**: Reads merchant, normalized currency (`HK$`/`USD`/`CNY`/etc.), line items (`qty`, `unit_price`, `line_total`), subtotal, tax, service charge, tip, discount, and visual confidence into structured JSON.
3. **Deterministic Math-Invariant Audit & OCR Fix Hints (`backend/math_audit.py`)**: Pure Python verification checks:
   - `qty * unit_price == line_total`
   - `sum(line_totals) == subtotal`
   - `subtotal + tax + service_charge + tip - discount == total`
   - Generates targeted single-digit OCR-confusion hints (e.g., `0 -> 8`) whenever a math gap occurs.
4. **Pass 2A / 2B - 3x Zoomed Price Strip & Shadow-Free Fallback (`backend/vision_client.py`)**:
   - Auto-crops the right-aligned price strip 3x with autocontrast and sharpening, then asks **local VisionPsy2-850M** to re-read the column.
   - Our deterministic cross-pass reconciler searches **only** disputed items between Pass 1 and Pass 2 for a **unique** combination of actually observed VisionPsy2 values satisfying every math invariant (zero invented digits).
   - If math still fails, Pass 2B runs a shadow-normalized full-receipt fallback; if still unresolved, the UI refuses to guess, displays discrepancy hints, and lets the user edit/add/delete rows inline with 1-click re-audit.
5. **Penny-Exact Group Splitter, Multi-Receipt Settlement & Offline Export (`backend/splitter.py`, `backend/settlement.py`, `frontend/export.js`)**:
   - Assign items to diners, split extras proportionally or equally with penny-exact reconciliation, persist the multi-receipt trip ledger in browser `localStorage`, export a **HiDPI PNG split card** or **CSV**, and compute a currency-isolated **"Who Pays Whom"** minimal transfer plan.

---

## Verified Local Benchmark Results (Summary)

Full per-example screenshots, raw Pass-1 VisionPsy2 outputs, Pass-2 corrections, and failure analysis are in **[RESULTS.md](RESULTS.md)**.

| Example | Difficulty | Pass-1 Result | Pass-2 / Audit Self-Heal | Final Outcome |
|---|---|---|---|---|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4 items) | None needed | **PASS (4/4)** (~2.2 s) |
| 2. Multi-Qty Dim Sum + 10% Service + Discount (HKD) | `moderate` | PASS (4/4 items) | None needed | **PASS (4/4)** (~2.1 s) |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | **PASS (5/5)** (after `+2.5°` auto-deskew) | **Auto-Deskew + Pass 2A confirm** | **VERIFIED PASS (5/5)** (~3.0 s) |
| 4. Obscured Dual-Price Ink Blot Stress Test (USD) | `extreme` | FAIL (2 obscured prices, `-30.00`) | **Pass 2A + 2B (refused guess)** | **SAFE HUMAN REVIEW FLAGGED** (~3.8 s) |
| 5. Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.) | `real_world` | FAIL (`+3.85` VAT double-count) | **Tax-Inclusive Audit** | **AUTO-HEALED PASS (4/4)** (~2.3 s) |
| 6. Real Photo: Crumpled Cafe Receipt + Discount (IDR) | `real_world` | FAIL (`2x` qty doubled `+82,000`) | **Qty Audit + Pass 2A confirm** | **AUTO-HEALED PASS (3/3)** (~2.3 s) |
| 7. Real Photo: 6-Item Dining + Service + PB1 Tax (IDR) | `real_world` | FAIL (omitted `PB1` tax `-25,585`) | **Pass 2A footer tax recovery** | **AUTO-HEALED PASS (6/6)** (~3.8 s) |

> **Real-World Open-Licensed Benchmark Attributions:** Sample 05 (`05_real_swiss_vat.jpg`) is from Wikimedia Commons (`File:ReceiptSwiss.jpg`, CC BY-SA 3.0); Samples 06 & 07 (`06_real_crumpled_cord.jpg`, `07_real_pb1_tax_cord.jpg`) are pre-redacted real receipts from Naver CLOVA `CORD-v2` (CC-BY-4.0).

### Large-Scale Unseen Real-World Benchmark (N = 120, 3 Public Datasets)

Reproduce locally via `.venv/bin/python -m eval.run_benchmark` (machine-readable summary in [`eval/benchmark_120_summary.json`](eval/benchmark_120_summary.json)). All 120 receipts are selected strictly in dataset index order with zero cherry-picking:

| Dataset Split (Unseen) | N | Pass-1 Total Exact | Final Total Exact | Pass-1 Math OK -> Final Math OK | Auto-Verified Exact | Safe Escalated | Silent Wrong Total | Median Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `CORD-v2 test` (Asian/IDR dining) | 45 | 77.8% | **84.4%** | 46.7% -> **77.8%** | 32 (71.1%) | 5 | 2 | 3.46 s |
| `WildReceipt test` (Global smartphone) | 45 | 86.7% | **86.7%** | 20.0% -> **51.1%** | 21 (46.7%) | 5 | 1\* | 4.90 s |
| `ICDAR2019 SROIE test` (MYR thermal) | 30 | 76.7% | **83.3%** | 26.7% -> **60.0%** | 16 (53.3%) | 4 | 1 | 4.00 s |
| **OVERALL** | **120** | **80.8%** | **85.0%** | **31.7% -> 63.3% (2.0x)** | **69 (57.5%)** | **14** | **4\* (3.3%)** | **4.14 s** |

> \* **94.5% raw auto-verified precision (`95.9%` adjusted):** 1 of the 4 `Silent Wrong Total` entries (`wildreceipt_test_0043`) is a verified upstream dataset label typo (`£136.5` in the label vs `£136.95` printed verbatim on the receipt photo, which SplitCheckLocal balanced to the exact penny), leaving **3/120 (2.5%) true silent errors** across 120 diverse international receipts (**0% true silent errors on all 45 WildReceipt photos**). Same-set `v1.7.0 -> v1.8.0` A/B lift: `VERIFIED_EXACT` **50 -> 69 (+38%)**, silent wrong totals **10 -> 4 (-60%)**, zero runtime errors.

---

## Hardware, Model & Prompt Setup

- **Device Tested:** Apple MacBook Pro 14-inch, Apple M5 Pro, 24 GB Unified Memory (macOS Tahoe 26.7.3)
- **Model:** [`qvac/VisionPsy2-850M-GGUF`](https://huggingface.co/qvac/VisionPsy2-850M-GGUF) (`VisionPsy2-850M-q8_0.gguf` + `mmproj-VisionPsy2-850M-q8.gguf`, ~926 MB total)
- **Inference Server:** `llama.cpp` `llama-server` (`v1.2.0`, build `13368`, Metal GPU offload `-ngl 99`)
- **Required Decoding Flags:** `--jinja --chat-template-kwargs '{"enable_thinking":false}' --image-min-tokens 64 --image-max-tokens 16384`, greedy decoding (`temperature=0.0`, `repeat_penalty=1.0`), image placed before text.
- **Prompts:** Defined in [`backend/vision_client.py`](backend/vision_client.py) (`PASS1_PROMPT` and `PASS2_PRICE_COLUMN_PROMPT`).

---

## Quick Start (Reproduce in < 3 Minutes)

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.12)
- `llama.cpp` (`brew install llama.cpp` on macOS, or build from upstream `llama.cpp` >= `b11938`)

### 2. Install & Download Model
```bash
git clone https://github.com/ZhiyangHui/SplitCheckLocal.git
cd SplitCheckLocal

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt

# Download QVAC VisionPsy2-850M q8_0 + mmproj (~926 MB)
.venv/bin/python scripts/download_model.py --quant q8_0
```

### 3. Launch the Offline Web App (One Command)
```bash
chmod +x scripts/start_visionpsy.sh scripts/run_app.sh scripts/verify_all.sh
./scripts/run_app.sh
```
Open **http://127.0.0.1:8000** in your browser. Click any bundled sample receipt or drop your own receipt photo.

### 4. Run Offline Tests & Full Track 01 Evaluation
```bash
# Offline verification gate (syntax, imports, pytest unit/API tests, JS syntax, README/English check)
./scripts/verify_all.sh

# Live Track 01 7-receipt evaluation (requires ./scripts/start_visionpsy.sh running on port 8081)
.venv/bin/python scripts/generate_samples.py
.venv/bin/python -m eval.run_eval

# Full 120-receipt multi-source unseen real-world benchmark (downloads & caches images locally)
.venv/bin/python -m eval.run_benchmark

# Batch-process multiple receipts directly from the terminal
.venv/bin/python -m scripts.batch_split samples/01_clean_bistro.png samples/03_blurry_stained.png --diners Alice,Bob,Charlie
```

---

## Project Structure & Tool Roles

| Path | Role |
|---|---|
| `backend/config.py` | Repo-relative paths, named numerical constants, and frozen `AppSettings` |
| `backend/image_ops.py` | HEIC opener, EXIF orientation, auto-deskew, desk/ink framing, 3x price strip, shadow removal |
| `backend/privacy.py` | Local PII/card-digit pattern detection and payment-footer redaction |
| `backend/schemas.py` | Pydantic models for receipt parsing, auditing, splitting, and trip settlement |
| `backend/math_audit.py` | Deterministic arithmetic verifier (line qty, subtotal, grand total, confidence) |
| `backend/reconciler.py` | Pure-Python JSON/number sanitizer, currency normalizer, and multi-view math reconciler |
| `backend/vision_client.py` | Local pooled `llama-server` VisionPsy2-850M inference orchestrator |
| `backend/splitter.py` | Penny-exact single-receipt bill splitter |
| `backend/settlement.py` | Multi-receipt trip ledger and currency-isolated minimum-transfer settler |
| `backend/main.py` | FastAPI API and zero-build static frontend host |
| `frontend/` | Offline HTML/CSS/JS UI (`index.html`, `styles.css`, `i18n.js`, `api.js`, `export.js`, `ledger.js`, `app.js`) |
| `eval/run_eval.py` | Reproducible 7-sample Track 01 benchmark writing `RESULTS.md` and `eval/eval_results.json` |
| `eval/run_benchmark.py` | 120-receipt multi-source unseen real-world benchmark (`CORD-v2`, `WildReceipt`, `SROIE`) |
| `tests/` | Offline `pytest` unit and FastAPI `TestClient` integration tests |
| `samples/` | Four synthetic stress receipts (`01`–`04`), three CC-licensed real photos (`05`–`07`), and `ground_truth.json` |
| `scripts/` | Model download, sample generation, app launcher, and `verify_all.sh` gate |
| `docs/DEMO_SCRIPT.md` | 110-second demo storyboard and DoraHacks submission form draft |

---

## Pre-Hackathon Prototype vs. Hackathon Week (Jan 11-17, 2027) Plan

Per VisionPsy Hackathon guidelines on early prototyping, we transparently track pre-hackathon work vs. Hackathon Week deliverables:

- **Pre-Hackathon Build (Dec 2026):** Local `VisionPsy2-850M` pooled inference harness with GPU concurrency guard, 2D ink-density price-column framing (dark tables + white A4 scans), pure-Python `reconciler.py` (tax-inclusive + hallucinated tax-addition visual guard, multi-qty extended price + synced subtotal, thousands-dot/comma/unit sanitizer, 1000x Pass-2 rescaling, and Pass-2A/2B footer charge recovery), multi-receipt Who-Pays-Whom settlement engine, bilingual EN/ZH UI with combined redacted-receipt proof PNG & BOM-safe CSV export, 7 bundled benchmarks + **120-receipt unseen multi-source benchmark (`CORD-v2`, `WildReceipt`, `SROIE`)**, GitHub Actions CI, and 61-test `pytest` suite.
- **Planned Hackathon Week Additions (Jan 11-17, 2027):**
  - Fresh personal smartphone receipt field testing (including bilingual HK dining receipts and handwritten tips)
  - Community tester outreach, documented user feedback, and targeted fixes for the Community Reach Award
  - Final <=2-minute public demo video and DoraHacks Build submission
