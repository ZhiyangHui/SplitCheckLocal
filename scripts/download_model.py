"""Download official QVAC VisionPsy2-850M GGUF weights and multimodal projector.

Fetches one selected quantization file alongside the shared mmproj vision projector
into the local models/ directory for offline llama.cpp inference.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from huggingface_hub import hf_hub_download

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Official Hugging Face GGUF repository and shared multimodal vision projector
HF_REPO_ID = "qvac/VisionPsy2-850M-GGUF"
MMPROJ_FILENAME = "mmproj-VisionPsy2-850M-q8.gguf"
DEFAULT_MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

# Supported VisionPsy2-850M GGUF quantization variants
QUANT_FILES: dict[str, str] = {
    "q8_0": "VisionPsy2-850M-q8_0.gguf",
    "q4_k_m": "VisionPsy2-850M-q4_k_m-imat.gguf",
    "q5_k_m": "VisionPsy2-850M-q5_k_m-imat.gguf",
    "bf16": "VisionPsy2-850M-bf16.gguf",
}


def download_weights(quant: str, output_dir: Path) -> list[Path]:
    """Download the requested LM quantization and shared vision projector from Hugging Face.

    Args:
        quant: Key from QUANT_FILES (e.g., "q8_0" or "q4_k_m").
        output_dir: Destination folder for downloaded GGUF files.

    Returns:
        List of local Paths pointing to the downloaded GGUF files.

    Raises:
        KeyError: If quant is not a supported key in QUANT_FILES.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []

    for filename in [QUANT_FILES[quant], MMPROJ_FILENAME]:
        logger.info("Downloading %s/%s -> %s", HF_REPO_ID, filename, output_dir)
        saved_path = hf_hub_download(
            repo_id=HF_REPO_ID,
            filename=filename,
            local_dir=str(output_dir),
        )
        logger.info("Saved model file: %s", saved_path)
        downloaded.append(Path(saved_path))

    return downloaded


def main() -> None:
    """Parse CLI arguments and fetch VisionPsy2-850M GGUF assets locally."""
    parser = argparse.ArgumentParser(description="Download VisionPsy2-850M GGUF files.")
    parser.add_argument(
        "--quant",
        choices=list(QUANT_FILES.keys()),
        default="q8_0",
        help="Quantization variant to download (default: q8_0, ~812 MB).",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=DEFAULT_MODELS_DIR,
        help="Output directory for GGUF model files.",
    )
    args = parser.parse_args()
    download_weights(args.quant, args.dir)


if __name__ == "__main__":
    main()
