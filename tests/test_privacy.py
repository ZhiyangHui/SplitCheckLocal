"""Unit tests for backend.privacy PII detection and local footer redaction."""

from __future__ import annotations

from PIL import Image, ImageDraw

from backend.image_ops import register_heif_support
from backend.privacy import (
    detect_sensitive_tokens,
    redact_receipt_footer,
    redact_receipt_to_data_url,
)
from backend.schemas import ParsedReceipt, ReceiptItem


def _make_sample_receipt_image() -> Image.Image:
    """Create a bright synthetic receipt image with dark footer markings."""
    img = Image.new("RGB", (400, 600), (250, 248, 242))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 500, 360, 540], fill=(20, 20, 20))
    return img


def test_detect_sensitive_tokens_flags_card_email_phone_and_auth() -> None:
    """Sensitive pattern scanner must flag card digits, emails, phones, and auth codes."""
    raw = "VISA **** 4821 | Auth: 99381A | Call +852 9123-4567 | alice@example.com"
    receipt = ParsedReceipt(
        merchant="Bistro",
        items=[ReceiptItem(id="item_1", name="Pasta", line_total=15.0)],
    )
    found = detect_sensitive_tokens(raw, receipt)
    assert set(found) == {"auth_or_member_id", "card_digits", "email_address", "phone_number"}


def test_detect_sensitive_tokens_clean_receipt_empty() -> None:
    """ISO dates and clean receipt JSON must never falsely trigger phone or PII flags."""
    raw = '{"merchant": "Harbor Bistro", "date": "2026-12-20", "total": 103.38}'
    assert detect_sensitive_tokens(raw) == []


def test_redact_receipt_footer_blur_and_solid_modes() -> None:
    """Both blur and solid redaction must preserve RGB mode and alter the footer band."""
    img = _make_sample_receipt_image()

    blurred = redact_receipt_footer(img, start_ratio=0.75, mode="blur")
    solid = redact_receipt_footer(img, start_ratio=0.75, mode="solid")

    assert blurred.mode == "RGB"
    assert solid.mode == "RGB"
    assert blurred.size == img.size
    assert solid.getpixel((10, 560)) == (20, 24, 30)


def test_redact_receipt_to_data_url_returns_png_uri() -> None:
    """Data URL redactor must return a base64 PNG URI."""
    uri = redact_receipt_to_data_url(_make_sample_receipt_image(), mode="blur")
    assert uri.startswith("data:image/png;base64,")


def test_register_heif_support_returns_bool() -> None:
    """HEIF opener registration must succeed cleanly when pillow-heif is installed."""
    assert register_heif_support() is True
