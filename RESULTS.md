# SplitCheckLocal — Track 01 Evaluation Results (`RESULTS.md`)

## Test Environment & Model Setup
- **Device:** Apple M5 Pro, 24 GB Unified Memory (Darwin 25.6.0)
- **Model:** `qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)` (100% local offline inference, `temperature=0.0`, `repeat_penalty=1.0`, `enable_thinking=False`, `--image-min-tokens 64 --image-max-tokens 16384`)
- **Verification Architecture:** Local VisionPsy2-850M Pass-1 Extraction → Deterministic Math-Invariant Audit (`qty * unit_price`, `sum(items) == subtotal`, `subtotal + tax + service + tip - discount == total`) → Automatic Contrast-Enhanced Pass-2 Re-Read when discrepancies or low visual confidence are detected → Human-in-the-Loop Highlighted Review.
- **How to Reproduce:** Run `./scripts/start_visionpsy.sh` in terminal 1, then `.venv/bin/python eval/run_eval.py` in terminal 2.

## Summary Table

| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Needs Human Review | Total Latency |
|---|---|---|---|---|---|---|---|---:|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4 items) | PASS | No | PASS (4/4 items) | PASS | No | 1924 ms |
| 2. Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD) | `moderate` | PASS (4/4 items) | PASS | No | PASS (4/4 items) | PASS | No | 1937 ms |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | FAIL (4/5 items) | FAIL | Yes | PASS (5/5 items) | PASS | No | 3030 ms |

---
## Example 1: Clean Bistro Receipt (USD)
**Scenario:** Clean printed restaurant bill with 4 items, sales tax, and included tip.

### 1. Input Image
![Clean Bistro Receipt (USD)](samples/01_clean_bistro.png)

### 2. Expected Result
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 |
| 4 | Tiramisu Share Plate | 1 | 15.50 | 15.50 |

- **Expected Totals:** Subtotal=`82.00` | Tax=`7.38` | Service=`0.00` | Tip=`14.00` | Discount=`-0.00` | **Grand Total=`103.38`**

### 3. Original VisionPsy2-850M Answer (Pass 1 — 1920 ms)
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 | `high` | - |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 | `high` | - |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 | `medium` | - |
| 4 | Tiramisu Share Plate | 1 | 15.50 | 15.50 | `high` | - |

- **Totals:** Subtotal=`82.0` | Tax=`7.38` | Service=`0.00` | Tip=`14.00` | Discount=`-0.00` | **Grand Total=`103.38`**

**Pass-1 Deterministic Audit Findings:**
- All math invariants satisfied on Pass 1.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "HARBOR STREET BISTRO",
  "currency": "USD",
  "date": "2026-12-20",
  "items": [
    {
      "name": "Truffle Mushroom Pasta",
      "quantity": 1,
      "unit_price": 24.50,
      "line_total": 24.50,
      "confidence": "high"
    },
    {
      "name": "Grilled Atlantic Salmon",
      "quantity": 1,
      "unit_price": 31.00,
      "line_total": 31.00,
      "confidence": "high"
    },
    {
      "name": "Craft Citrus Soda",
      "quantity": 2,
      "unit_price": 5.50,
      "line_total": 11.00,
      "confidence": "medium"
    },
    {
      "name": "Tiramisu Share Plate",
      "quantity": 1,
      "unit_price": 15.50,
      "line_total": 15.50,
      "confidence": "high"
    }
  ],
  "subtotal": 82.00,
  "tax": 7.38,
  "service_charge": 0.00,
  "tip": 14.00,
  "discount": 0.00,
  "total": 103.38,
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 1924 ms)
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 | `high` | - |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 | `high` | - |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 | `medium` | - |
| 4 | Tiramisu Share Plate | 1 | 15.50 | 15.50 | `high` | - |

- **Totals:** Subtotal=`82.0` | Tax=`7.38` | Service=`0.00` | Tip=`14.00` | Discount=`-0.00` | **Grand Total=`103.38`**

**Corrections & Safeguards Marked:**
- None needed — Pass 1 passed all deterministic math checks with high confidence.
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## Example 2: Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD)
**Scenario:** Multi-quantity line items with 10% service charge and negative member discount.

