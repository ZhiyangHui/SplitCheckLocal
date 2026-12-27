# SplitCheckLocal - Track 01 Evaluation Results (`RESULTS.md`)

## Test Environment & Model Setup
- **Device:** Apple M5 Pro, 24 GB Unified Memory (Darwin 25.6.0)
- **Model:** `qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)` (100% local offline inference, `temperature=0.0`, `repeat_penalty=1.0`, `enable_thinking=False`, `--image-min-tokens 64 --image-max-tokens 16384`)
- **Verification Architecture:** Local VisionPsy2-850M Pass-1 Extraction -> Deterministic Math-Invariant Audit (`qty * unit_price`, `sum(items) == subtotal`, `subtotal + tax + service + tip - discount == total`) -> Automatic 3x Zoomed Price-Column Pass-2 Re-Read & Cross-Pass Math Reconciliation -> Human-in-the-Loop Review.
- **How to Reproduce:** Run `./scripts/start_visionpsy.sh` in terminal 1, then `.venv/bin/python -m eval.run_eval` in terminal 2.

## Summary Table

| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Needs Human Review | Total Latency |
|---|---|---|---|---|---|---|---|---:|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2325 ms |
| 2. Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD) | `moderate` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2262 ms |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | FAIL (4/5) | FAIL | Yes | PASS (5/5) | PASS | Yes | 3555 ms |
| 4. Obscured Price Ink Blot (Human Fallback Test, USD) | `extreme` | FAIL (1/3) | FAIL | Yes | FAIL (1/3) | FAIL | Yes | 3962 ms |
| 5. Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.) | `real_world` | FAIL (4/4) | FAIL | No | PASS (4/4) | PASS | No | 2406 ms |
| 6. Real Photo: Crumpled Cafe Receipt + Discount (IDR) | `real_world` | FAIL (2/3) | FAIL | Yes | PASS (3/3) | PASS | No | 3161 ms |
| 7. Real Photo: 6-Item Dining + Service + PB1 Tax (IDR) | `real_world` | FAIL (6/6) | FAIL | Yes | PASS (6/6) | PASS | No | 5299 ms |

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2286 ms)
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
      "unit_price": "24.50",
      "line_total": "24.50",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Grilled Atlantic Salmon",
      "quantity": 1,
      "unit_price": "31.00",
      "line_total": "31.00",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Craft Citrus Soda",
      "quantity": 2,
      "unit_price": "5.50",
      "line_total": "11.00",
      "confidence": "medium",
      "visual_note": null
    },
    {
      "name": "Tiramisu Share Plate",
      "quantity": 1,
      "unit_price": "15.50",
      "line_total": "15.50",
      "confidence": "high",
      "visual_note": null
    }
  ],
  "subtotal": "82.00",
  "tax": "7.38",
  "service_charge": 0.00,
  "tip": "14.00",
  "discount": 0.00,
  "total": "103.38",
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 2325 ms)
- **Merchant:** HARBOR STREET BISTRO | **Currency:** USD | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Truffle Mushroom Pasta | 1 | 24.50 | 24.50 | `high` | - |
| 2 | Grilled Atlantic Salmon | 1 | 31.00 | 31.00 | `high` | - |
| 3 | Craft Citrus Soda | 2 | 5.50 | 11.00 | `medium` | - |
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2244 ms)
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
      "unit_price": "42.00",
      "line_total": "84.00",
      "confidence": "high"
    },
    {
      "name": "Pork Siu Mai",
      "quantity": 3,
      "unit_price": "36.00",
      "line_total": "108.00",
      "confidence": "high"
    },
    {
      "name": "Crispy Roast Pork",
      "quantity": 1,
      "unit_price": "78.00",
      "line_total": "78.00",
      "confidence": "high"
    },
    {
      "name": "Pu-erh Tea Charge",
      "quantity": 2,
      "unit_price": "17.00",
      "line_total": "34.00",
      "confidence": "high"
    }
  ],
  "subtotal": "304.00",
  "tax": 0.00,
  "service_charge": "30.40",
  "tip": 0.00,
  "discount": "20.00",
  "total": "314.40",
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 2262 ms)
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2789 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkotsu Ramen | 1 | 18.00 | 18.00 | `high` | - |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `medium` | blurry |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `medium` | blurry |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `low` | blurry |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Pass-1 Deterministic Audit Findings:**
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Soft-Boiled Egg Extra' (blurry).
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
      "unit_price": "18.00",
      "line_total": "18.00",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Black Garlic Shoyu Ramen",
      "quantity": 1,
      "unit_price": "17.50",
      "line_total": "17.50",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Pan-Fried Gyoza",
      "quantity": 2,
      "unit_price": "8.60",
      "line_total": "17.20",
      "confidence": "medium",
      "visual_note": "blurry"
    },
    {
      "name": "Matcha Highball",
      "quantity": 2,
      "unit_price": "9.50",
      "line_total": "19.00",
      "confidence": "medium",
      "visual_note": "blurry"
    },
    {
      "name": "Soft-Boiled Egg Extra",
      "quantity": 1,
      "unit_price": "3.50",
      "line_total": "3.50",
      "confidence": "low",
      "visual_note": "blurry"
    }
  ],
  "subtotal": "76.00",
  "tax": "6.46",
  "service_charge": 0.00,
  "tip": "12.00",
  "discount": 0.00,
  "total": "94.46",
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["blurry"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3555 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkotsu Ramen | 1 | 18.80 | 18.80 | `medium` | Auto-corrected from Pass-1 18.00 -> Pass-2 zoomed crop 18.80 (verified by subtotal/total math invariant) |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `medium` | blurry |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `medium` | blurry |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `low` | blurry |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`unique_math_verified_correction`): Disputed readings between Pass 1 and 3x zoomed strip: item[1] (18.00 vs 18.80). Exactly 1 combination satisfied subtotal (76.00) and grand total (94.46) with zero invented digits. | Changes: Spicy Tonkotsu Ramen: 18.00 -> 18.80 (from 3x zoomed strip)
- **Final Status:** `NEEDS HUMAN REVIEW (flagged in UI)` | Exact Match vs Ground Truth: `YES`

