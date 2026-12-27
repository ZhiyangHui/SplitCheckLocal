# SplitCheckLocal - Demo Video Storyboard & Submission Draft

Target length: **1 minute 50 seconds** (strictly under the 2-minute VisionPsy Hackathon cap).
Record with Wi-Fi disabled (or clearly highlighted as 100% local on `127.0.0.1`) so judges
immediately see zero cloud calls.

---

## 110-Second Video Storyboard

| Time | On Screen | Narration Points |
|---|---|---|
| `0:00 - 0:15` | SplitCheckLocal UI at `http://127.0.0.1:8000` showing green `VisionPsy2-850M Local Ready`, `100% Offline · Zero Cloud Uploads`, and English/Chinese toggle. | Introduce the everyday problem: splitting group dining bills offline without uploading personal receipts to cloud APIs or letting blurry OCR digits silently break totals. |
| `0:15 - 0:40` | Click **Sample 05 (Real Photo: Swiss Mountain Restaurant, CHF)** (~2.4 s). Show desk auto-trim, primary currency `CHF` (ignoring EUR reference), blue **Auto-Healed** tax-inclusive banner (`tax: 3.85 -> 0.00`), toggle **Blur Footer**, and click **Download Proof + Receipt** to show the combined redacted-receipt + split card PNG. | Show real-world photo handling: local VisionPsy2 reads a real thermal receipt on a wooden desk, deterministic tax-inclusive auditing prevents double-charging 7.6% MwSt, and one click exports a redacted side-by-side proof image for group chat. |
| `0:40 - 1:05` | Click **Sample 03 (Blurry, Tilted & Coffee-Stained)** (~3.0 s) to show `Auto-Deskew +2.5°` turning a blurred tilted bill into an exact Pass-1 `5/5` match confirmed by Pass 2A; then click **Sample 07 (Real 6-Item Photo, IDR)** to highlight Pass-2A recovering the omitted local `PB1` tax (`25,585`) verbatim from the 3x zoomed footer. Add to Trip Ledger. | Show both optical normalization (`Auto-Deskew` straightens handheld tilt before Pass 1) and multi-view reconciliation (3x zoomed price strip recovers omitted local tax `PB1` with zero invented digits). |
| `1:05 - 1:30` | Click **Sample 04 (Obscured Dual-Price Ink Blot)**. Show VisionPsy2 honestly outputting `"black oval"` / `"unknown"`, red **Human Verification Needed** banner (`-30.00` gap), edit the obscured prices inline (or click **Reset to AI**), and verify instant green audit. | Show safe refusal to hallucinate: when two adjacent prices are genuinely illegible, neither Pass 1 nor Pass 2 invents numbers; the UI blocks silent errors and guides instant inline confirmation. |
| `1:30 - 1:50` | Load **Sample 01 (USD)** (`Paid By: Bob`) -> **+ Add to Trip Ledger**, scroll to **Section 5: Who-Pays-Whom Settlement** showing minimal transfers, then flash terminal running `./scripts/verify_all.sh` (61 tests passing) and our 120-receipt multi-source benchmark summary table. | Wrap up with multi-receipt minimal transfers, 2.0x math-verified lift across 120 unseen real receipts (CORD-v2, WildReceipt, SROIE; 94.5% raw / 95.9% adjusted auto-verified precision), and 1-command reproducibility (`./scripts/run_app.sh`). |

---

## DoraHacks Submission Form Answers (Draft)

### Question 1: Model Setup
- **Model:** `qvac/VisionPsy2-850M-GGUF` (`VisionPsy2-850M-q8_0.gguf` + `mmproj-VisionPsy2-850M-q8.gguf`, ~926 MB total).
- **Runtime:** Upstream `llama.cpp` `llama-server` (`v1.2.0`, build `13368`, Metal GPU offload `-ngl 99`) running 100% locally on an Apple MacBook Pro 14-inch (Apple M5 Pro, 24 GB Unified Memory, macOS Tahoe 26.7.3).
- **Decoding Settings:** `--jinja --chat-template-kwargs '{"enable_thinking":false}' --image-min-tokens 64 --image-max-tokens 16384`, greedy decoding (`temperature=0.0`, `repeat_penalty=1.0`), image placed before text in every request.

### Question 2: Where to Find Your Results
- Full Track 01 7-receipt deep-dive evaluation table (4 synthetic stress cases + 3 CC-licensed real photos) AND our **120-receipt multi-source unseen benchmark** (`CORD-v2 test` N=45, `WildReceipt test` N=45, `ICDAR2019 SROIE test` N=30) are in `RESULTS.md` at the repository root (machine-readable artifacts in `eval/eval_results.json` and `eval/benchmark_120_summary.json`).
- Reproduce via `./scripts/start_visionpsy.sh`, `.venv/bin/python -m eval.run_eval`, `.venv/bin/python -m eval.run_benchmark`, and `./scripts/verify_all.sh` (also automated in GitHub Actions CI).

### Question 3: One Difficult Case You'd Like Research to Improve
- **Case:** `samples/03_blurry_stained.png` (faded thermal paper, coffee-ring stain across right-aligned prices, diagonal crease shadow, camera tilt, and blur), corroborated across 120 unseen real-world receipts from `CORD-v2`, `WildReceipt`, and `ICDAR2019 SROIE`.
- **Finding:** Across 127 evaluated receipts, `VisionPsy2-850M` shows four recurring failure modes: (1) overconfident single-digit blur errors (`18.80 -> 18.00` still tagged `confidence: "high"`), (2) inclusive-tax arithmetic hallucination (`SROIE` VAT/GST-inclusive bills where the model invents an unprinted `subtotal + tax` total), (3) doubling already-extended multi-quantity prices and recomputing `subtotal` from the doubled sum, and (4) truncating 3-digit dot-thousands (`63.000 -> 63.00`) in full-page Pass 1 even when 3x zoomed Pass 2 preserves all three zeros.
- **Request:** Lightweight native bounding-box grounding for key-value cells, better-calibrated per-field visual uncertainty on degraded text, stricter verbatim copying of printed totals on tax-inclusive receipts, and broader international thousands-separator/multi-quantity training coverage.

---

## Community Reach Award Checklist (Jan 11-17, 2027)
1. Share the public GitHub repo with 2-3 classmates or friends and ask them to run `./scripts/run_app.sh` with a real cafe/dinner receipt photo.
2. Collect concrete feedback publicly (e.g., GitHub Issue comment, X/LinkedIn reply, or Discord thread) noting what worked or broke on real smartphone photos.
3. Implement at least one improvement based on their feedback during Jan 11-17 and summarize what you learned in the Community Reach submission field.