### 1. Input Image
![Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD)](samples/02_dimsum_discount.png)

### 2. Expected Result
- **Merchant:** VICTORIA HARBOUR DIM SUM | **Currency:** HKD

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | Shrimp Har Gow | 2 | 42.00 | 84.00 |
| 2 | Pork Siu Mai | 3 | 36.00 | 108.00 |
| 3 | Crispy Roast Pork | 1 | 78.00 | 78.00 |
| 4 | Pu-erh Tea Charge | 2 | 17.00 | 34.00 |

- **Expected Totals:** Subtotal=`304.00` | Tax=`0.00` | Service=`30.40` | Tip=`0.00` | Discount=`-20.00` | **Grand Total=`314.40`**

### 3. Original VisionPsy2-850M Answer (Pass 1 — 1934 ms)
- **Merchant:** VICTORIA HARBOUR DIM SUM | **Currency:** HKD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Shrimp Har Gow | 2 | 42.00 | 84.00 | `high` | - |
| 2 | Pork Siu Mai | 3 | 36.00 | 108.00 | `high` | - |
| 3 | Crispy Roast Pork | 1 | 78.00 | 78.00 | `high` | - |
| 4 | Pu-erh Tea Charge | 2 | 17.00 | 34.00 | `high` | - |

- **Totals:** Subtotal=`304.0` | Tax=`0.00` | Service=`30.40` | Tip=`0.00` | Discount=`-20.00` | **Grand Total=`314.4`**

**Pass-1 Deterministic Audit Findings:**
- All math invariants satisfied on Pass 1.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "VICTORIA HARBOUR DIM SUM",
  "currency": "HKD",
  "date": "2026-12-22",
  "items": [
    {
      "name": "Shrimp Har Gow",
      "quantity": 2,
      "unit_price": 42.00,
      "line_total": 84.00,
      "confidence": "high"
    },
    {
      "name": "Pork Siu Mai",
      "quantity": 3,
      "unit_price": 36.00,
      "line_total": 108.00,
      "confidence": "high"
    },
    {
      "name": "Crispy Roast Pork",
      "quantity": 1,
      "unit_price": 78.00,
      "line_total": 78.00,
      "confidence": "high"
    },
    {
      "name": "Pu-erh Tea Charge",
      "quantity": 2,
      "unit_price": 17.00,
      "line_total": 34.00,
      "confidence": "high"
    }
  ],
  "subtotal": 304.00,
  "tax": 0.00,
  "service_charge": 30.40,
  "tip": 0.00,
  "discount": 20.00,
  "total": 314.40,
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 1937 ms)
- **Merchant:** VICTORIA HARBOUR DIM SUM | **Currency:** HKD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Shrimp Har Gow | 2 | 42.00 | 84.00 | `high` | - |
| 2 | Pork Siu Mai | 3 | 36.00 | 108.00 | `high` | - |
| 3 | Crispy Roast Pork | 1 | 78.00 | 78.00 | `high` | - |
| 4 | Pu-erh Tea Charge | 2 | 17.00 | 34.00 | `high` | - |

- **Totals:** Subtotal=`304.0` | Tax=`0.00` | Service=`30.40` | Tip=`0.00` | Discount=`-20.00` | **Grand Total=`314.4`**

**Corrections & Safeguards Marked:**
- None needed — Pass 1 passed all deterministic math checks with high confidence.
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## Example 3: Blurry, Tilted & Coffee-Stained Thermal Receipt (USD)
**Scenario:** Faded thermal ink, coffee ring smudge over prices, crease shadow, slight tilt, and camera blur.

### 1. Input Image
![Blurry, Tilted & Coffee-Stained Thermal Receipt (USD)](samples/03_blurry_stained.png)

### 2. Expected Result
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | Spicy Tonkotsu Ramen | 1 | 18.80 | 18.80 |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 |

- **Expected Totals:** Subtotal=`76.00` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