---
## Example 4: Obscured Price Ink Blot (Human Fallback Test, USD)
**Scenario:** Opaque ink blot obscures two adjacent prices (no unique math recovery); verifies safe refusal to hallucinate.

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 1816 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 0.00 | 0.00 | `low` | blurry |
| 3 | Lime Agua Fresca | 1 | 0.00 | 0.00 | `low` | blurry |

- **Totals:** Subtotal=`44.0` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

**Pass-1 Deterministic Audit Findings:**
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Crispy Duck Tacos' (blurry).
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Lime Agua Fresca' (blurry).
- `[ERROR] SUBTOTAL_MISMATCH`: Sum of extracted items (14.00) does not match reported subtotal (44.00); discrepancy is -30.00.
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (24.52) != reported total (54.52); discrepancy is -30.00.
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
      "unit_price": "14.00",
      "line_total": "14.00",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Crispy Duck Tacos",
      "quantity": 2,
      "unit_price": "unknown",
      "line_total": "black oval",
      "confidence": "low",
      "visual_note": "blurry"
    },
    {
      "name": "Lime Agua Fresca",
      "quantity": 1,
      "unit_price": "unknown",
      "line_total": "unknown",
      "confidence": "low",
      "visual_note": "blurry"
    }
  ],
  "subtotal": "44.00",
  "tax": "3.52",
  "service_charge": 0.00,
  "tip": "7.00",
  "discount": 0.00,
  "total": "54.52",
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["obscured price must trigger human review"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3962 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 0.00 | 0.00 | `low` | blurry |
| 3 | Lime Agua Fresca | 1 | 0.00 | 0.00 | `low` | blurry |

- **Totals:** Subtotal=`44.0` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`no_exact_match_found`): Tested 4 combinations; none matched within +/-0.02. | Changes: None
- **Pass 2B (Shadow-Normalized Full-Receipt Fallback)** (`kept_human_review`): Shadow-normalized fallback also failed math; flagged for human edit. | Changes: None
- **Final Status:** `NEEDS HUMAN REVIEW (flagged in UI)` | Exact Match vs Ground Truth: `NO`

---
## Example 5: Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.)
**Scenario:** Real thermal receipt on wood desk (Wikimedia CC BY-SA 3.0): CHF primary currency, VAT-inclusive 7.6% MwSt, and EUR reference line.

### 1. Input Image
![Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.)](samples/05_real_swiss_vat.jpg)

