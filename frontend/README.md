# frontend

Zero-build, 100% offline web interface served directly by FastAPI at `http://127.0.0.1:8000`.

## Key Files

- `index.html` — Semantic page layout for sample loading, receipt review, and bill splitting.
- `styles.css` — Theme variables and responsive layout rules.
- `i18n.js` — English (default) and Simplified Chinese UI translation dictionary.
- `api.js` — Centralized HTTP client targeting relative `/api/...` endpoints with `AbortSignal` support.
- `export.js` — Offline Canvas PNG split card, combined redacted-receipt proof card, and RFC-4180 CSV exporter.
- `ledger.js` — Multi-receipt trip ledger localStorage persistence and Who-Pays-Whom settlement view.
- `app.js` — Interactive receipt review, inline editing, reset-to-AI, and split controller.
