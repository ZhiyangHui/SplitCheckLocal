"""Unit tests for backend.image_ops foreground trimming and enhancement helpers."""

from __future__ import annotations

from PIL import Image, ImageDraw

from backend.config import SAMPLES_DIR
from backend.image_ops import (
    crop_and_enhance_price_column,
    deskew_receipt,
    encode_image_data_url,
    enhance_full_receipt_shadow_free,
    estimate_skew_angle,
    prepare_receipt_image,
    trim_receipt_foreground,
)


def _make_receipt_on_dark_desk() -> Image.Image:
    """Build a synthetic white receipt centered inside a wide dark tabletop frame."""
    canvas = Image.new("RGB", (800, 1000), (22, 24, 28))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([200, 150, 600, 850], fill=(248, 246, 240))
    return canvas


def test_trim_receipt_foreground_removes_dark_desk_margins() -> None:
    """Dark margins around a bright receipt should be trimmed tightly."""
    img = _make_receipt_on_dark_desk()
    trimmed = trim_receipt_foreground(img)

    assert trimmed.width < img.width * 0.65
    assert trimmed.height < img.height * 0.85
    assert trimmed.width >= 380
    assert trimmed.height >= 680


def test_crop_and_enhance_price_column_returns_upscaled_rgb() -> None:
    """Price column crop must produce a valid upscaled RGB image."""
    img = _make_receipt_on_dark_desk()
    strip = crop_and_enhance_price_column(img)

    assert strip.mode == "RGB"
    assert strip.width > 200
    assert strip.height > 300


def test_shadow_free_enhancement_preserves_rgb_output() -> None:
    """Shadow-free enhancement must return a valid RGB image ready for VisionPsy2."""
    img = _make_receipt_on_dark_desk()
    enhanced = enhance_full_receipt_shadow_free(img)

    assert enhanced.mode == "RGB"
    assert enhanced.width >= 400


def test_encode_image_data_url_formats_png_prefix() -> None:
    """Data URL helper must include the PNG MIME prefix."""
    tiny = Image.new("RGB", (16, 16), (255, 255, 255))
    uri = encode_image_data_url(tiny, fmt="PNG")
    assert uri.startswith("data:image/png;base64,")


def test_prepare_receipt_image_applies_exif_transpose_and_resizes() -> None:
    """Oversized smartphone image with EXIF Orientation=6 must rotate upright and downscale."""
    raw = Image.new("RGB", (3200, 1800), (245, 245, 240))
    exif = raw.getexif()
    exif[274] = 6  # Standard iPhone portrait-shot EXIF tag (rotate 270 CCW / 90 CW)
    raw.info["exif"] = exif.tobytes()

    prepared, summary = prepare_receipt_image(raw, max_long_edge=1600)

    assert summary.exif_transposed is True
    assert summary.resized is True
    assert prepared.height > prepared.width  # Rotated from landscape storage to upright portrait
    assert max(prepared.size) == 1600


def test_prepare_receipt_image_manual_rotation() -> None:
    """Manual 90-degree clockwise rotation must swap image width and height."""
    raw = Image.new("RGB", (400, 800), (250, 250, 248))
    prepared, summary = prepare_receipt_image(raw, rotate_clockwise_deg=90)

    assert summary.manual_rotation_deg == 90
    assert prepared.size == (800, 400)


def test_crop_price_column_handles_bright_tabletop_margin() -> None:
    """Ink-density framing should focus on receipt text even on a bright marble tabletop."""
    canvas = Image.new("RGB", (900, 1200), (218, 214, 206))
    draw = ImageDraw.Draw(canvas)
    # Simulate narrow receipt printed in the middle third of a bright stone desk
    for row in range(8):
        y = 260 + row * 70
        draw.rectangle([280, y, 470, y + 14], fill=(40, 40, 44))
        draw.rectangle([540, y, 610, y + 14], fill=(40, 40, 44))

    strip = crop_and_enhance_price_column(canvas)
    assert strip.mode == "RGB"
    assert strip.width > 120
    assert strip.height > 300


def test_deskew_receipt_straightens_tilted_text_and_keeps_upright_untouched() -> None:
    """Auto-deskew should correct a 9-degree tilt within 1.5 deg and leave 0-deg text unchanged."""
    upright = Image.new("RGB", (600, 900), (248, 246, 240))
    draw = ImageDraw.Draw(upright)
    for row in range(14):
        y = 110 + row * 48
        draw.rectangle([70, y, 360, y + 12], fill=(28, 28, 32))
        draw.rectangle([450, y, 530, y + 12], fill=(28, 28, 32))

    # Upright image should not be rotated unnecessarily
    assert estimate_skew_angle(upright) == 0.0

    # Rotate receipt +9 degrees CCW -> deskew must detect ~ -9.0 deg correction
    tilted = upright.rotate(9.0, expand=True, fillcolor=(120, 90, 60))
    straightened, applied_angle = deskew_receipt(tilted)
    assert -10.5 <= applied_angle <= -7.5
    assert straightened.mode == "RGB"


def test_deskew_does_not_misfire_on_real_crumpled_upright_receipt() -> None:
    """Heavily crumpled upright receipt must not be falsely rotated by diagonal paper creases."""
    sample_06 = SAMPLES_DIR / "06_real_crumpled_cord.jpg"
    if sample_06.exists():
        img = Image.open(sample_06)
        _, summary = prepare_receipt_image(img)
        assert abs(summary.deskew_angle_deg) <= 3.0