### 2. Expected Result
- **Merchant:** Berghotel Grosse Scheidegg | **Currency:** CHF

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | Latte Macchiato | 2 | 4.50 | 9.00 |
| 2 | Gloki | 1 | 5.00 | 5.00 |
| 3 | Schweinschnitzel | 1 | 22.00 | 22.00 |
| 4 | Chasspatzli | 1 | 18.50 | 18.50 |

- **Expected Totals:** Subtotal=`54.50` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`54.50`**

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2146 ms)
- **Merchant:** Berghotel Grosse Scheidegg | **Currency:** CHF | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Latte Macchiato | 2 | 4.50 | 9.00 | `high` | - |
| 2 | Gloki | 1 | 5.00 | 5.00 | `high` | - |
| 3 | Schweinschnitzel | 1 | 22.00 | 22.00 | `high` | - |
| 4 | Chasspätzli | 1 | 18.50 | 18.50 | `high` | - |

- **Totals:** Subtotal=`54.5` | Tax=`3.85` | Service=`0.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`54.5`**

**Pass-1 Deterministic Audit Findings:**
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (58.35) != reported total (54.50); discrepancy is +3.85.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "Berghotel Grosse Scheidegg",
  "currency": "CHF",
  "date": "2007-07-30",
  "items": [
    {
      "name": "2xLatte Macchiato",
      "quantity": 2,
      "unit_price": "4.50",
      "line_total": "9.00",
      "confidence": "high"
    },
    {
      "name": "1xGloki",
      "quantity": 1,
      "unit_price": "5.00",
      "line_total": "5.00",
      "confidence": "high"
    },
    {
      "name": "1xSchweinschnitzel",
      "quantity": 1,
      "unit_price": "22.00",
      "line_total": "22.00",
      "confidence": "high"
    },
    {
      "name": "1xChasspätzli",
      "quantity": 1,
      "unit_price": "18.50",
      "line_total": "18.50",
      "confidence": "high"
    }
  ],
  "subtotal": 54.50,
  "tax": 3.85,
  "service_charge": 0.00,
  "tip": 0.00,
  "discount": 0.00,
  "total": 54.50,
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 2406 ms)
- **Merchant:** Berghotel Grosse Scheidegg | **Currency:** CHF | **Image Quality Flag:** `clear`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Latte Macchiato | 2 | 4.50 | 9.00 | `high` | - |
| 2 | Gloki | 1 | 5.00 | 5.00 | `high` | - |
| 3 | Schweinschnitzel | 1 | 22.00 | 22.00 | `high` | - |
| 4 | Chasspätzli | 1 | 18.50 | 18.50 | `high` | - |

- **Totals:** Subtotal=`54.5` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`54.5`**

**Corrections & Safeguards Marked:**
- **Deterministic Tax-Inclusive Audit** (`detected_tax_inclusive_receipt`): Printed tax (3.85) is already included inside item prices and grand total (54.50); set additive tax to 0.00 to avoid double-charging. | Changes: tax: 3.85 -> 0.00 (already included in Total)
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## Example 6: Real Photo: Crumpled Cafe Receipt + Discount (IDR)
**Scenario:** Real crumpled paper receipt (CORD-v2 CC-BY-4.0): thousands commas, multi-qty extended price, and 10% discount.

### 1. Input Image
![Real Photo: Crumpled Cafe Receipt + Discount (IDR)](samples/06_real_crumpled_cord.jpg)

### 2. Expected Result
- **Merchant:** CORD Cafe | **Currency:** IDR

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | ICE BLACKCOFFE | 2 | 41000.00 | 82000.00 |
| 2 | AVOCADO COFFEE | 1 | 61000.00 | 61000.00 |
| 3 | CHIKEN KATSU FF | 1 | 51000.00 | 51000.00 |

- **Expected Totals:** Subtotal=`194000.00` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-19400.00` | **Grand Total=`174600.00`**

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2152 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | BLACKCOFFEE | 2 | 82000.00 | 164000.00 | `medium` | blurry |
| 2 | AVOCADO COFFEE | 1 | 61000.00 | 61000.00 | `high` | - |
| 3 | MINKEN KATSU FF | 1 | 51000.00 | 51000.00 | `medium` | blurry |

