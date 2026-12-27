"""Download QVAC VisionPsy2-850M GGUF weights and vision projector."""

from __future__ import annotations

import argparse
from pathlib import Path
from huggingface_hub import hf_hub_download

REPO_ID = "qvac/VisionPsy2-850M-GGUF"
MMPROJ_FILE = "mmproj-VisionPsy2-850M-q8.gguf"

QUANT_FILES = {
    "q8_0": "VisionPsy2-850M-q8_0.gguf",
    "q4_k_m": "VisionPsy2-850M-q4_k_m-imat.gguf",
    "q5_k_m": "VisionPsy2-850M-q5_k_m-imat.gguf",
    "bf16": "VisionPsy2-850M-bf16.gguf",
}


def main() -> None:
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
        default=Path(__file__).resolve().parent.parent / "models",
        help="Output directory for GGUF models.",
    )
    args = parser.parse_args()
    args.dir.mkdir(parents=True, exist_ok=True)

    for filename in [QUANT_FILES[args.quant], MMPROJ_FILE]:
        print(f"Downloading {REPO_ID}/{filename} -> {args.dir} ...")
        path = hf_hub_download(repo_id=REPO_ID, filename=filename, local_dir=str(args.dir))
        print(f"Saved: {path}")


if __name__ == "__main__":
    main()
