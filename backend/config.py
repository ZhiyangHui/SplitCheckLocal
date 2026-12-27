"""Centralized paths, numerical constants, and runtime settings for SplitCheckLocal.

Exposes immutable configuration objects loaded from environment variables once at
startup so deep business modules stay free of scattered magic numbers and os.getenv calls.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

# Repository-relative directory paths (avoid machine-specific absolute paths)
REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = REPO_ROOT / "samples"
FRONTEND_DIR = REPO_ROOT / "frontend"
MODELS_DIR = REPO_ROOT / "models"
EVAL_DIR = REPO_ROOT / "eval"

# Application metadata
APP_NAME = "SplitCheckLocal"
APP_VERSION = "1.8.0"

# Local single-GPU inference concurrency limit to keep llama-server responsive
MAX_CONCURRENT_INFERENCES = 1

# Upload guardrails and smartphone capture normalization bounds
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024
MAX_DECODED_PIXELS = 40_000_000
MAX_INPUT_LONG_EDGE_PX = 1600
VALID_ROTATION_DEGREES = (0, 90, 180, 270)
EXIF_ORIENTATION_TAG = 274

# Deterministic audit and currency rounding tolerances (in receipt currency units)
PRICE_ROUNDING_TOLERANCE = 0.02
PRICE_EXACT_EPSILON = 0.005
ROUNDING_HALF_UP_BIAS = 1e-9
CENTS_PER_UNIT = 100
ONE_CENT_STEP = 0.01

# Local VisionPsy2-850M inference defaults
DEFAULT_VISIONPSY_BASE_URL = "http://127.0.0.1:8081"
DEFAULT_VISIONPSY_MODEL_NAME = "qvac/VisionPsy2-850M (q8_0 GGUF via llama.cpp Metal)"
LLAMA_SERVER_MODEL_ALIAS = "VisionPsy2-850M"
PASS1_MAX_TOKENS = 2560
PASS2_MAX_TOKENS = 512
INFERENCE_TIMEOUT_SECONDS = 120.0
HEALTH_CHECK_TIMEOUT_SECONDS = 3.0
GREEDY_TEMPERATURE = 0.0
DEFAULT_REPEAT_PENALTY = 1.0

# Pass-2 right-aligned price column crop ratios and enhancement parameters
PRICE_COL_X_START_RATIO = 0.55
PRICE_COL_X_END_RATIO = 1.00
PRICE_COL_Y_START_RATIO = 0.15
PRICE_COL_Y_END_RATIO = 0.92
AUTOCONTRAST_CUTOFF_PERCENT = 2
SMALL_STRIP_WIDTH_THRESHOLD_PX = 320
SMALL_STRIP_UPSCALE_FACTOR = 3.0
LARGE_STRIP_UPSCALE_FACTOR = 2.0
UNSHARP_RADIUS = 2.5
UNSHARP_PERCENT = 220
UNSHARP_THRESHOLD = 2
CONTRAST_ENHANCE_FACTOR = 1.6

# Cap disputed items in cross-pass combination search (2^10 = 1024 combos max)
MAX_DISPUTED_ITEMS_FOR_SEARCH = 10

# Privacy footer redaction vertical bounds (fraction of receipt height)
DEFAULT_FOOTER_REDACT_START_RATIO = 0.78
MIN_FOOTER_REDACT_RATIO = 0.40
MAX_FOOTER_REDACT_RATIO = 0.95


@dataclass(frozen=True)
class AppSettings:
    """Immutable runtime settings for the SplitCheckLocal backend service.

    Attributes:
        visionpsy_base_url: Local OpenAI-compatible llama-server base URL.
        visionpsy_model_name: Display name reported in health checks and evaluations.
        inference_timeout_s: Timeout in seconds for multimodal completion requests.
    """

    visionpsy_base_url: str
    visionpsy_model_name: str
    inference_timeout_s: float = INFERENCE_TIMEOUT_SECONDS


def load_settings() -> AppSettings:
    """Build runtime settings from environment variables with safe local defaults.

    Returns:
        Frozen AppSettings instance for dependency injection across backend modules.
    """
    return AppSettings(
        visionpsy_base_url=os.getenv("VISIONPSY_BASE_URL", DEFAULT_VISIONPSY_BASE_URL),
        visionpsy_model_name=os.getenv("VISIONPSY_MODEL_NAME", DEFAULT_VISIONPSY_MODEL_NAME),
        inference_timeout_s=INFERENCE_TIMEOUT_SECONDS,
    )
