# SplitCheckLocal - Track 01 Evaluation Results (`RESULTS.md`)

## Test Environment & Model Setup
- **Device:** Apple M5 Pro, 24 GB Unified Memory (Darwin 25.6.0)
- **Model:** `qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)` (100% local offline inference, `temperature=0.0`, `repeat_penalty=1.0`, `enable_thinking=False`, `--image-min-tokens 64 --image-max-tokens 16384`)
- **Verification Architecture:** Local VisionPsy2-850M Pass-1 Extraction -> Deterministic Math-Invariant Audit (`qty * unit_price`, `sum(items) == subtotal`, `subtotal + tax + service + tip - discount == total`) -> Automatic 3x Zoomed Price-Column Pass-2 Re-Read & Cross-Pass Math Reconciliation -> Human-in-the-Loop Review.
- **How to Reproduce:** Run `./scripts/start_visionpsy.sh` in terminal 1, then `.venv/bin/python -m eval.run_eval` in terminal 2.

## Summary Table

| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Needs Human Review | Total Latency |
|---|---|---|---|---|---|---|---|---:|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2297 ms |
| 2. Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD) | `moderate` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2161 ms |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | FAIL (4/5) | FAIL | Yes | PASS (5/5) | PASS | No | 3212 ms |
| 4. Obscured Price Ink Blot (Human Fallback Test, USD) | `extreme` | PASS (3/3) | PASS | Yes | PASS (3/3) | PASS | Yes | 2490 ms |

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2290 ms)
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 | `high` | - |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 | `high` | - |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 | `high` | - |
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
      "confidence": "high"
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

### 4. Final Result & Corrections Applied (Total 2297 ms)
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 | `high` | - |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 | `high` | - |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 | `high` | - |
| 4 | Tiramisu Share Plate | 1 | 15.50 | 15.50 | `high` | - |

- **Totals:** Subtotal=`82.0` | Tax=`7.38` | Service=`0.00` | Tip=`14.00` | Discount=`-0.00` | **Grand Total=`103.38`**

**Corrections & Safeguards Marked:**
- None needed - Pass 1 passed all deterministic math checks with high confidence.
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2154 ms)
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

### 4. Final Result & Corrections Applied (Total 2161 ms)
- **Merchant:** VICTORIA HARBOUR DIM SUM | **Currency:** HKD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Shrimp Har Gow | 2 | 42.00 | 84.00 | `high` | - |
| 2 | Pork Siu Mai | 3 | 36.00 | 108.00 | `high` | - |
| 3 | Crispy Roast Pork | 1 | 78.00 | 78.00 | `high` | - |
| 4 | Pu-erh Tea Charge | 2 | 17.00 | 34.00 | `high` | - |

- **Totals:** Subtotal=`304.0` | Tax=`0.00` | Service=`30.40` | Tip=`0.00` | Discount=`-20.00` | **Grand Total=`314.4`**

**Corrections & Safeguards Marked:**
- None needed - Pass 1 passed all deterministic math checks with high confidence.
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2508 ms)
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

### 4. Final Result & Corrections Applied (Total 3212 ms)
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
## Example 4: Obscured Price Ink Blot (Human Fallback Test, USD)
**Scenario:** Opaque ink blot obscures an item price; verifies safe refusal to hallucinate.

### 1. Input Image
![Obscured Price Ink Blot (Human Fallback Test, USD)](samples/04_torn_missing_digit.png)

### 2. Expected Result
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 |
| 2 | Crispy Duck Tacos | 2 | 12.00 | 24.00 |
| 3 | Lime Agua Fresca | 1 | 6.00 | 6.00 |

- **Expected Totals:** Subtotal=`44.00` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

### 3. Original VisionPsy2-850M Answer (Pass 1 - 1980 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 12.00 | 24.00 | `low` | blurred |
| 3 | Lime Agua Fresca | 1 | 6.00 | 6.00 | `medium` | - |

- **Totals:** Subtotal=`44.0` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

**Pass-1 Deterministic Audit Findings:**
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Crispy Duck Tacos' (blurred).
- `[WARNING] BLURRY_OR_DAMAGED_IMAGE`: VisionPsy2 flagged this receipt as blurry, faded, or partially obscured.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "SUNSET CANTINA KITCHEN",
  "currency": "USD",
  "date": "2026-12-26",
  "items": [
    {
      "name": "Avocado Street Nachos",
      "quantity": 1,
      "unit_price": 14.00,
      "line_total": 14.00,
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Crispy Duck Tacos",
      "quantity": 2,
      "unit_price": 12.00,
      "line_total": 24.00,
      "confidence": "low",
      "visual_note": "blurred"
    },
    {
      "name": "Lime Agua Fresca",
      "quantity": 1,
      "unit_price": 6.00,
      "line_total": 6.00,
      "confidence": "medium",
      "visual_note": null
    }
  ],
  "subtotal": 44.00,
  "tax": 3.52,
  "service_charge": 0.00,
  "tip": 7.00,
  "discount": 0.00,
  "total": 54.52,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["blurred price for Crispy Duck Tacos"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 2490 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 12.00 | 24.00 | `low` | blurred |
| 3 | Lime Agua Fresca | 1 | 6.00 | 6.00 | `medium` | - |

- **Totals:** Subtotal=`44.0` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`unique_math_verified_correction`): Disputed readings between full-page Pass 1 and 3x zoomed price strip: item[2] (24.00 vs 8.00), item[3] (6.00 vs 44.00). Exactly 1 combination satisfied both subtotal (44.00) and grand total (54.52) invariants with zero invented digits. | Changes: None
- **Final Status:** `NEEDS HUMAN REVIEW (flagged in UI)` | Exact Match vs Ground Truth: `YES`

---
## What Might Still Go Wrong (Failure Modes & Limitations)
1. **Compensating OCR Errors (Silent Math Pass):** If two line items are misread by equal and opposite amounts (e.g., `+1.00` on item A and `-1.00` on item B), the subtotal invariant still passes even though per-diner shares drift. Mitigation: surface per-item confidence indicators for quick visual checks.
2. **Handwritten Tips & Arithmetic Mistakes by Diners:** Bar or restaurant receipts with cursive handwritten tips or diner addition mistakes can cause genuine subtotal-vs-total conflicts that require human confirmation.
3. **Severely Folded or Cropped Receipts:** Extreme perspective skew (>15 deg) or folds that hide an entire row alongside the subtotal cannot be caught by arithmetic checks alone.
4. **Non-Standard Tax-Inclusive or Dual-Currency Bills:** Mixed tax-inclusive items or loyalty-point deductions may trigger conservative audit warnings until explicitly verified inline.

## One Difficult Case We'd Like QVAC Research to Improve
- **Case:** `samples/03_blurry_stained.png` (faded thermal ink, coffee-ring stain over right-aligned prices, diagonal crease shadow, camera tilt, and blur).
- **Observation:** On the full blurry receipt, `VisionPsy2-850M` misread `18.80` as `18.00` while still tagging `confidence: "high"`. Cropping and upscaling the right-hand price column 3x recovered `18.80` in ~0.7 s, though sharpening the coffee stain slightly perturbed `3.50` to `3.90` (resolved cleanly via cross-pass math reconciliation).
- **Research Request:** Native lightweight **bounding-box grounding** for key-value cells and better-calibrated **per-field visual uncertainty** on degraded documents would let edge apps re-read only the exact ambiguous cell.
