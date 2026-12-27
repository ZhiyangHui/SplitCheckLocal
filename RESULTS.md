# SplitCheckLocal - Track 01 Evaluation Results (`RESULTS.md`)

## Test Environment & Model Setup
- **Device:** Apple M5 Pro, 24 GB Unified Memory (Darwin 25.6.0)
- **Model:** `qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)` (100% local offline inference, `temperature=0.0`, `repeat_penalty=1.0`, `enable_thinking=False`, `--image-min-tokens 64 --image-max-tokens 16384`)
- **Verification Architecture:** Local VisionPsy2-850M Pass-1 Extraction -> Deterministic Math-Invariant Audit (`qty * unit_price`, `sum(items) == subtotal`, `subtotal + tax + service + tip - discount == total`) -> Automatic 3x Zoomed Price-Column Pass-2 Re-Read & Cross-Pass Math Reconciliation -> Human-in-the-Loop Review.
- **How to Reproduce:** Run `./scripts/start_visionpsy.sh` in terminal 1, then `.venv/bin/python -m eval.run_eval` in terminal 2.

## Summary Table

| Example | Difficulty | Pass-1 Exact Match | Pass-1 Math Audit | Pass-2 Triggered | Final Exact Match | Final Math Audit | Needs Human Review | Total Latency |
|---|---|---|---|---|---|---|---|---:|
| 1. Clean Bistro Receipt (USD) | `standard` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2321 ms |
| 2. Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD) | `moderate` | PASS (4/4) | PASS | No | PASS (4/4) | PASS | No | 2186 ms |
| 3. Blurry, Tilted & Coffee-Stained Thermal Receipt (USD) | `tricky` | PASS (5/5) | PASS | Yes | PASS (5/5) | PASS | No | 3333 ms |
| 4. Obscured Price Ink Blot (Human Fallback Test, USD) | `extreme` | FAIL (1/3) | FAIL | Yes | FAIL (1/3) | FAIL | Yes | 7196 ms |
| 5. Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.) | `real_world` | FAIL (4/4) | FAIL | No | PASS (4/4) | PASS | No | 3383 ms |
| 6. Real Photo: Crumpled Cafe Receipt + Discount (IDR) | `real_world` | FAIL (2/3) | FAIL | Yes | PASS (3/3) | PASS | No | 3488 ms |
| 7. Real Photo: 6-Item Dining + Service + PB1 Tax (IDR) | `real_world` | FAIL (6/6) | FAIL | Yes | PASS (6/6) | PASS | No | 8226 ms |

## Large-Scale Unseen Real-World Benchmark (N = 120, 3 Public Datasets)
To verify generalization beyond the 7 bundled examples above, `.venv/bin/python -m eval.run_benchmark` evaluates **120 unseen real-world receipts** selected strictly in index order (no cherry-picking) from `CORD-v2 test` (N=45), `WildReceipt test` (N=45), and `ICDAR2019 SROIE test` (N=30).

| Dataset Split | N | Pass-1 Total Exact | Final Total Exact | Pass-1 Math OK -> Final Math OK | Auto-Verified Exact | Safe Escalated | Silent Wrong Total | Median Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `cord_v2_test` | 45 | 77.8% | 84.4% | 46.7% -> **77.8%** | 32 (71.1%) | 5 | 2 | 3464 ms |
| `sroie_test` | 30 | 76.7% | 83.3% | 26.7% -> **60.0%** | 16 (53.3%) | 4 | 1 | 4001 ms |
| `wildreceipt_test` | 45 | 86.7% | 86.7% | 20.0% -> **51.1%** | 21 (46.7%) | 5 | 1 | 4901 ms |
| **OVERALL** | **120** | **80.8%** | **85.0%** | 31.7% -> **63.3%** | **69 (57.5%)** | **14** | **4 (3.3%)** | **4135 ms** |

