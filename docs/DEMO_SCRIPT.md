# SplitCheckLocal - Demo Video Storyboard & Submission Draft

Target length: **1 minute 50 seconds** (strictly under the 2-minute VisionPsy Hackathon cap).
Record with Wi-Fi disabled (or clearly highlighted as 100% local on `127.0.0.1`) so judges
immediately see zero cloud calls.

---

## 110-Second Video Storyboard

| Time | On Screen | Narration Points |
|---|---|---|
| `0:00 - 0:15` | SplitCheckLocal UI at `http://127.0.0.1:8000` showing green `VisionPsy2-850M Local Ready` and `100% Offline` pills. | Introduce the everyday problem: splitting restaurant bills without uploading private receipts to cloud APIs or letting blurry digits silently break totals. |
| `0:15 - 0:35` | Click **Sample 02 (HKD Dim Sum + 10% Service Charge + Discount)** (~2 s). Show exact items, green `Math-Invariant Audit Passed` formula bar, toggle diners on items, click **+ Add to Trip Ledger** (`Paid By: Alice`). | Show fast ~2-second local VisionPsy2-850M extraction handling multi-quantity rows, service charges, and negative discounts accurately. |
| `0:35 - 1:05` | Click **Sample 03 (Blurry, Tilted & Coffee-Stained Thermal Receipt)** (~3 s). Highlight the blue **Auto-Healed** banner, the left-hand **Pass-2 3x Zoomed Price Strip**, and the raw trace (`18.00 -> 18.80`). Click **+ Add to Trip Ledger** (`Paid By: Bob`). | Show the tricky case: Pass 1 misread `18.80` as `18.00`, deterministic math caught `-0.80`, Pass 2 cropped and upscaled the price column 3x locally, and cross-pass math reconciliation uniquely recovered `18.80` with zero invented digits. |
| `1:05 - 1:30` | Click **Sample 04 (Obscured Price Ink Blot)**. Show that VisionPsy2 infers `24.00` from `2x @ 12.00` yet flags `Crispy Duck Tacos` as `Low Conf`, triggering the red **Human Verification Needed** banner and row highlight. Confirm the price inline, watch it turn green, and click **Download PNG Card**. | Show safety on obscured receipts: even when arithmetic balances, low visual confidence still requires explicit 1-click human confirmation before exporting an offline PNG card. |
| `1:30 - 1:50` | Scroll to **Section 5: Multi-Receipt Trip Ledger & Who-Pays-Whom Settlement** showing isolated USD/HKD minimal transfer cards, then flash terminal running `./scripts/verify_all.sh`. | Wrap up with multi-receipt minimal transfers and 1-command reproducibility (`./scripts/run_app.sh` and `./scripts/verify_all.sh`). |

---

## DoraHacks Submission Form Answers (Draft)

### Question 1: Model Setup
- **Model:** `qvac/VisionPsy2-850M-GGUF` (`VisionPsy2-850M-q8_0.gguf` + `mmproj-VisionPsy2-850M-q8.gguf`, ~926 MB total).
- **Runtime:** Upstream `llama.cpp` `llama-server` (`v1.2.0`, build `13368`, Metal GPU offload `-ngl 99`) running 100% locally on an Apple MacBook Pro 14-inch (Apple M5 Pro, 24 GB Unified Memory, macOS Tahoe 26.7.3).
- **Decoding Settings:** `--jinja --chat-template-kwargs '{"enable_thinking":false}' --image-min-tokens 64 --image-max-tokens 16384`, greedy decoding (`temperature=0.0`, `repeat_penalty=1.0`), image placed before text in every request.

### Question 2: Where to Find Your Results
- Full Track 01 evaluation table, embedded receipt images, expected vs. raw Pass-1 VisionPsy2 outputs, Pass-2 corrections, and failure analysis are in `RESULTS.md` at the repository root (machine-readable traces in `eval/eval_results.json`).
- Reproduce via `./scripts/start_visionpsy.sh` and `.venv/bin/python -m eval.run_eval`, plus offline unit/API tests via `./scripts/verify_all.sh`.

### Question 3: One Difficult Case You'd Like Research to Improve
- **Case:** `samples/03_blurry_stained.png` (faded thermal paper, coffee-ring stain across right-aligned prices, diagonal crease shadow, camera tilt, and Gaussian blur).
- **Finding:** On the full blurry receipt, `VisionPsy2-850M` misread `18.80` as `18.00` while still marking `confidence: "high"`. Cropping and upscaling the price column 3x recovered `18.80` in ~0.7 s, though unsharp masking near the coffee stain shifted `3.50` to `3.90` (resolved via our cross-pass math reconciler).
- **Request:** Lightweight native bounding-box grounding for key-value cells and better-calibrated per-field visual confidence scores on degraded documents so edge apps can re-read only the exact uncertain cell without full-strip heuristics.

---

## Community Reach Award Checklist (Jan 11-17, 2027)
1. Share the public GitHub repo with 2-3 classmates or friends and ask them to run `./scripts/run_app.sh` with a real café/dinner receipt photo.
2. Collect concrete feedback publicly (e.g., GitHub Issue comment, X/LinkedIn reply, or Discord thread) noting what worked or broke on real smartphone photos.
3. Implement at least one improvement based on their feedback during Jan 11-17 and summarize what you learned in the Community Reach submission field.
