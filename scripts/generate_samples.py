"""Generate 3 reproducible synthetic receipt samples (with ground-truth JSON) for Track 01."""

from __future__ import annotations

import json
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLES_DIR = ROOT_DIR / "samples"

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
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_CANDIDATES
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_receipt(
    lines: list[tuple[str, str, bool]],
    header_lines: list[str],
    footer_lines: list[str],
    width: int = 620,
    bg_color: tuple[int, int, int] = (250, 248, 242),
    text_color: tuple[int, int, int] = (32, 32, 36),
) -> Image.Image:
    font_h = load_font(24, bold=True)
    font_sub = load_font(17, bold=False)
    font_body = load_font(19, bold=False)
    font_bold = load_font(20, bold=True)

    line_height = 34
    height = 90 + len(header_lines) * 30 + len(lines) * line_height + len(footer_lines) * 28 + 60
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Subtle paper border
    draw.rectangle([14, 14, width - 15, height - 15], outline=(220, 216, 208), width=2)

    y = 38
    for idx, hline in enumerate(header_lines):
        f = font_h if idx == 0 else font_sub
        bbox = draw.textbbox((0, 0), hline, font=f)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), hline, fill=text_color, font=f)
        y += 34 if idx == 0 else 26

    y += 12
    draw.line([(36, y), (width - 36, y)], fill=(140, 140, 140), width=1)
    y += 18

    for left, right, is_bold in lines:
        if left == "---":
            draw.line([(36, y + 8), (width - 36, y + 8)], fill=(140, 140, 140), width=1)
            y += 22
            continue
        f = font_bold if is_bold else font_body
        draw.text((40, y), left, fill=text_color, font=f)
        if right:
            bbox = draw.textbbox((0, 0), right, font=f)
            rw = bbox[2] - bbox[0]
            draw.text((width - 40 - rw, y), right, fill=text_color, font=f)
        y += line_height

    y += 10
    draw.line([(36, y), (width - 36, y)], fill=(140, 140, 140), width=1)
    y += 18

    for fline in footer_lines:
        bbox = draw.textbbox((0, 0), fline, font=font_sub)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), fline, fill=(90, 90, 95), font=font_sub)
        y += 26

    return img