- **2.0x Math-Verified Completion Lift:** Deterministic + Pass-2 reconciliation doubles fully balanced receipts from `38/120` (`31.7%`) on raw Pass-1 VisionPsy2-850M to `76/120` (`63.3%`), while achieving **94.5%** raw auto-verified precision (`95.9%` excluding 1 verified upstream WildReceipt label typo on `wildreceipt_test_0043` where `£136.95` is printed on the photo vs `£136.5` in the dataset annotation).
- **v1.7.0 -> v1.8.0 Same-Set A/B Impact (N = 120):** Auto-verified exact receipts rose from `50 -> 69` (**+38%**), final total accuracy rose from `76.7% -> 85.0%`, and silent wrong totals dropped by **60%** (`10 -> 4`, `3` true excluding the upstream typo). Machine-readable summary: `eval/benchmark_120_summary.json`.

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2279 ms)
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
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Grilled Atlantic Salmon",
      "quantity": 1,
      "unit_price": 31.00,
      "line_total": 31.00,
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Craft Citrus Soda",
      "quantity": 2,
      "unit_price": 5.50,
      "line_total": 11.00,
      "confidence": "high",
      "visual_note": null
    },
    {
      "name": "Tiramisu Share Plate",
      "quantity": 1,
      "unit_price": 15.50,
      "line_total": 15.50,
      "confidence": "high",
      "visual_note": null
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

### 4. Final Result & Corrections Applied (Total 2321 ms)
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2161 ms)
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
  "subtotal": 304.00,
  "tax": 0.00,
  "service_charge": 30.40,
  "tip": 0.00,
  "discount": 20.00,
  "total": "314.40",
  "image_quality": "clear",
  "uncertainty_notes": []
}
```
</details>

### 4. Final Result & Corrections Applied (Total 2186 ms)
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2516 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkatsu Ramen | 1 | 18.80 | 18.80 | `high` | - |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `medium` | - |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `high` | - |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `low` | - |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Pass-1 Deterministic Audit Findings:**
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Soft-Boiled Egg Extra' (blurry or obscured text).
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
      "name": "Spicy Tonkatsu Ramen",
      "quantity": 1,
      "unit_price": 18.80,
      "line_total": 18.80,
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
      "confidence": "medium"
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
      "confidence": "low"
    }
  ],
  "subtotal": 76.00,
  "tax": 6.46,
  "service_charge": 0.00,
  "tip": 12.00,
  "discount": 0.00,
  "total": 94.46,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["blurry"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3333 ms)
- **Merchant:** NIGHT OWL RAMEN HOUSE | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Spicy Tonkatsu Ramen | 1 | 18.80 | 18.80 | `high` | - |
| 2 | Black Garlic Shoyu Ramen | 1 | 17.50 | 17.50 | `high` | - |
| 3 | Pan-Fried Gyoza | 2 | 8.60 | 17.20 | `medium` | - |
| 4 | Matcha Highball | 2 | 9.50 | 19.00 | `high` | - |
| 5 | Soft-Boiled Egg Extra | 1 | 3.50 | 3.50 | `medium` | Confirmed identically by 3x zoomed strip and exact receipt math |

- **Totals:** Subtotal=`76.0` | Tax=`6.46` | Service=`0.00` | Tip=`12.00` | Discount=`-0.00` | **Grand Total=`94.46`**

**Corrections & Safeguards Marked:**
- **Pass 2 (Multi-View VisionPsy2 + Math Reconciliation)** (`views_agreed_confirmed`): Both full-page Pass 1 and 3x zoomed price strip agreed on every price and satisfied all math invariants. | Changes: Promoted low-confidence flags after dual-view + math confirmation
- **Final Status:** `VERIFIED READY TO SPLIT` | Exact Match vs Ground Truth: `YES`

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 1993 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 7.00 | 14.00 | `low` | blurry |
| 3 | Lime Agua Fresca | 1 | 14.00 | 14.00 | `low` | blurry |

- **Totals:** Subtotal=`44.0` | Tax=`3.52` | Service=`0.00` | Tip=`7.00` | Discount=`-0.00` | **Grand Total=`54.52`**

**Pass-1 Deterministic Audit Findings:**
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Crispy Duck Tacos' (blurry).
- `[WARNING] LOW_VISUAL_CONFIDENCE`: Low visual confidence on 'Lime Agua Fresca' (blurry).
- `[ERROR] SUBTOTAL_MISMATCH`: Sum of extracted items (42.00) does not match reported subtotal (44.00); discrepancy is -2.00.
- `[ERROR] GRAND_TOTAL_MISMATCH`: Computed grand total (52.52) != reported total (54.52); discrepancy is -2.00.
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
      "unit_price": null,
      "line_total": "14.00",
      "confidence": "low",
      "visual_note": "blurry"
    },
    {
      "name": "Lime Agua Fresca",
      "quantity": 1,
      "unit_price": null,
      "line_total": "14.00",
      "confidence": "low",
      "visual_note": "blurry"
    }
  ],
  "subtotal": 44.00,
  "tax": 3.52,
  "service_charge": 0.00,
  "tip": 7.00,
  "discount": 0.00,
  "total": 54.52,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["obscured price must trigger human review"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 7196 ms)
- **Merchant:** SUNSET CANTINA KITCHEN | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | Avocado Street Nachos | 1 | 14.00 | 14.00 | `high` | - |
| 2 | Crispy Duck Tacos | 2 | 7.00 | 14.00 | `low` | blurry |
| 3 | Lime Agua Fresca | 1 | 14.00 | 14.00 | `low` | blurry |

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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 3149 ms)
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
      "unit_price": 4.50,
      "line_total": 9.00,
      "confidence": "high"
    },
    {
      "name": "1xGloki",
      "quantity": 1,
      "unit_price": 5.00,
      "line_total": 5.00,
      "confidence": "high"
    },
    {
      "name": "1xSchweinschnitzel",
      "quantity": 1,
      "unit_price": 22.00,
      "line_total": 22.00,
      "confidence": "high"
    },
    {
      "name": "1xChasspätzli",
      "quantity": 1,
      "unit_price": 18.50,
      "line_total": 18.50,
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

### 4. Final Result & Corrections Applied (Total 3383 ms)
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 2088 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | BLACKCOFFEE | 2 | 82000.00 | 164000.00 | `medium` | blurry |
| 2 | AVOCADO COFFEE | 1 | 61000.00 | 61000.00 | `medium` | blurry |
| 3 | MINKEN KATSU FF | 1 | 51000.00 | 51000.00 | `medium` | blurry |

- **Totals:** Subtotal=`276000.0` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-19400.00` | **Grand Total=`174600.0`**