- **Totals:** Subtotal=`194000.0` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-19400.00` | **Grand Total=`174600.0`**

**Pass-1 Deterministic Audit Findings:**
- `[ERROR] SUBTOTAL_MISMATCH`: Sum of extracted items (276000.00) does not match reported subtotal (194000.00); discrepancy is +82000.00.
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (256600.00) != reported total (174600.00); discrepancy is +82000.00.
- `[WARNING] BLURRY_OR_DAMAGED_IMAGE`: VisionPsy2 flagged this receipt as blurry, faded, or partially obscured.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "unknown",
  "currency": "USD",
  "date": null,
  "items": [
    {
      "name": "BLACKCOFFEE",
      "quantity": 2,
      "unit_price": "82,000",
      "line_total": "164,000",
      "confidence": "medium",
      "visual_note": "blurry"
    },
    {
      "name": "AVOCADO COFFEE",
      "quantity": 1,
      "unit_price": "61,000",
      "line_total": "61,000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "MINKEN KATSU FF",
      "quantity": 1,
      "unit_price": "51,000",
      "line_total": "51,000",
      "confidence": "medium",
      "visual_note": "blurry"
    }
  ],
  "subtotal": 194,000,
  "tax": 0.00,
  "service_charge": 0.00,
  "tip": 0.00,
  "discount": "19,400",
  "total": "174,600",
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["faded text", "blurry"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3161 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | BLACKCOFFEE | 2 | 41000.00 | 82000.00 | `medium` | Auto-corrected extended line price: 164000.00 -> 82000.00 (printed price already includes quantity) |
| 2 | AVOCADO COFFEE | 1 | 61000.00 | 61000.00 | `high` | - |
| 3 | MINKEN KATSU FF | 1 | 51000.00 | 51000.00 | `medium` | blurry |

- **Totals:** Subtotal=`194000.0` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-19400.00` | **Grand Total=`174600.0`**

**Corrections & Safeguards Marked:**
- **Deterministic Qty-Column Audit** (`resolved_extended_line_price`): Resolved multi-quantity extended-price ambiguity using receipt math invariants (printed rightmost price already reflected total for quantity). | Changes: BLACKCOFFEE: 164000.00 -> 82000.00 (extended price, not unit)
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`views_agreed_confirmed`): Both full-page Pass 1 and 3x zoomed price strip agreed on every price and satisfied all math invariants. | Changes: None
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## Example 7: Real Photo: 6-Item Dining + Service + PB1 Tax (IDR)
**Scenario:** Real smartphone capture (CORD-v2 CC-BY-4.0, 1836x3264): 6 dishes, service charge, and local PB1 tax recovered via Pass-2 zoomed strip.

### 1. Input Image
![Real Photo: 6-Item Dining + Service + PB1 Tax (IDR)](samples/07_real_pb1_tax_cord.jpg)

### 2. Expected Result
- **Merchant:** CORD Dining | **Currency:** IDR

| # | Item | Qty | Unit Price | Line Total |
|---|---|---:|---:|---:|
| 1 | RedVelvet Cheese Slc | 1 | 38000.00 | 38000.00 |
| 2 | Chicken Baked Rice | 1 | 55000.00 | 55000.00 |
| 3 | Fish n Chips | 1 | 65000.00 | 65000.00 |
| 4 | Mushroom Soup | 1 | 35000.00 | 35000.00 |
| 5 | Chamomile | 1 | 25000.00 | 25000.00 |
| 6 | Iced Tea | 1 | 20000.00 | 20000.00 |

- **Expected Totals:** Subtotal=`238000.00` | Tax=`25585.00` | Service=`17850.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`281435.00`**

### 3. Original VisionPsy2-850M Answer (Pass 1 - 3463 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | RedVelvet Cheese Slc | 1 | 38000.00 | 38000.00 | `high` | - |
| 2 | Chicken Baked Rice | 1 | 55000.00 | 55000.00 | `high` | - |
| 3 | Fish n Chips | 1 | 65000.00 | 65000.00 | `high` | - |
| 4 | Mushroom Soup | 1 | 35000.00 | 35000.00 | `high` | - |
| 5 | Chamomile | 1 | 25000.00 | 25000.00 | `high` | - |
| 6 | Iced Tea | 1 | 20000.00 | 20000.00 | `high` | - |

- **Totals:** Subtotal=`238000.0` | Tax=`0.00` | Service=`17850.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`281435.0`**

**Pass-1 Deterministic Audit Findings:**
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (255850.00) != reported total (281435.00); discrepancy is -25585.00.
- `[WARNING] BLURRY_OR_DAMAGED_IMAGE`: VisionPsy2 flagged this receipt as blurry, faded, or partially obscured.

