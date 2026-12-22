# =========================================================
# SECUREX REPRODUCIBLE MODEL DOWNLOAD & VERIFICATION SCRIPT
# =========================================================
# Downloads ONLY the compact inference weights needed for
# local CPU deployment (no optimizer states or extra bins):
#   1. Image Deepfake: prithivMLmods/Deep-Fake-Detector-v2-Model (~327 MB)
#   2. Audio Anti-Spoof: mo-thecreator/Deepfake-audio-detection (~361 MB)
#   3. Face Detector: OpenCV Zoo YuNet ONNX (~0.23 MB, MIT)
# Optional (--include-sdxl):
#   4. AI-Generated Image: Organika/sdxl-detector (~350 MB)
#
# Total default download: ~688 MB (well within 16 GB budget).
# =========================================================

import argparse
import urllib.request
from pathlib import Path

from huggingface_hub import hf_hub_download

from media_engine.config import MODELS_CACHE_DIR, MODEL_REGISTRY

YUNET_FILENAME = "face_detection_yunet_2023mar.onnx"
YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)


def download_yunet() -> None:
    target = MODELS_CACHE_DIR / YUNET_FILENAME
    print(f"\n[face_detector] Checking OpenCV Zoo YuNet ONNX (~0.23 MB, MIT)")
    if target.exists() and target.stat().st_size > 100_000:
        size_kb = target.stat().st_size / 1024
        print(f"  OK  {YUNET_FILENAME} already cached ({size_kb:.1f} KB) -> {target}")
        return
    urllib.request.urlretrieve(YUNET_URL, str(target))
    size_kb = target.stat().st_size / 1024
    print(f"  OK  {YUNET_FILENAME} ({size_kb:.1f} KB) -> {target}")


def download_model(key: str) -> None:
    entry = MODEL_REGISTRY[key]
    model_id = entry["model_id"]
    print(f"\n[{key}] Downloading {model_id} (~{entry['approx_size_mb']} MB, {entry['license']})")
    for filename in entry["files_needed"]:
        path = hf_hub_download(
            repo_id=model_id,
            filename=filename,
            cache_dir=str(MODELS_CACHE_DIR),
        )
        size_mb = Path(path).stat().st_size / (1024 * 1024)
        print(f"  OK  {filename} ({size_mb:.1f} MB) -> {path}")


def main():
    parser = argparse.ArgumentParser(description="Download SecureX pretrained CPU models")
    parser.add_argument(
        "--include-sdxl",
        action="store_true",
        help="Also download optional Organika/sdxl-detector (~350 MB)",
    )
    args = parser.parse_args()

    print("=" * 65)
    print("SECUREX MODEL SETUP")
    print(f"Cache directory: {MODELS_CACHE_DIR}")
    print("=" * 65)

    download_model("image_deepfake")
    download_model("audio_antispoof")
    download_yunet()
    if args.include_sdxl:
        download_model("image_ai_generated")

    print("\nAll requested models downloaded and cached successfully.")
    print("Verify status anytime via GET http://127.0.0.1:8000/media/model-status")


if __name__ == "__main__":
    main()
