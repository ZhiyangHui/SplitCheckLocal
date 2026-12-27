# frontend

Zero-build, 100% offline web interface served directly by FastAPI at `http://127.0.0.1:8000`.

## Key Files

- `index.html` — Semantic page layout for sample loading, receipt review, and bill splitting.
- `styles.css` — Theme variables and responsive layout rules.
- `i18n.js` — English (default) and Simplified Chinese UI translation dictionary.
- `api.js` — Centralized HTTP client targeting relative `/api/...` endpoints.
- `export.js` — Offline Canvas PNG split card renderer and RFC-4180 CSV exporter.
- `app.js` — Interactive UI state management, trip ledger settlement, and split rendering.
