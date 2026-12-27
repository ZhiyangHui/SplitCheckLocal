"""Local receipt privacy detection and visual footer redaction helpers.

Detects sensitive payment/personal tokens (card last-4 patterns, phone numbers,
emails, auth codes) from extracted text and masks the lower payment/footer band of a
receipt image locally before sharing in group chats.
"""

from __future__ import annotations

import re

from PIL import Image, ImageDraw, ImageFilter

from backend.image_ops import encode_image_data_url, trim_receipt_foreground
from backend.schemas import ParsedReceipt

# Default lower-band fraction of a receipt containing card/member/auth footer lines
DEFAULT_FOOTER_REDACT_START_RATIO = 0.78
REDACT_BLUR_RADIUS_PX = 14
REDACT_MASK_RGB = (20, 24, 30)

# Regex patterns flagging potential personal/payment identifiers in receipt text
SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("card_digits", re.compile(r"(?:\*{2,}|x{2,})\s*\d{4}|\b(?:visa|mastercard|amex|unionpay)\b", re.I)),
    ("email_address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone_number", re.compile(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3,4}\)?[\s\-]?\d{4}[\s\-]?\d{3,4})")),
    ("auth_or_member_id", re.compile(r"\b(?:auth|approval|member|card\s*no|acct)\s*[:#]?\s*[A-Z0-9\-]{4,}\b", re.I)),
]


def detect_sensitive_tokens(raw_text: str, receipt: ParsedReceipt | None = None) -> list[str]:
    """Scan raw model output and parsed fields for potential PII or payment identifiers.

    Args:
        raw_text: Raw text returned by VisionPsy2-850M or OCR traces.
        receipt: Optional ParsedReceipt whose merchant/notes are also checked.

    Returns:
        Sorted list of distinct sensitive-category labels detected locally.
    """
    corpus_parts = [raw_text or ""]
    if receipt is not None:
        corpus_parts.append(receipt.merchant)
        corpus_parts.extend(receipt.uncertainty_notes)
        for item in receipt.items:
            corpus_parts.append(item.name)
            if item.visual_note:
                corpus_parts.append(item.visual_note)

    corpus = "\n".join(corpus_parts)
    found: set[str] = set()
    for label, pattern in SENSITIVE_PATTERNS:
        if pattern.search(corpus):
            found.add(label)

    return sorted(found)


def redact_receipt_footer(
    img: Image.Image,
    start_ratio: float = DEFAULT_FOOTER_REDACT_START_RATIO,
    mode: str = "blur",
) -> Image.Image:
    """Mask the bottom payment/footer region of a receipt image for safe group sharing.

    Args:
        img: Source receipt PIL image.
        start_ratio: Vertical start ratio (0.40..0.95) where footer redaction begins.
        mode: Masking mode ("blur" for heavy Gaussian blur, "solid" for opaque bar).

    Returns:
        Redacted RGB PIL image with the lower band masked locally.
    """
    clamped_ratio = max(0.40, min(0.95, float(start_ratio)))
    framed = trim_receipt_foreground(img).copy()
    width, height = framed.size
    y_start = int(height * clamped_ratio)

    if mode == "solid":
        draw = ImageDraw.Draw(framed)
        draw.rectangle([0, y_start, width, height], fill=REDACT_MASK_RGB)
        draw.text((20, y_start + 12), "PAYMENT / FOOTER REDACTED LOCALLY", fill=(180, 195, 210))
        return framed

    # Heavy Gaussian blur preserves visual receipt context while obscuring printed digits
    footer_crop = framed.crop((0, y_start, width, height))
    blurred = footer_crop.filter(ImageFilter.GaussianBlur(radius=REDACT_BLUR_RADIUS_PX))
    framed.paste(blurred, (0, y_start))

    draw = ImageDraw.Draw(framed)
    draw.line([(0, y_start), (width, y_start)], fill=(56, 189, 248), width=2)
    return framed


def redact_receipt_to_data_url(
    img: Image.Image,
    start_ratio: float = DEFAULT_FOOTER_REDACT_START_RATIO,
    mode: str = "blur",
) -> str:
    """Redact a receipt footer and encode the safe-to-share image as a PNG data URI.

    Args:
        img: Source receipt PIL image.
        start_ratio: Vertical start ratio (0.40..0.95) for masking.
        mode: "blur" or "solid".

    Returns:
        Base64 PNG data URL string of the redacted receipt.
    """
    redacted = redact_receipt_footer(img, start_ratio=start_ratio, mode=mode)
    return encode_image_data_url(redacted, fmt="PNG")