**Pass-1 Deterministic Audit Findings:**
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
      "confidence": "medium",
      "visual_note": "blurry"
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
  "subtotal": 276,000,
  "tax": 0.00,
  "service_charge": 0.00,
  "tip": 0.00,
  "discount": 19,400,
  "total": 174,600,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["faded text", "blurry"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 3488 ms)
- **Merchant:** unknown | **Currency:** USD | **Image Quality Flag:** `blurry_or_damaged`

| # | Item | Qty | Unit Price | Line Total | Confidence | Note |
|---|---|---:|---:|---:|---|---|
| 1 | BLACKCOFFEE | 2 | 41000.00 | 82000.00 | `medium` | Auto-corrected extended line price: 164000.00 -> 82000.00 (printed price already includes quantity) |
| 2 | AVOCADO COFFEE | 1 | 61000.00 | 61000.00 | `medium` | blurry |
| 3 | MINKEN KATSU FF | 1 | 51000.00 | 51000.00 | `medium` | blurry |

- **Totals:** Subtotal=`194000.0` | Tax=`0.00` | Service=`0.00` | Tip=`0.00` | Discount=`-19400.00` | **Grand Total=`174600.0`**

**Corrections & Safeguards Marked:**
- **Deterministic Qty-Column Audit** (`resolved_extended_line_price`): Resolved multi-quantity extended-price ambiguity using receipt math invariants (printed rightmost price already reflected total for quantity). | Changes: BLACKCOFFEE: 164000.00 -> 82000.00 (extended price, not unit); subtotal: 276000.00 -> 194000.00 (synced sum)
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