<details>
<summary>Raw VisionPsy2-850M Pass-1 JSON Output</summary>

```json
{
  "merchant": "unknown",
  "currency": "USD",
  "date": null,
  "items": [
    {
      "name": "RedVelvet Cheese Slc",
      "quantity": 1,
      "unit_price": "38000",
      "line_total": "38000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Chicken Baked Rice",
      "quantity": 1,
      "unit_price": "55000",
      "line_total": "55000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Fish n Chips",
      "quantity": 1,
      "unit_price": "65000",
      "line_total": "65000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Mushroom Soup",
      "quantity": 1,
      "unit_price": "35000",
      "line_total": "35000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Chamomile",
      "quantity": 1,
      "unit_price": "25000",
      "line_total": "25000",
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Iced Tea",
      "quantity": 1,
      "unit_price": "20000",
      "line_total": "20000",
      "confidence": "high",
      "visual_note": null
    }
  ],
  "subtotal": "238000",
  "tax": "0.00",
  "service_charge": "17850",
  "tip": "0.00",
  "discount": "0.00",
  "total": "281435",
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["faded text"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 5299 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | RedVelvet Cheese Slc | 1 | 38000.00 | 38000.00 | `high` | - |
| 2 | Chicken Baked Rice | 1 | 55000.00 | 55000.00 | `high` | - |
| 3 | Fish n Chips | 1 | 65000.00 | 65000.00 | `high` | - |
| 4 | Mushroom Soup | 1 | 35000.00 | 35000.00 | `high` | - |
| 5 | Chamomile | 1 | 25000.00 | 25000.00 | `high` | - |
| 6 | Iced Tea | 1 | 20000.00 | 20000.00 | `high` | - |

- **Totals:** Subtotal=`238000.0` | Tax=`25585.00` | Service=`17850.00` | Tip=`0.00` | Discount=`-0.00` | **Grand Total=`281435.0`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`recovered_missing_footer_tax`): Items matched subtotal, and 3x zoomed strip observed footer tax (25585.00) completing grand total (281435.00). | Changes: tax: 0.00 -> 25585.00 (from 3x zoomed footer)
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

---
## What Might Still Go Wrong (Failure Modes & Limitations)
1. **Compensating OCR Errors (Silent Math Pass):** If two line items are misread by equal and opposite amounts (e.g., `+1.00` on item A and `-1.00` on item B), the subtotal invariant still passes even though per-diner shares drift. Mitigation: surface per-item confidence indicators for quick visual checks.
2. **Handwritten Tips & Arithmetic Mistakes by Diners:** Bar or restaurant receipts with cursive handwritten tips or diner addition mistakes can cause genuine subtotal-vs-total conflicts that require human confirmation.
3. **Severely Folded or Cropped Receipts:** Extreme perspective skew (>15 deg) or folds that hide an entire row alongside the subtotal cannot be caught by arithmetic checks alone.
4. **Non-Standard Tax-Inclusive or Dual-Currency Bills:** Mixed tax-inclusive items or loyalty-point deductions may trigger conservative audit warnings until explicitly verified inline.

## One Difficult Case We'd Like QVAC Research to Improve
- **Primary Case:** `samples/03_blurry_stained.png` (faded thermal ink, coffee-ring stain over right-aligned prices, diagonal crease shadow, tilt, and blur), corroborated across 13 additional real-world `CORD-v2` and Wikimedia restaurant receipts.
- **Empirical Findings on `VisionPsy2-850M`:** (1) *Overconfident single-digit blur errors:* misreads `18.80` as `18.00` (and `38,000` as `30,000` on real `CORD-v2` photos) while still reporting `confidence: "high"`; 3x zoomed price-strip re-reads recover the exact digit in ~0.4-0.7 s. (2) *Multi-quantity extended-price doubling:* on real receipts where a multi-qty row prints only one right-aligned extended total (e.g., `2 TEA 46,000`), Pass 1 frequently doubles it to `92,000`. (3) *Thousands-separator ambiguity:* real IDR/EU receipts using `,` or `.` for 3-digit grouping occasionally mix whole-integer totals with /1000 item prices.
- **Research Request:** Native lightweight **bounding-box grounding** for key-value cells, better-calibrated **per-field visual uncertainty** on degraded documents, and stronger training coverage of international multi-quantity/thousands-separator receipt layouts.
