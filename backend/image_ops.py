"""Receipt image preprocessing, EXIF auto-orientation, trimming, and Pass-2 enhancement.

Uses pure Pillow operations (zero heavy native vision dependencies) so smartphone
photos with EXIF rotation, 12MP+ dimensions, and dark tabletop margins are normalized
cleanly before local VisionPsy2-850M inference.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import io
import logging

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from backend.config import (
    AUTOCONTRAST_CUTOFF_PERCENT,
    CONTRAST_ENHANCE_FACTOR,
    EXIF_ORIENTATION_TAG,
    LARGE_STRIP_UPSCALE_FACTOR,
    MAX_INPUT_LONG_EDGE_PX,
    PRICE_COL_X_END_RATIO,
    PRICE_COL_X_START_RATIO,
    PRICE_COL_Y_END_RATIO,
    PRICE_COL_Y_START_RATIO,
    SMALL_STRIP_UPSCALE_FACTOR,
    SMALL_STRIP_WIDTH_THRESHOLD_PX,
    UNSHARP_PERCENT,
    UNSHARP_RADIUS,
    UNSHARP_THRESHOLD,
)

logger = logging.getLogger(__name__)

# Foreground paper-trimming thresholds (0-255 grayscale luminance scale)
DARK_BORDER_LUMA_THRESHOLD = 115
FOREGROUND_ACTIVE_FRACTION = 0.25
FOREGROUND_MIN_SPAN_RATIO = 0.40
FOREGROUND_TRIM_PADDING_PX = 8
FOREGROUND_SCAN_MAX_WIDTH_PX = 200
MIN_TRIM_IMAGE_SIDE_PX = 64
MIN_BORDER_TRIM_RATIO = 0.03
SHADOW_BLUR_RADIUS_PX = 24
FULL_ENHANCE_MIN_WIDTH_PX = 960
FULL_ENHANCE_UPSCALE_CAP = 1.8
FULL_ENHANCE_CONTRAST = 1.65
INK_DARK_DELTA_THRESHOLD = 28
INK_MIN_DARK_FRACTION = 0.015
INK_MIN_SPAN_RATIO = 0.30
INK_COL_RIGHT_PAD_PX = 18

# Projection-variance deskew scan bounds (degrees) and improvement guard
DESKEW_SCAN_WIDTH_PX = 220
DESKEW_MAX_ANGLE_DEG = 14.0
DESKEW_COARSE_STEP_DEG = 2.0
DESKEW_FINE_STEP_DEG = 0.5
DESKEW_MIN_CORRECTION_DEG = 1.5
DESKEW_MIN_GAIN_RATIO = 1.30
DESKEW_FAR_ANGLE_THRESHOLD_DEG = 5.0
DESKEW_FAR_ANGLE_MIN_GAIN_RATIO = 2.20
DESKEW_INNER_MARGIN_RATIO = 0.14
DESKEW_INK_THRESHOLD = 18


@dataclass(frozen=True)
class PreprocessSummary:
    """Metadata describing smartphone image normalization applied prior to Pass 1.

    Attributes:
        original_size: Input (width, height) in pixels before orientation/resize.
        processed_size: Output (width, height) in pixels fed to VisionPsy2-850M.
        exif_transposed: True if EXIF orientation tag rotated or flipped the photo.
        manual_rotation_deg: Extra clockwise rotation degrees applied by the user.
        deskew_angle_deg: Automatic small-angle deskew rotation applied (degrees, CCW).
        border_trimmed: True if dark tabletop borders were trimmed around the receipt.
        resized: True if the photo exceeded MAX_INPUT_LONG_EDGE_PX and was downscaled.
    """

    original_size: tuple[int, int]
    processed_size: tuple[int, int]
    exif_transposed: bool
    manual_rotation_deg: int
    deskew_angle_deg: float
    border_trimmed: bool
    resized: bool


def register_heif_support() -> bool:
    """Enable native HEIC/HEIF smartphone photo decoding in Pillow if installed.

    Returns:
        True if HEIF/HEIC decoding was registered, False if pillow-heif is unavailable.
    """
    try:
        import pillow_heif

        pillow_heif.register_heif_opener()
        return True
    except ImportError:
        logger.info("pillow-heif not installed; HEIC/HEIF uploads will be unavailable.")
        return False


def encode_image_data_url(
    img: Image.Image,
    fmt: str = "PNG",
    jpeg_quality: int = 92,
) -> str:
    """Serialize a PIL image to an inline base64 data URI for local llama-server calls.

    Args:
        img: Source PIL image.
        fmt: Output format ("PNG" or "JPEG").
        jpeg_quality: Quality factor (1-95) used when fmt is "JPEG".

    Returns:
        Data URI string ready for OpenAI-compatible image_url payloads.
    """
    buf = io.BytesIO()
    rgb = img.convert("RGB")
    if fmt.upper() == "JPEG":
        rgb.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
        mime = "image/jpeg"
    else:
        rgb.save(buf, format="PNG")
        mime = "image/png"
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _find_bright_bounds(gray: Image.Image) -> tuple[int, int, int, int] | None:
    """Locate the bounding box of bright receipt pixels on a downsampled grayscale scan.

    Args:
        gray: Single-channel grayscale PIL image.

    Returns:
        (left, top, right, bottom) in original coordinates, or None if not separable.
    """
    width, height = gray.size
    thumb_w = min(width, FOREGROUND_SCAN_MAX_WIDTH_PX)
    thumb_h = max(1, int(height * (thumb_w / width)))
    small = gray.resize((thumb_w, thumb_h), Image.Resampling.BILINEAR)
    pixels = small.load()

    bright_rows = [
        y
        for y in range(thumb_h)
        if sum(1 for x in range(thumb_w) if pixels[x, y] >= DARK_BORDER_LUMA_THRESHOLD)
        >= thumb_w * FOREGROUND_ACTIVE_FRACTION
    ]
    bright_cols = [
        x
        for x in range(thumb_w)
        if sum(1 for y in range(thumb_h) if pixels[x, y] >= DARK_BORDER_LUMA_THRESHOLD)
        >= thumb_h * FOREGROUND_ACTIVE_FRACTION
    ]
    if not bright_rows or not bright_cols:
        return None

    scale_x = width / thumb_w
    scale_y = height / thumb_h
    left = max(0, int(bright_cols[0] * scale_x) - FOREGROUND_TRIM_PADDING_PX)
    right = min(width, int((bright_cols[-1] + 1) * scale_x) + FOREGROUND_TRIM_PADDING_PX)
    top = max(0, int(bright_rows[0] * scale_y) - FOREGROUND_TRIM_PADDING_PX)
    bottom = min(height, int((bright_rows[-1] + 1) * scale_y) + FOREGROUND_TRIM_PADDING_PX)
    return left, top, right, bottom


def trim_receipt_foreground(img: Image.Image) -> Image.Image:
    """Trim dark tabletop margins around a bright receipt while preserving full receipts.

    Args:
        img: Original uploaded or sample receipt PIL image.

    Returns:
        Cropped RGB image focused on the bright paper region, or original image if no
        significant dark border is detected.
    """
    rgb = img.convert("RGB")
    width, height = rgb.size
    if width < MIN_TRIM_IMAGE_SIDE_PX or height < MIN_TRIM_IMAGE_SIDE_PX:
        return rgb

    bounds = _find_bright_bounds(ImageOps.grayscale(rgb))
    if bounds is None:
        return rgb

    left, top, right, bottom = bounds
    if (right - left) < width * FOREGROUND_MIN_SPAN_RATIO:
        return rgb
    if (bottom - top) < height * FOREGROUND_MIN_SPAN_RATIO:
        return rgb

    # Skip crop when margins are negligible on all four edges
    margin_x = width * MIN_BORDER_TRIM_RATIO
    margin_y = height * MIN_BORDER_TRIM_RATIO
    if left <= margin_x and (width - right) <= margin_x:
        if top <= margin_y and (height - bottom) <= margin_y:
            return rgb

    return rgb.crop((left, top, right, bottom))


def _projection_variance_score(ink_map: Image.Image, angle_deg: float) -> float:
    """Score how horizontal text rows appear after rotating an ink-response map by angle_deg.

    Args:
        ink_map: Grayscale dark-ink response map (high values = printed strokes, 0 = paper).
        angle_deg: Counter-clockwise candidate rotation angle in degrees.

    Returns:
        Row-sum variance inside the safe central crop (higher means sharper horizontal text rows).
    """
    rotated = ink_map.rotate(angle_deg, resample=Image.Resampling.BILINEAR, fillcolor=0)
    w, h = rotated.size
    mx = int(w * DESKEW_INNER_MARGIN_RATIO)
    my = int(h * DESKEW_INNER_MARGIN_RATIO)
    roi = rotated.crop((mx, my, max(mx + 1, w - mx), max(my + 1, h - my)))
    rw, rh = roi.size
    data = roi.tobytes()

    row_sums = [sum(data[r * rw : (r + 1) * rw]) for r in range(rh)]
    if not row_sums:
        return 0.0
    mean = sum(row_sums) / len(row_sums)
    return sum((val - mean) ** 2 for val in row_sums) / len(row_sums)


def estimate_skew_angle(img: Image.Image) -> float:
    """Estimate small handheld tilt (-14..+14 deg) via horizontal ink-projection variance.

    Args:
        img: RGB receipt PIL image.

    Returns:
        Counter-clockwise correction angle in degrees, or 0.0 if already upright.
    """
    width, height = img.size
    if width < MIN_TRIM_IMAGE_SIDE_PX or height < MIN_TRIM_IMAGE_SIDE_PX:
        return 0.0

    gray = ImageOps.grayscale(img)
    scan_w = min(width, DESKEW_SCAN_WIDTH_PX)
    scan_h = max(1, int(height * (scan_w / width)))
    small = gray.resize((scan_w, scan_h), Image.Resampling.BILINEAR)

    # Extract dark text strokes relative to local paper luminance to ignore desk gradients
    bg = small.filter(ImageFilter.GaussianBlur(radius=6))
    ink = ImageChops.subtract(bg, small).point(lambda p: p if p >= DESKEW_INK_THRESHOLD else 0)

    baseline = _projection_variance_score(ink, 0.0)
    if baseline <= 0.0:
        return 0.0

    coarse_angles = [
        -DESKEW_MAX_ANGLE_DEG + i * DESKEW_COARSE_STEP_DEG
        for i in range(int(2 * DESKEW_MAX_ANGLE_DEG / DESKEW_COARSE_STEP_DEG) + 1)
    ]
    best_angle = 0.0
    best_score = baseline
    for ang in coarse_angles:
        score = _projection_variance_score(ink, ang)
        if score > best_score:
            best_score = score
            best_angle = ang

    # Fine pass around best coarse angle at 0.5-degree resolution
    fine_steps = int(2 * DESKEW_COARSE_STEP_DEG / DESKEW_FINE_STEP_DEG) + 1
    for i in range(fine_steps):
        ang = best_angle - DESKEW_COARSE_STEP_DEG + i * DESKEW_FINE_STEP_DEG
        if abs(ang) > DESKEW_MAX_ANGLE_DEG:
            continue
        score = _projection_variance_score(ink, ang)
        if score > best_score:
            best_score = score
            best_angle = ang

    if abs(best_angle) < DESKEW_MIN_CORRECTION_DEG:
        return 0.0
    # Require a decisive interior peak for larger angles to ignore crease/border artifacts
    if abs(best_angle) >= DESKEW_MAX_ANGLE_DEG - DESKEW_FINE_STEP_DEG:
        return 0.0
    required_gain = (
        DESKEW_FAR_ANGLE_MIN_GAIN_RATIO
        if abs(best_angle) >= DESKEW_FAR_ANGLE_THRESHOLD_DEG
        else DESKEW_MIN_GAIN_RATIO
    )
    if best_score < baseline * required_gain:
        return 0.0
    return round(best_angle, 1)


def deskew_receipt(img: Image.Image) -> tuple[Image.Image, float]:
    """Straighten a tilted receipt capture using projection-variance skew estimation.

    Args:
        img: RGB receipt PIL image.

    Returns:
        Tuple of (straightened RGB image, applied counter-clockwise angle in degrees).
    """
    angle = estimate_skew_angle(img)
    if angle == 0.0:
        return img, 0.0

    # Sample corner pixel as neutral border fill to avoid artificial black triangles
    rgb = img.convert("RGB")
    corner_fill = rgb.getpixel((0, 0))
    straightened = rgb.rotate(
        angle,
        resample=Image.Resampling.BICUBIC,
        expand=True,
        fillcolor=corner_fill,
    )
    return straightened, angle


def prepare_receipt_image(
    img: Image.Image,
    rotate_clockwise_deg: int = 0,
    max_long_edge: int = MAX_INPUT_LONG_EDGE_PX,
) -> tuple[Image.Image, PreprocessSummary]:
    """Normalize a raw smartphone receipt photo: EXIF upright, rotate, deskew, trim, resize.

    Args:
        img: Raw PIL image opened directly from upload or disk.
        rotate_clockwise_deg: Optional user rotation in degrees (0, 90, 180, 270).
        max_long_edge: Maximum allowed pixel length of the longer edge.

    Returns:
        Tuple of (normalized RGB PIL image, PreprocessSummary diagnostic record).
    """
    orig_size = img.size
    exif = img.getexif()
    orientation_tag = exif.get(EXIF_ORIENTATION_TAG, 1) if exif else 1
    exif_transposed = orientation_tag != 1

    # Apply EXIF orientation so portrait smartphone photos are never fed sideways
    oriented = ImageOps.exif_transpose(img).convert("RGB")

    normalized_deg = rotate_clockwise_deg % 360
    if normalized_deg:
        oriented = oriented.rotate(-normalized_deg, expand=True)

    # Trim surrounding desk/notebook lines first so background patterns cannot fool deskew
    trimmed_first = trim_receipt_foreground(oriented)
    deskewed, deskew_angle = deskew_receipt(trimmed_first)
    trimmed = trim_receipt_foreground(deskewed) if deskew_angle != 0.0 else trimmed_first
    border_trimmed = trimmed.size != oriented.size

    # Cap resolution so 12MP-48MP smartphone captures stay fast while keeping digits sharp
    resized = False
    long_edge = max(trimmed.size)
    output_img = trimmed
    if long_edge > max_long_edge:
        scale = max_long_edge / long_edge
        new_size = (max(1, int(trimmed.width * scale)), max(1, int(trimmed.height * scale)))
        output_img = trimmed.resize(new_size, Image.Resampling.LANCZOS)
        resized = True

    summary = PreprocessSummary(
        original_size=orig_size,
        processed_size=output_img.size,
        exif_transposed=exif_transposed,
        manual_rotation_deg=normalized_deg,
        deskew_angle_deg=deskew_angle,
        border_trimmed=border_trimmed,
        resized=resized,
    )
    return output_img, summary


def _find_ink_bounds(img: Image.Image) -> tuple[int, int, int, int]:
    """Locate the (left, top, right, bottom) pixel span of printed ink on dark or white scans.

    Args:
        img: Trimmed receipt RGB image.

    Returns:
        Tuple of (ink_left, ink_top, ink_right, ink_bottom) in pixel coordinates.
    """
    width, height = img.size
    if width < MIN_TRIM_IMAGE_SIDE_PX or height < MIN_TRIM_IMAGE_SIDE_PX:
        return 0, 0, width, height

    gray = ImageOps.grayscale(img)
    thumb_w = min(width, FOREGROUND_SCAN_MAX_WIDTH_PX)
    thumb_h = max(1, int(height * (thumb_w / width)))
    small = gray.resize((thumb_w, thumb_h), Image.Resampling.BILINEAR)
    bg = small.filter(ImageFilter.GaussianBlur(radius=6))
    s_px = small.load()
    b_px = bg.load()

    # First locate vertical ink span to ignore blank white A4 scanner margins
    ink_rows = [
        y
        for y in range(thumb_h)
        if sum(
            1
            for x in range(thumb_w)
            if (b_px[x, y] - s_px[x, y]) >= INK_DARK_DELTA_THRESHOLD
        )
        >= max(2, int(thumb_w * INK_MIN_DARK_FRACTION))
    ]
    scale_y = height / thumb_h
    if ink_rows:
        y_row_start, y_row_end = ink_rows[0], ink_rows[-1] + 1
        top = max(0, int(y_row_start * scale_y) - INK_COL_RIGHT_PAD_PX)
        bottom = min(height, int(y_row_end * scale_y) + INK_COL_RIGHT_PAD_PX)
        if (bottom - top) < height * INK_MIN_SPAN_RATIO:
            top, bottom = 0, height
            y_row_start = int(thumb_h * PRICE_COL_Y_START_RATIO)
            y_row_end = max(y_row_start + 1, int(thumb_h * PRICE_COL_Y_END_RATIO))
    else:
        top, bottom = 0, height
        y_row_start = int(thumb_h * PRICE_COL_Y_START_RATIO)
        y_row_end = max(y_row_start + 1, int(thumb_h * PRICE_COL_Y_END_RATIO))

    band_h = max(1, y_row_end - y_row_start)
    ink_cols = [
        x
        for x in range(thumb_w)
        if sum(
            1
            for y in range(y_row_start, y_row_end)
            if (b_px[x, y] - s_px[x, y]) >= INK_DARK_DELTA_THRESHOLD
        )
        >= max(2, int(band_h * INK_MIN_DARK_FRACTION))
    ]
    if not ink_cols:
        return 0, top, width, bottom

    scale_x = width / thumb_w
    left = max(0, int(ink_cols[0] * scale_x))
    right = min(width, int((ink_cols[-1] + 1) * scale_x) + INK_COL_RIGHT_PAD_PX)
    if (right - left) < width * INK_MIN_SPAN_RATIO:
        return 0, top, width, bottom
    return left, top, right, bottom


def crop_and_enhance_price_column(img: Image.Image) -> Image.Image:
    """Auto-trim borders, locate printed ink span, crop right price strip, and sharpen.

    Args:
        img: Original or normalized full receipt PIL image.

    Returns:
        Contrast-enhanced RGB image focused on the right-aligned price column.
    """
    framed = trim_receipt_foreground(img)
    width, height = framed.size
    ink_left, ink_top, ink_right, ink_bottom = _find_ink_bounds(framed)
    ink_span_x = ink_right - ink_left
    ink_span_y = ink_bottom - ink_top
    x_start = max(0, int(ink_left + ink_span_x * PRICE_COL_X_START_RATIO))
    x_end = min(width, max(x_start + 16, int(ink_left + ink_span_x * PRICE_COL_X_END_RATIO)))
    y_start = max(0, int(ink_top + ink_span_y * PRICE_COL_Y_START_RATIO))
    y_end = min(height, max(y_start + 16, int(ink_top + ink_span_y * PRICE_COL_Y_END_RATIO)))

    crop_box = (x_start, y_start, x_end, y_end)
    strip = framed.crop(crop_box)

    gray = ImageOps.grayscale(strip)
    auto = ImageOps.autocontrast(gray, cutoff=AUTOCONTRAST_CUTOFF_PERCENT)
    scale = (
        SMALL_STRIP_UPSCALE_FACTOR
        if auto.width < SMALL_STRIP_WIDTH_THRESHOLD_PX
        else LARGE_STRIP_UPSCALE_FACTOR
    )

    upscaled = auto.resize(
        (int(auto.width * scale), int(auto.height * scale)),
        Image.Resampling.LANCZOS,
    )
    sharpened = upscaled.filter(
        ImageFilter.UnsharpMask(
            radius=UNSHARP_RADIUS,
            percent=UNSHARP_PERCENT,
            threshold=UNSHARP_THRESHOLD,
        )
    )
    boosted = ImageEnhance.Contrast(sharpened).enhance(CONTRAST_ENHANCE_FACTOR)
    return boosted.convert("RGB")


def enhance_full_receipt_shadow_free(img: Image.Image) -> Image.Image:
    """Normalize uneven illumination and sharpen a full receipt for fallback Pass-2 re-reads.

    Args:
        img: Original or normalized receipt PIL image.

    Returns:
        Shadow-normalized, sharpened RGB image of the full trimmed receipt.
    """
    framed = trim_receipt_foreground(img)
    gray = ImageOps.grayscale(framed)

    # Subtract low-frequency lighting gradient to flatten shadows and coffee stains
    bg_blur = gray.filter(ImageFilter.GaussianBlur(radius=SHADOW_BLUR_RADIUS_PX))
    diff = ImageChops.difference(bg_blur, gray)
    normalized = ImageOps.invert(ImageOps.autocontrast(diff, cutoff=1))

    width, height = normalized.size
    if width < FULL_ENHANCE_MIN_WIDTH_PX:
        scale = min(FULL_ENHANCE_UPSCALE_CAP, FULL_ENHANCE_MIN_WIDTH_PX / max(width, 1))
        normalized = normalized.resize(
            (int(width * scale), int(height * scale)),
            Image.Resampling.LANCZOS,
        )

    sharpened = normalized.filter(
        ImageFilter.UnsharpMask(
            radius=UNSHARP_RADIUS,
            percent=UNSHARP_PERCENT,
            threshold=UNSHARP_THRESHOLD,
        )
    )
    boosted = ImageEnhance.Contrast(sharpened).enhance(FULL_ENHANCE_CONTRAST)
    return boosted.convert("RGB")