### 3. Original VisionPsy2-850M Answer (Pass 1 - 4017 ms)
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
      "unit_price": "38,000",
      "line_total": "38,000",
      "confidence": "high",
      "visual_note": ""
    },
    {
      "name": "Chicken Baked Rice",
      "quantity": 1,
      "unit_price": "55,000",
      "line_total": "55,000",
      "confidence": "high",
      "visual_note": ""
    },
    {
      "name": "Fish n Chips",
      "quantity": 1,
      "unit_price": "65,000",
      "line_total": "65,000",
      "confidence": "high",
      "visual_note": ""
    },
    {
      "name": "Mushroom Soup",
      "quantity": 1,
      "unit_price": "35,000",
      "line_total": "35,000",
      "confidence": "high",
      "visual_note": ""
    },
    {
      "name": "Chamomile",
      "quantity": 1,
      "unit_price": "25,000",
      "line_total": "25,000",
      "confidence": "high",
      "visual_note": ""
    },
    {
      "name": "Iced Tea",
      "quantity": 1,
      "unit_price": "20,000",
      "line_total": "20,000",
      "confidence": "high",
      "visual_note": ""
    }
  ],
  "subtotal": 238,000,
  "tax": 0.00,
  "service_charge": 17,850,
  "tip": 0.00,
  "discount": 0.00,
  "total": 281,435,
  "image_quality": "blurry_or_damaged",
  "uncertainty_notes": ["faded text"]
}
```
</details>

### 4. Final Result & Corrections Applied (Total 8226 ms)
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
- **Primary Case:** `samples/03_blurry_stained.png` (faded thermal ink, coffee-ring stain over right-aligned prices, diagonal crease shadow, tilt, and blur), corroborated across our **120-receipt multi-source unseen benchmark** (`CORD-v2 test` N=45, `WildReceipt test` N=45, `SROIE test` N=30).
- **Empirical Findings on `VisionPsy2-850M` (127 Real & Stress Receipts):** (1) *Overconfident single-digit blur errors:* misreads `18.80` as `18.00` (and `38,000` as `30,000` on real `CORD-v2` photos) while still reporting `confidence: "high"`; 3x zoomed price-strip re-reads recover the exact digit in ~0.4-0.7 s. (2) *Inclusive-tax arithmetic hallucination:* on VAT/GST-inclusive receipts (notably Malaysian `SROIE` bills printing `Total: $6.60`, `GST @6%: $0.37`, `Nett Total: $6.60`), `VisionPsy2-850M` sometimes invents an unprinted `total = subtotal + tax` (`6.97`) that fools pure arithmetic checks unless guarded by an inclusive-rate visual existence check. (3) *Multi-quantity extended-price doubling:* on receipts printing only one right-aligned extended total (`2 TEA 46,000`), Pass 1 often doubles it and recomputes `subtotal` from the doubled sum. (4) *Thousands-separator ambiguity:* IDR/EU bills using `.` or `,` for 3-digit grouping (`63.000`) are occasionally truncated to `63.00` in full-page Pass 1, while 3x zoomed Pass 2 preserves all three trailing zeros.
- **Research Request:** Native lightweight **bounding-box grounding** for key-value cells, better-calibrated **per-field visual uncertainty** on degraded documents, stricter **verbatim copying of printed totals** (no silent arithmetic fabrication on tax-inclusive bills), and stronger training coverage of international thousands-separator and multi-quantity layouts.
