# SplitCheckLocal

**100% Local, Privacy-First Group Receipt Auditor & Bill Splitter powered by QVAC VisionPsy2-850M.**

> Built for the **VisionPsy Hackathon: Build Agents That See** — **Track 01: Everyday Apps**.

## Why SplitCheckLocal?

Splitting group restaurant or grocery receipts is an everyday headache—especially when thermal paper is faded, wrinkled, or coffee-stained. Uploading personal receipts (which often carry timestamps, locations, partial card digits, and spending habits) to cloud LLM APIs sacrifices privacy, while naive single-pass OCR silently splits wrong totals when a blurry digit like `18.80` gets misread as `18.00`.

**SplitCheckLocal** runs **100% offline** on a consumer laptop using **QVAC VisionPsy2-850M** and wraps it in a **Multi-View Visual Re-Read + Deterministic Math-Invariant Verification** loop:

1. **Pass 1 — Local Full-Receipt Extraction (`VisionPsy2-850M`)**: Reads merchant, currency, line items (`qty`, `unit_price`, `line_total`), subtotal, tax, service charge, tip, discount, and visual confidence into structured JSON.
2. **Deterministic Math-Invariant Audit (`backend/math_audit.py`)**: Pure Python verification checks:
   - `qty * unit_price == line_total`
   - `sum(line_totals) == subtotal`
   - `subtotal + tax + service_charge + tip - discount == total`
3. **Pass 2 — Auto-Triggered 3× Zoomed Price-Column Re-Read & Cross-Pass Reconciliation (`backend/vision_client.py`)**:
   - Whenever Pass 1 fails any math invariant or flags blurry/low-confidence regions, SplitCheckLocal crops the right-aligned price column, upscales 3×, applies autocontrast + unsharp masking, and asks **local VisionPsy2-850M** to re-read the numbers cleanly.
   - Our deterministic reconciler compares **only** the disputed items where Pass 1 and Pass 2 disagreed and checks if a **unique** combination of actually observed VisionPsy2 values satisfies both subtotal and grand total invariants (zero invented digits!).
   - If ambiguity still remains, the UI flags the exact discrepancy and lets the user fix it inline with 1-click live re-audit.
4. **Penny-Exact Group Bill Splitter (`backend/splitter.py`)**: Assign items to individual diners or shared groups, split tax/service/tip/discount proportionally or equally, reconcile rounding cents transparently, and copy a ready-to-send summary.

---

## Verified Local Benchmark Results (Summary)

Full per-example screenshots, raw Pass-1 VisionPsy2 outputs, Pass-2 corrections, and failure analysis are in **[RESULTS.md](RESULTS.md)**.

| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Total Latency (Apple M5 Pro) |
|---|---|---|---|---|---|---|---|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4 items) | PASS | No | PASS (4/4 items) | PASS | **1.92 s** |
| 2. Multi-Qty Dim Sum + 10% Service + Discount (HKD) | `moderate` | PASS (4/4 items) | PASS | No | PASS (4/4 items) | PASS | **1.94 s** |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | FAIL (4/5 items; `18.80` → `18.00`) | FAIL (`-0.80`) | **Yes** | **PASS (5/5 items)** | **PASS** | **3.03 s** |

---

## Hardware, Model & Prompt Setup

