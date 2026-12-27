"""FastAPI HTTP integration tests using Starlette TestClient (no live VLM required)."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image

from backend.main import app

client = TestClient(app)


def test_static_frontend_assets_served() -> None:
    """Root HTML and modular CSS/JS assets must return HTTP 200."""
    for path in [
        "/",
        "/static/styles.css",
        "/static/i18n.js",
        "/static/api.js",
        "/static/export.js",
        "/static/ledger.js",
        "/static/app.js",
    ]:
        response = client.get(path)
        assert response.status_code == 200
        assert len(response.text) > 100


def test_list_samples_returns_all_bundled_receipts() -> None:
    """GET /api/samples must expose bundled benchmark receipts with image URLs."""
    response = client.get("/api/samples")
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) >= 3
    assert all(item["image_url"].startswith("/samples/") for item in payload)


def test_audit_and_split_endpoints_end_to_end() -> None:
    """POST /api/audit and /api/split must enforce schema validation and exact reconciliation."""
    receipt = {
        "merchant": "Test Bistro",
        "currency": "USD",
        "items": [
            {
                "id": "item_1",
                "name": "Soup",
                "quantity": 1,
                "unit_price": 10.0,
                "line_total": 10.0,
            },
            {
                "id": "item_2",
                "name": "Salad",
                "quantity": 1,
                "unit_price": 15.0,
                "line_total": 15.0,
            },
        ],
        "subtotal": 25.0,
        "tax": 2.0,
        "service_charge": 0.0,
        "tip": 3.0,
        "discount": 0.0,
        "total": 30.0,
    }

    audit_resp = client.post("/api/audit", json=receipt)
    assert audit_resp.status_code == 200
    assert audit_resp.json()["passed"] is True

    split_resp = client.post(
        "/api/split",
        json={"receipt": receipt, "diners": ["Alice", "Bob"], "assignments": []},
    )
    assert split_resp.status_code == 200
    assert split_resp.json()["reconciled_sum"] == 30.0


def test_settle_endpoint_returns_minimal_transfer() -> None:
    """POST /api/settle must compute peer-to-peer transfer instructions cleanly."""
    receipt = {
        "merchant": "Tea Bar",
        "currency": "HKD",
        "items": [
            {
                "id": "item_1",
                "name": "Milk Tea",
                "quantity": 2,
                "unit_price": 30.0,
                "line_total": 60.0,
            }
        ],
        "subtotal": 60.0,
        "total": 60.0,
    }
    resp = client.post(
        "/api/settle",
        json={
            "receipts": [
                {
                    "receipt_id": "t1",
                    "paid_by": "Alice",
                    "receipt": receipt,
                    "diners": ["Alice", "Bob"],
                }
            ]
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["settlements"][0]["transfers"] == [
        {"from_diner": "Bob", "to_diner": "Alice", "amount": 30.0}
    ]


def test_analyze_rejects_empty_and_corrupt_upload() -> None:
    """POST /api/analyze must return HTTP 400/413 for empty, invalid-rotation, or huge files."""
    empty = client.post("/api/analyze", files={"file": ("empty.png", b"", "image/png")})
    assert empty.status_code == 400

    bad = client.post("/api/analyze", files={"file": ("bad.png", b"not-an-image", "image/png")})
    assert bad.status_code == 400

    bad_rot = client.post(
        "/api/analyze?rotate=45",
        files={"file": ("bad.png", b"not-an-image", "image/png")},
    )
    assert bad_rot.status_code == 400

    huge = client.post(
        "/api/analyze",
        files={"file": ("huge.png", b"0" * (21 * 1024 * 1024), "image/png")},
    )
    assert huge.status_code == 413


def test_redact_endpoint_returns_redacted_png_data_url() -> None:
    """POST /api/redact must locally mask the payment footer and return a PNG data URI."""
    img = Image.new("RGB", (300, 500), (248, 246, 240))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    resp = client.post(
        "/api/redact?mode=solid&start_ratio=0.80",
        files={"file": ("receipt.png", buf.getvalue(), "image/png")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "solid"
    assert body["redacted_data_url"].startswith("data:image/png;base64,")