### 3. Original VisionPsy2-850M Answer (Pass 1 — 2270 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkotsu Ramen | 1 | 18.00 | 18.00 | `high` | - |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `high` | - |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `high` | - |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `medium` | - |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Pass-1 Deterministic Audit Findings:**
- `[ERROR] SUBTOTAL_MISMATCH`: Sum of extracted items (75.20) does not match reported subtotal (76.00); discrepancy is -0.80.
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (93.66) != reported total (94.46); discrepancy is -0.80.
- `[WARNING] BLURRY_OR_DAMAGED_IMAGE`: VisionPsy2 flagged this receipt as blurry, faded, or partially obscured.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "NIGHT OWL RAMEN HOUSE",
  "currency": "USD",
  "date": "2026-12-24",
  "items": [
    {
      "name": "Spicy Tonkotsu Ramen",
      "quantity": 1,
      "unit_price": 18.00,
      "line_total": 18.00,
      "confidence": "high"
    },
    {
      "name": "Black Garlic Shoyu Ramen",
      "quantity": 1,
      "unit_price": 17.50,
      "line_total": 17.50,
      "confidence": "high"
    },
    {
      "name": "Pan-Fried Gyoza",
      "quantity": 2,
      "unit_price": 8.60,
      "line_total": 17.20,
      "confidence": "high"
    },
    {
      "name": "Matcha Highball",
      "quantity": 2,
      "unit_price": 9.50,
      "line_total": 19.00,
      "confidence": "high"
    },
    {
      "name": "Soft-Boiled Egg Extra",
      "quantity": 1,
      "unit_price": 3.50,
      "line_total": 3.50,
      "confidence": "medium"
    }
  ],
  "subtotal": 76.00,
  "tax": 6.46,
  "service_charge": 0.00,
  "tip": 12.00,
  "discount": 0.00,
  "total": 94.46,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["stained" ]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3030 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkotsu Ramen | 1 | 18.80 | 18.80 | `medium` | Auto-corrected from Pass-1 18.00 -> Pass-2 zoomed crop 18.80 (verified by subtotal/total math invariant) |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `high` | - |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `high` | - |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `medium` | - |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`unique_math_verified_correction`): Disputed readings between full-page Pass 1 and 3x zoomed price strip: item[1] (18.00 vs 18.80). Exactly 1 combination satisfied both subtotal (76.00) and grand total (94.46) invariants with zero invented digits. | Changes: Spicy Tonkotsu Ramen: 18.00 -> 18.80 (from 3x zoomed strip)
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## What Might Still Go Wrong (Failure Modes & Limitations)
1. **Compensating OCR Errors (Silent Math Pass):** If two separate line items are misread by equal and opposite amounts (e.g., `+1.00` on item A and `-1.00` on item B), the subtotal sum invariant still passes even though individual diner shares would be slightly off. Mitigation: highlight low-confidence items individually and support quick inline visual review.
2. **Handwritten Tips & Overlapping Pen Scribbles:** Bar/restaurant receipts with messy cursive handwritten tip additions and poorly written grand totals can confuse both OCR and subtotal math if the diner wrote an arithmetic mistake by hand.
3. **Multi-Page, Folded, or Heavily Skewed Receipts:** Extreme perspective distortion (>15 deg) or tightly folded lines can hide an entire item row; if both an item and the subtotal are missing, deterministic checks cannot detect the omitted row.
4. **Non-Standard Tax-Inclusive / Dual-Currency Layouts:** Receipts mixing tax-inclusive items with tax-exclusive items or multi-currency loyalty points can trigger false-positive math warnings until explicitly modeled.

## One Difficult Case We'd Like QVAC Research to Improve
- **Case:** `samples/03_blurry_stained.png` (low-contrast faded thermal receipt with coffee-ring stain over right-aligned prices, diagonal crease shadow, slight camera rotation, and Gaussian blur).
- **Observation:** Even when `VisionPsy2-850M` achieves strong OCR on clean and multi-quantity receipts, small stained/blurry price digits and subtle visual-uncertainty calibration (`confidence: "low"` vs `"high"`) remain challenging for an 850M model without explicit bounding-box localization.
- **Research Request:** Native lightweight **region grounding / bounding boxes** for key-value pairs and better-calibrated **per-token/per-field uncertainty signals** on degraded/low-contrast documents would let local edge apps automatically crop only the exact uncertain price cell instead of re-reading the full receipt.
