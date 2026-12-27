# samples

Fictional, copyright-free benchmark receipts and expected ground-truth totals for Track 01.

## Key Files

- `01_clean_bistro.png` — Standard clean printed restaurant receipt (USD).
- `02_dimsum_discount.png` — Multi-quantity receipt with 10% service charge and discount (HKD).
- `03_blurry_stained.png` — Difficult tilted, faded, coffee-stained, and blurred thermal receipt (USD).
- `04_torn_missing_digit.png` — Extreme stress test with an opaque blot over one item price to verify safe human fallback.
- `ground_truth.json` — Expected structured line items and totals used by `eval/run_eval.py`.