def degrade_receipt_realistic(img: Image.Image) -> Image.Image:
    """Apply realistic thermal fading, coffee stain, crease shadow, slight tilt, and camera blur."""
    rng = random.Random(42)
    w, h = img.size
    out = img.convert("RGBA")

    # 1. Warm faded thermal paper tint & uneven lighting gradient
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Diagonal crease shadow across the middle items
    for offset in range(-28, 28):
        alpha = int(42 * (1 - abs(offset) / 28))
        odraw.line([(0, int(h * 0.43) + offset), (w, int(h * 0.36) + offset)], fill=(70, 62, 55, alpha), width=2)

    # Coffee ring / smudge over right-hand price column on items 2-3
    cx, cy = int(w * 0.78), int(h * 0.47)
    for r in range(88, 12, -4):
        alpha = 18 if r > 66 else 10
        odraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(158, 112, 68, alpha))
    odraw.ellipse([cx - 84, cy - 84, cx + 84, cy + 84], outline=(132, 86, 44, 95), width=5)

    out = Image.alpha_composite(out, overlay).convert("RGB")

    # 2. Reduce contrast (faded thermal ink)
    out = ImageEnhance.Contrast(out).enhance(0.58)
    out = ImageEnhance.Brightness(out).enhance(1.06)

    # 3. Add fine sensor grain noise
    pixels = out.load()
    for y in range(0, h, 1):
        for x in range(0, w, 1):
            r, g, b = pixels[x, y]
            n = rng.randint(-14, 14)
            pixels[x, y] = (
                max(0, min(255, r + n)),
                max(0, min(255, g + n)),
                max(0, min(255, b + n)),
            )

    # 4. Slight handheld camera tilt + out-of-focus blur
    out = out.rotate(-2.4, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(195, 190, 182))
    out = out.filter(ImageFilter.GaussianBlur(radius=1.65))
    return out


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # Sample 1: Clean restaurant receipt (USD)
    s1_img = render_receipt(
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
    s1_img.save(SAMPLES_DIR / "01_clean_bistro.png")

    # Sample 2: Multi-quantity HK-style cafe receipt with 10% service charge & discount (HKD)
    s2_img = render_receipt(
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
    s2_img.save(SAMPLES_DIR / "02_dimsum_discount.png")

    # Sample 3: Blurry, faded, coffee-stained thermal receipt (Tricky Case!)
    s3_clean = render_receipt(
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
        bg_color=(244, 241, 232),
        text_color=(62, 60, 58),
    )
    s3_degraded = degrade_receipt_realistic(s3_clean)
    s3_degraded.save(SAMPLES_DIR / "03_blurry_stained.png")

    ground_truth = [
        {
            "id": "sample_01",
            "title": "Clean Bistro Receipt (USD)",
            "difficulty": "standard",
            "filename": "01_clean_bistro.png",
            "description": "Clean printed restaurant bill with 4 items, sales tax, and included tip.",
            "expected": {
                "merchant": "HARBOR STREET BISTRO",
                "currency": "USD",
                "items": [
                    {"name": "Truffle Mushroom Pasta", "quantity": 1, "unit_price": 24.50, "line_total": 24.50},
                    {"name": "Grilled Atlantic Salmon", "quantity": 1, "unit_price": 31.00, "line_total": 31.00},
                    {"name": "Craft Citrus Soda", "quantity": 2, "unit_price": 5.50, "line_total": 11.00},
                    {"name": "Tiramisu Share Plate", "quantity": 1, "unit_price": 15.50, "line_total": 15.50},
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
            "description": "Multi-quantity line items with 10% service charge and negative member discount.",
            "expected": {
                "merchant": "VICTORIA HARBOUR DIM SUM",
                "currency": "HKD",
                "items": [
                    {"name": "Shrimp Har Gow", "quantity": 2, "unit_price": 42.00, "line_total": 84.00},
                    {"name": "Pork Siu Mai", "quantity": 3, "unit_price": 36.00, "line_total": 108.00},
                    {"name": "Crispy Roast Pork", "quantity": 1, "unit_price": 78.00, "line_total": 78.00},
                    {"name": "Pu-erh Tea Charge", "quantity": 2, "unit_price": 17.00, "line_total": 34.00},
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
            "description": "Faded thermal ink, coffee ring smudge over prices, crease shadow, slight tilt, and camera blur.",
            "expected": {
                "merchant": "NIGHT OWL RAMEN HOUSE",
                "currency": "USD",
                "items": [
                    {"name": "Spicy Tonkotsu Ramen", "quantity": 1, "unit_price": 18.80, "line_total": 18.80},
                    {"name": "Black Garlic Shoyu Ramen", "quantity": 1, "unit_price": 17.50, "line_total": 17.50},
                    {"name": "Pan-Fried Gyoza", "quantity": 2, "unit_price": 8.60, "line_total": 17.20},
                    {"name": "Matcha Highball", "quantity": 2, "unit_price": 9.50, "line_total": 19.00},
                    {"name": "Soft-Boiled Egg Extra", "quantity": 1, "unit_price": 3.50, "line_total": 3.50},
                ],
                "subtotal": 76.00,
                "tax": 6.46,
                "service_charge": 0.00,
                "tip": 12.00,
                "discount": 0.00,
                "total": 94.46,
            },
        },
    ]

    (SAMPLES_DIR / "ground_truth.json").write_text(
        json.dumps(ground_truth, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Generated {len(ground_truth)} reproducible sample receipts in {SAMPLES_DIR}")


if __name__ == "__main__":
    main()
