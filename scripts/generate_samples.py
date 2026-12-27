"""Generate four deterministic fictional receipt images and ground-truth JSON for Track 01.

Creates a clean USD bistro bill, a multi-quantity HKD dim sum receipt with service
charge and discount, a realistically blurred and coffee-stained thermal receipt,
and an extreme ink-blot stress test with two adjacent prices genuinely obscured.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Output directory relative to repository root
ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLES_DIR = ROOT_DIR / "samples"

# Default synthetic receipt layout dimensions and paper/ink RGB colors
RECEIPT_WIDTH_PX = 620
LINE_HEIGHT_PX = 34
DEFAULT_PAPER_RGB = (250, 248, 242)
DEFAULT_INK_RGB = (32, 32, 36)
THERMAL_PAPER_RGB = (244, 241, 232)
FADED_INK_RGB = (62, 60, 58)
TILT_FILL_RGB = (195, 190, 182)

# Deterministic degradation parameters for Sample 03 (reproducible seed)
DEGRADE_SEED = 42
SENSOR_NOISE_AMPLITUDE = 14
THERMAL_CONTRAST_FACTOR = 0.58
THERMAL_BRIGHTNESS_FACTOR = 1.06
HANDHELD_TILT_DEGREES = -2.4
CAMERA_BLUR_RADIUS = 1.65

# Monospace system font search order across macOS and Linux
FONT_CANDIDATES = [
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Supplemental/Courier New.ttf",
    "/System/Library/Fonts/Monaco.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]
FONT_BOLD_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load the first available monospace TrueType font on the host OS.

    Args:
        size: Font size in points.
        bold: Whether to prefer bold font candidates.

    Returns:
        Loaded TrueType font or Pillow default bitmap fallback.
    """
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_CANDIDATES
    for path in candidates:
        if not Path(path).exists():
            continue
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_receipt(
    lines: list[tuple[str, str, bool]],
    header_lines: list[str],
    footer_lines: list[str],
    width: int = RECEIPT_WIDTH_PX,
    bg_color: tuple[int, int, int] = DEFAULT_PAPER_RGB,
    text_color: tuple[int, int, int] = DEFAULT_INK_RGB,
) -> Image.Image:
    """Render a clean fictional receipt onto an RGB PIL image.

    Args:
        lines: Sequence of (left_label, right_price, is_bold) rows; "---" draws a rule.
        header_lines: Centered merchant header lines.
        footer_lines: Centered footer lines.
        width: Output receipt canvas width in pixels.
        bg_color: Paper background RGB tuple.
        text_color: Ink foreground RGB tuple.

    Returns:
        Rendered RGB PIL Image of the receipt.
    """
    font_header = load_font(24, bold=True)
    font_sub = load_font(17, bold=False)
    font_body = load_font(19, bold=False)
    font_bold = load_font(20, bold=True)

    height = (
        90
        + len(header_lines) * 30
        + len(lines) * LINE_HEIGHT_PX
        + len(footer_lines) * 28
        + 60
    )
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Subtle outer paper border
    draw.rectangle([14, 14, width - 15, height - 15], outline=(220, 216, 208), width=2)

    y_pos = 38
    for idx, hline in enumerate(header_lines):
        font = font_header if idx == 0 else font_sub
        bbox = draw.textbbox((0, 0), hline, font=font)
        text_w = bbox[2] - bbox[0]
        draw.text(((width - text_w) // 2, y_pos), hline, fill=text_color, font=font)
        y_pos += 34 if idx == 0 else 26

    y_pos += 12
    draw.line([(36, y_pos), (width - 36, y_pos)], fill=(140, 140, 140), width=1)
    y_pos += 18

    for left, right, is_bold in lines:
        if left == "---":
            draw.line([(36, y_pos + 8), (width - 36, y_pos + 8)], fill=(140, 140, 140), width=1)
            y_pos += 22
            continue

        font = font_bold if is_bold else font_body
        draw.text((40, y_pos), left, fill=text_color, font=font)
        if right:
            bbox = draw.textbbox((0, 0), right, font=font)
            right_w = bbox[2] - bbox[0]
            draw.text((width - 40 - right_w, y_pos), right, fill=text_color, font=font)
        y_pos += LINE_HEIGHT_PX

    y_pos += 10
    draw.line([(36, y_pos), (width - 36, y_pos)], fill=(140, 140, 140), width=1)
    y_pos += 18

    for fline in footer_lines:
        bbox = draw.textbbox((0, 0), fline, font=font_sub)
        text_w = bbox[2] - bbox[0]
        draw.text(((width - text_w) // 2, y_pos), fline, fill=(90, 90, 95), font=font_sub)
        y_pos += 26

    return img


def degrade_receipt_realistic(img: Image.Image) -> Image.Image:
    """Apply thermal fading, crease shadow, coffee-ring stain, noise, tilt, and blur.

    Args:
        img: Clean receipt RGB image to degrade deterministically.

    Returns:
        Degraded RGB image simulating a difficult real-world smartphone receipt capture.
    """
    rng = random.Random(DEGRADE_SEED)
    width, height = img.size
    out = img.convert("RGBA")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Diagonal paper fold shadow across middle line items
    for offset in range(-28, 28):
        alpha = int(42 * (1 - abs(offset) / 28))
        odraw.line(
            [(0, int(height * 0.43) + offset), (width, int(height * 0.36) + offset)],
            fill=(70, 62, 55, alpha),
            width=2,
        )

    # Coffee cup ring stain partially covering the right-hand price column
    cx, cy = int(width * 0.78), int(height * 0.47)
    for radius in range(88, 12, -4):
        alpha = 18 if radius > 66 else 10
        odraw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=(158, 112, 68, alpha),
        )
    odraw.ellipse(
        [cx - 84, cy - 84, cx + 84, cy + 84],
        outline=(132, 86, 44, 95),
        width=5,
    )

    out = Image.alpha_composite(out, overlay).convert("RGB")
    out = ImageEnhance.Contrast(out).enhance(THERMAL_CONTRAST_FACTOR)
    out = ImageEnhance.Brightness(out).enhance(THERMAL_BRIGHTNESS_FACTOR)

    # Inject deterministic fine camera sensor noise
    pixels = out.load()
    for y_idx in range(height):
        for x_idx in range(width):
            red, green, blue = pixels[x_idx, y_idx]
            noise = rng.randint(-SENSOR_NOISE_AMPLITUDE, SENSOR_NOISE_AMPLITUDE)
            pixels[x_idx, y_idx] = (
                max(0, min(255, red + noise)),
                max(0, min(255, green + noise)),
                max(0, min(255, blue + noise)),
            )

    out = out.rotate(
        HANDHELD_TILT_DEGREES,
        resample=Image.Resampling.BICUBIC,
        expand=True,
        fillcolor=TILT_FILL_RGB,
    )
    return out.filter(ImageFilter.GaussianBlur(radius=CAMERA_BLUR_RADIUS))


def obscure_price_with_ink_blot(img: Image.Image) -> Image.Image:
    """Cover two adjacent item prices with opaque ink so no unique arithmetic recovery exists.

    Args:
        img: Clean receipt RGB image.

    Returns:
        Degraded RGB image where two line prices are illegible, forcing safe human review.
    """
    width, height = img.size
    out = img.convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Heavy opaque ink blot covering both the 2nd and 3rd item prices (2 unknowns, 1 subtotal)
    blot_x = int(width * 0.87)
    blot_y = int(height * 0.38)
    odraw.ellipse(
        [blot_x - 62, blot_y - 34, blot_x + 56, blot_y + 34],
        fill=(22, 20, 18, 252),
    )
    odraw.ellipse(
        [blot_x - 42, blot_y - 38, blot_x + 42, blot_y + 36],
        fill=(16, 14, 13, 255),
    )

    merged = Image.alpha_composite(out, overlay).convert("RGB")
    return merged.filter(ImageFilter.GaussianBlur(radius=0.8))


def _generate_synthetic_images() -> None:
    """Render and save the four controlled synthetic benchmark receipts into samples/."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    sample_1 = render_receipt(
        header_lines=[
            "HARBOR STREET BISTRO",
            "128 Pier Ave, Fictional Harbor",
            "Date: 2026-12-20  Table: 12  Guests: 3",
            "Currency: USD",
        ],
        lines=[
            ("1x Truffle Mushroom Pasta", "24.50", False),
            ("1x Grilled Atlantic Salmon", "31.00", False),
            ("2x Craft Citrus Soda @ 5.50", "11.00", False),
            ("1x Tiramisu Share Plate", "15.50", False),
            ("---", "", False),
            ("Subtotal", "82.00", False),
            ("Sales Tax (9%)", "7.38", False),
            ("Suggested Tip (Included)", "14.00", False),
            ("---", "", False),
            ("TOTAL DUE", "103.38", True),
        ],
        footer_lines=[
            "Thank you for dining with us!",
            "Sample 01 - Clean Printed Receipt",
        ],
    )
    sample_1.save(SAMPLES_DIR / "01_clean_bistro.png")

    sample_2 = render_receipt(
        header_lines=[
            "VICTORIA HARBOUR DIM SUM",
            "88 Queensway Fictional Plaza, HK",
            "Date: 2026-12-22  Receipt #VH-4092",
            "Currency: HKD",
        ],
        lines=[
            ("2x Shrimp Har Gow @ 42.00", "84.00", False),
            ("3x Pork Siu Mai @ 36.00", "108.00", False),
            ("1x Crispy Roast Pork", "78.00", False),
            ("2x Pu-erh Tea Charge @ 17.00", "34.00", False),
            ("---", "", False),
            ("Subtotal", "304.00", False),
            ("10% Service Charge", "30.40", False),
            ("Member Discount", "-20.00", False),
            ("---", "", False),
            ("NET TOTAL (HKD)", "314.40", True),
        ],
        footer_lines=[
            "All prices in HKD - Fictional Demo Data",
            "Sample 02 - Multi-Qty + Service Charge + Discount",
        ],
    )
    sample_2.save(SAMPLES_DIR / "02_dimsum_discount.png")

    sample_3_clean = render_receipt(
        header_lines=[
            "NIGHT OWL RAMEN HOUSE",
            "404 Lantern Alley, Fictional Town",
            "Date: 2026-12-24  Order #881",
            "Currency: USD",
        ],
        lines=[
            ("1x Spicy Tonkotsu Ramen", "18.80", False),
            ("1x Black Garlic Shoyu Ramen", "17.50", False),
            ("2x Pan-Fried Gyoza @ 8.60", "17.20", False),
            ("2x Matcha Highball @ 9.50", "19.00", False),
            ("1x Soft-Boiled Egg Extra", "3.50", False),
            ("---", "", False),
            ("Subtotal", "76.00", False),
            ("Tax (8.5%)", "6.46", False),
            ("Tip", "12.00", False),
            ("---", "", False),
            ("GRAND TOTAL", "94.46", True),
        ],
        footer_lines=[
            "Thermal receipt - store away from heat",
            "Sample 03 - Blurry & Stained Difficult Case",
        ],
        bg_color=THERMAL_PAPER_RGB,
        text_color=FADED_INK_RGB,
    )
    degrade_receipt_realistic(sample_3_clean).save(SAMPLES_DIR / "03_blurry_stained.png")

    sample_4_clean = render_receipt(
        header_lines=[
            "SUNSET CANTINA KITCHEN",
            "77 Coral Way, Fictional Bay",
            "Date: 2026-12-26  Check #512",
            "Currency: USD",
        ],
        lines=[
            ("1x Avocado Street Nachos", "14.00", False),
            ("2x Crispy Duck Tacos", "24.00", False),
            ("1x Lime Agua Fresca", "6.00", False),
            ("---", "", False),
            ("Subtotal", "44.00", False),
            ("Sales Tax (8%)", "3.52", False),
            ("Tip", "7.00", False),
            ("---", "", False),
            ("TOTAL", "54.52", True),
        ],
        footer_lines=[
            "Stress test: obscured price must trigger human review",
            "Sample 04 - Extreme Obscured Digit Case",
        ],
    )
    obscure_price_with_ink_blot(sample_4_clean).save(SAMPLES_DIR / "04_torn_missing_digit.png")


def _build_synthetic_ground_truth() -> list[dict]:
    """Return expected ground-truth metadata for the four synthetic benchmark receipts."""
    return [
        {
            "id": "sample_01",
            "title": "Clean Bistro Receipt (USD)",
            "difficulty": "standard",
            "filename": "01_clean_bistro.png",
            "description": (
                "Clean printed restaurant bill with 4 items, sales tax, and included tip."
            ),
            "expected": {
                "merchant": "HARBOR STREET BISTRO",
                "currency": "USD",
                "items": [
                    {
                        "name": "Truffle Mushroom Pasta",
                        "quantity": 1,
                        "unit_price": 24.50,
                        "line_total": 24.50,
                    },
                    {
                        "name": "Grilled Atlantic Salmon",
                        "quantity": 1,
                        "unit_price": 31.00,
                        "line_total": 31.00,
                    },
                    {
                        "name": "Craft Citrus Soda",
                        "quantity": 2,
                        "unit_price": 5.50,
                        "line_total": 11.00,
                    },
                    {
                        "name": "Tiramisu Share Plate",
                        "quantity": 1,
                        "unit_price": 15.50,
                        "line_total": 15.50,
                    },
                ],
                "subtotal": 82.00,
                "tax": 7.38,
                "service_charge": 0.00,
                "tip": 14.00,
                "discount": 0.00,
                "total": 103.38,
            },
        },
        {
            "id": "sample_02",
            "title": "Multi-Qty Dim Sum + 10% Service Charge + Discount (HKD)",
            "difficulty": "moderate",
            "filename": "02_dimsum_discount.png",
            "description": (
                "Multi-quantity line items with 10% service charge and negative member discount."
            ),
            "expected": {
                "merchant": "VICTORIA HARBOUR DIM SUM",
                "currency": "HKD",
                "items": [
                    {
                        "name": "Shrimp Har Gow",
                        "quantity": 2,
                        "unit_price": 42.00,
                        "line_total": 84.00,
                    },
                    {
                        "name": "Pork Siu Mai",
                        "quantity": 3,
                        "unit_price": 36.00,
                        "line_total": 108.00,
                    },
                    {
                        "name": "Crispy Roast Pork",
                        "quantity": 1,
                        "unit_price": 78.00,
                        "line_total": 78.00,
                    },
                    {
                        "name": "Pu-erh Tea Charge",
                        "quantity": 2,
                        "unit_price": 17.00,
                        "line_total": 34.00,
                    },
                ],
                "subtotal": 304.00,
                "tax": 0.00,
                "service_charge": 30.40,
                "tip": 0.00,
                "discount": 20.00,
                "total": 314.40,
            },
        },
        {
            "id": "sample_03",
            "title": "Blurry, Tilted & Coffee-Stained Thermal Receipt (USD)",
            "difficulty": "tricky",
            "filename": "03_blurry_stained.png",
            "description": (
                "Faded thermal ink, coffee ring smudge over prices, crease shadow, "
                "slight tilt, and camera blur."
            ),
            "expected": {
                "merchant": "NIGHT OWL RAMEN HOUSE",
                "currency": "USD",
                "items": [
                    {
                        "name": "Spicy Tonkotsu Ramen",
                        "quantity": 1,
                        "unit_price": 18.80,
                        "line_total": 18.80,
                    },
                    {
                        "name": "Black Garlic Shoyu Ramen",
                        "quantity": 1,
                        "unit_price": 17.50,
                        "line_total": 17.50,
                    },
                    {
                        "name": "Pan-Fried Gyoza",
                        "quantity": 2,
                        "unit_price": 8.60,
                        "line_total": 17.20,
                    },
                    {
                        "name": "Matcha Highball",
                        "quantity": 2,
                        "unit_price": 9.50,
                        "line_total": 19.00,
                    },
                    {
                        "name": "Soft-Boiled Egg Extra",
                        "quantity": 1,
                        "unit_price": 3.50,
                        "line_total": 3.50,
                    },
                ],
                "subtotal": 76.00,
                "tax": 6.46,
                "service_charge": 0.00,
                "tip": 12.00,
                "discount": 0.00,
                "total": 94.46,
            },
        },
        {
            "id": "sample_04",
            "title": "Obscured Price Ink Blot (Human Fallback Test, USD)",
            "difficulty": "extreme",
            "filename": "04_torn_missing_digit.png",
            "description": (
                "Opaque ink blot obscures two adjacent prices (no unique math recovery); "
                "verifies safe refusal to hallucinate."
            ),
            "expected": {
                "merchant": "SUNSET CANTINA KITCHEN",
                "currency": "USD",
                "items": [
                    {
                        "name": "Avocado Street Nachos",
                        "quantity": 1,
                        "unit_price": 14.00,
                        "line_total": 14.00,
                    },
                    {
                        "name": "Crispy Duck Tacos",
                        "quantity": 2,
                        "unit_price": 12.00,
                        "line_total": 24.00,
                    },
                    {
                        "name": "Lime Agua Fresca",
                        "quantity": 1,
                        "unit_price": 6.00,
                        "line_total": 6.00,
                    },
                ],
                "subtotal": 44.00,
                "tax": 3.52,
                "service_charge": 0.00,
                "tip": 7.00,
                "discount": 0.00,
                "total": 54.52,
            },
        },
    ]


def _build_real_world_ground_truth() -> list[dict]:
    """Return expected ground-truth metadata for bundled CC-licensed real-world photos."""
    return [
        {
            "id": "sample_05",
            "title": "Real Photo: Swiss Mountain Restaurant (CHF, VAT-Incl.)",
            "difficulty": "real_world",
            "filename": "05_real_swiss_vat.jpg",
            "description": (
                "Real thermal receipt on wood desk (Wikimedia CC BY-SA 3.0): CHF primary "
                "currency, VAT-inclusive 7.6% MwSt, and EUR reference line."
            ),
            "expected": {
                "merchant": "Berghotel Grosse Scheidegg",
                "currency": "CHF",
                "items": [
                    {
                        "name": "Latte Macchiato",
                        "quantity": 2,
                        "unit_price": 4.50,
                        "line_total": 9.00,
                    },
                    {"name": "Gloki", "quantity": 1, "unit_price": 5.00, "line_total": 5.00},
                    {
                        "name": "Schweinschnitzel",
                        "quantity": 1,
                        "unit_price": 22.00,
                        "line_total": 22.00,
                    },
                    {
                        "name": "Chasspatzli",
                        "quantity": 1,
                        "unit_price": 18.50,
                        "line_total": 18.50,
                    },
                ],
                "subtotal": 54.50,
                "tax": 0.00,
                "service_charge": 0.00,
                "tip": 0.00,
                "discount": 0.00,
                "total": 54.50,
            },
        },
        {
            "id": "sample_06",
            "title": "Real Photo: Crumpled Cafe Receipt + Discount (IDR)",
            "difficulty": "real_world",
            "filename": "06_real_crumpled_cord.jpg",
            "description": (
                "Real crumpled paper receipt (CORD-v2 CC-BY-4.0): thousands commas, "
                "multi-qty extended price, and 10% discount."
            ),
            "expected": {
                "merchant": "CORD Cafe",
                "currency": "IDR",
                "items": [
                    {
                        "name": "ICE BLACKCOFFE",
                        "quantity": 2,
                        "unit_price": 41000.0,
                        "line_total": 82000.0,
                    },
                    {
                        "name": "AVOCADO COFFEE",
                        "quantity": 1,
                        "unit_price": 61000.0,
                        "line_total": 61000.0,
                    },
                    {
                        "name": "CHIKEN KATSU FF",
                        "quantity": 1,
                        "unit_price": 51000.0,
                        "line_total": 51000.0,
                    },
                ],
                "subtotal": 194000.0,
                "tax": 0.0,
                "service_charge": 0.0,
                "tip": 0.0,
                "discount": 19400.0,
                "total": 174600.0,
            },
        },
        {
            "id": "sample_07",
            "title": "Real Photo: 6-Item Dining + Service + PB1 Tax (IDR)",
            "difficulty": "real_world",
            "filename": "07_real_pb1_tax_cord.jpg",
            "description": (
                "Real smartphone capture (CORD-v2 CC-BY-4.0, 1836x3264): 6 dishes, "
                "service charge, and local PB1 tax recovered via Pass-2 zoomed strip."
            ),
            "expected": {
                "merchant": "CORD Dining",
                "currency": "IDR",
                "items": [
                    {
                        "name": "RedVelvet Cheese Slc",
                        "quantity": 1,
                        "unit_price": 38000.0,
                        "line_total": 38000.0,
                    },
                    {
                        "name": "Chicken Baked Rice",
                        "quantity": 1,
                        "unit_price": 55000.0,
                        "line_total": 55000.0,
                    },
                    {
                        "name": "Fish n Chips",
                        "quantity": 1,
                        "unit_price": 65000.0,
                        "line_total": 65000.0,
                    },
                    {
                        "name": "Mushroom Soup",
                        "quantity": 1,
                        "unit_price": 35000.0,
                        "line_total": 35000.0,
                    },
                    {
                        "name": "Chamomile",
                        "quantity": 1,
                        "unit_price": 25000.0,
                        "line_total": 25000.0,
                    },
                    {
                        "name": "Iced Tea",
                        "quantity": 1,
                        "unit_price": 20000.0,
                        "line_total": 20000.0,
                    },
                ],
                "subtotal": 238000.0,
                "tax": 25585.0,
                "service_charge": 17850.0,
                "tip": 0.0,
                "discount": 0.0,
                "total": 281435.0,
            },
        },
    ]


def main() -> None:
    """Generate four synthetic benchmark receipts and emit the combined ground_truth.json."""
    _generate_synthetic_images()
    ground_truth = _build_synthetic_ground_truth()
    for entry in _build_real_world_ground_truth():
        if (SAMPLES_DIR / entry["filename"]).exists():
            ground_truth.append(entry)

    (SAMPLES_DIR / "ground_truth.json").write_text(
        json.dumps(ground_truth, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Generated %d reproducible sample receipts in %s", len(ground_truth), SAMPLES_DIR)


if __name__ == "__main__":
    main()