- **Device Tested:** Apple MacBook Pro 14-inch, Apple M5 Pro, 24 GB Unified Memory (macOS Tahoe 26.7.3)
- **Model:** [`qvac/VisionPsy2-850M-GGUF`](https://huggingface.co/qvac/VisionPsy2-850M-GGUF) (`VisionPsy2-850M-q8_0.gguf` + `mmproj-VisionPsy2-850M-q8.gguf`, ~926 MB total)
- **Inference Server:** `llama.cpp` `llama-server` (`v1.2.0`, build `13368`, Metal GPU offload `-ngl 99`)
- **Required Decoding Flags:** `--jinja --chat-template-kwargs '{"enable_thinking":false}' --image-min-tokens 64 --image-max-tokens 16384`, greedy decoding (`temperature=0.0`, `repeat_penalty=1.0`), image placed before text.
- **Prompts:** Defined cleanly in [`backend/vision_client.py`](backend/vision_client.py) (`PASS1_PROMPT` and `PASS2_PRICE_COLUMN_PROMPT`).

---

## Quick Start (Reproduce in < 3 Minutes)

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.12)
- `llama.cpp` (`brew install llama.cpp` on macOS, or build from upstream `llama.cpp` >= `b11938`)

### 2. Install & Download Model
```bash
git clone https://github.com/ZhiyangHui/SplitCheckLocal.git SplitCheckLocal
cd SplitCheckLocal

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Download QVAC VisionPsy2-850M q8_0 + mmproj (~926 MB)
.venv/bin/python scripts/download_model.py --quant q8_0
```

### 3. Launch the Offline Web App (One Command)
```bash
chmod +x scripts/start_visionpsy.sh scripts/run_app.sh
./scripts/run_app.sh
```
Open **http://127.0.0.1:8000** in your browser. Click any of the 3 bundled sample receipts or drag-and-drop your own receipt photo.

### 4. Reproduce the Automated Track 01 Evaluation (`RESULTS.md`)
With `./scripts/start_visionpsy.sh` running in terminal 1, run:
```bash
.venv/bin/python scripts/generate_samples.py   # optional: regenerate deterministic synthetic samples
.venv/bin/python eval/run_eval.py              # runs all 3 samples and regenerates RESULTS.md
```

---

## Project Structure & Tool Roles

| Path | Role |
|---|---|
| `scripts/download_model.py` | Downloads official `qvac/VisionPsy2-850M-GGUF` weights and `mmproj` projector |
| `scripts/start_visionpsy.sh` | Starts local `llama-server` with Metal offload and VisionPsy2 non-thinking flags |
| `scripts/run_app.sh` | One-command launcher for both local `llama-server` and the FastAPI web app |
| `scripts/generate_samples.py` | Generates 3 reproducible fictional receipts + `samples/ground_truth.json` |
| `backend/vision_client.py` | Calls local VisionPsy2-850M (Pass 1 full receipt + Pass 2 zoomed 3× price strip) and reconciles multi-view disagreements |
| `backend/math_audit.py` | Deterministic math-invariant verifier (line multiplication, subtotal, grand total, visual confidence) |
| `backend/splitter.py` | Penny-exact group bill splitter with proportional/equal extras distribution |
| `backend/main.py` | FastAPI API + zero-build static frontend server |
| `frontend/index.html` | Self-contained 100% offline UI (sample switcher, upload, Pass-2 visual diff inspector, inline review, group split) |
| `eval/run_eval.py` | Reproducible benchmark script that generates `RESULTS.md` and `eval/eval_results.json` |

---

## Pre-Hackathon Prototype vs. Hackathon Week (Jan 11–17, 2027) Plan

Per VisionPsy Hackathon guidelines on early prototyping, we transparently track what was prototyped early vs. what will be built during Hackathon Week:

- **Pre-Hackathon Prototype (Dec 2026):** Local `VisionPsy2-850M` inference harness (`llama.cpp` Metal), 3 synthetic benchmark receipts, deterministic math auditor, Multi-View Pass-2 zoomed price-column reconciler, and initial offline web UI.
- **Planned Hackathon Week Improvements (Jan 11–17, 2027):**
  - Adaptive row-level bounding/strip cropping for skewed and multi-column real-world mobile photos
  - Real-world multi-receipt test set (including bilingual Chinese/English HK receipts with handwritten tips) & community tester feedback for the Community Reach Award
  - Exportable share cards (image/CSV/WeChat-WhatsApp text format) and final <=2-minute public demo video
