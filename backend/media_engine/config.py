# =========================================================
# SECUREX MEDIA ENGINE CONFIGURATION
# =========================================================
# Hardware-aware configuration for CPU-only laptops
# (tested target: Intel i5-1334U, 16 GB RAM, Iris Xe).
# =========================================================

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TMP_MEDIA_DIR = BASE_DIR / "tmp_media"
MODELS_CACHE_DIR = Path(
    os.getenv("SECUREX_MODELS_CACHE_DIR") or (BASE_DIR / "models_cache")
)

# Ensure isolated temporary upload directory exists (never exposed publicly)
TMP_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
MODELS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# CPU threading control to avoid saturating memory/CPU on laptops
CPU_THREADS = max(1, int(os.getenv("SECUREX_CPU_THREADS", "4")))

# Upload restrictions
MAX_IMAGE_BYTES = int(os.getenv("SECUREX_MAX_IMAGE_MB", "15")) * 1024 * 1024
MAX_AUDIO_BYTES = int(os.getenv("SECUREX_MAX_AUDIO_MB", "25")) * 1024 * 1024
MAX_VIDEO_BYTES = int(os.getenv("SECUREX_MAX_VIDEO_MB", "60")) * 1024 * 1024
MAX_VIDEO_SECONDS = int(os.getenv("SECUREX_MAX_VIDEO_SECONDS", "120"))
MAX_AUDIO_SECONDS = int(os.getenv("SECUREX_MAX_AUDIO_SECONDS", "180"))

# Video frame sampling (CPU-friendly frame-based analysis)
VIDEO_MAX_SAMPLED_FRAMES = int(os.getenv("SECUREX_VIDEO_MAX_FRAMES", "12"))
VIDEO_MIN_SAMPLED_FRAMES = 4

# Audio model standard sampling rate
AUDIO_TARGET_SR = 16000
AUDIO_CHUNK_SECONDS = 4.0
AUDIO_MAX_CHUNKS = 8

# Decision thresholds (documented, uncalibrated softmax scores)
# Between INCONCLUSIVE_LOW and MANIPULATION_HIGH => "Inconclusive"
# Never claim calibrated probability without held-out calibration.
MANIPULATION_HIGH_THRESHOLD = 0.65
AUTHENTIC_LOW_THRESHOLD = 0.35

# Allowed formats
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv", ".avi"}

# Optional secondary AI-generated image detector toggle
ENABLE_SDXL_MODEL = os.getenv("SECUREX_ENABLE_SDXL_MODEL", "false").lower() == "true"

# =========================================================
# PRETRAINED MODEL REGISTRY
# =========================================================
MODEL_REGISTRY = {
    "image_deepfake": {
        "model_id": "prithivMLmods/Deep-Fake-Detector-v2-Model",
        "version": "v2-vit-base-patch16-224",
        "architecture": "ViTForImageClassification (google/vit-base-patch16-224-in21k base)",
        "task_scope": "binary_deepfake_and_synthetic_image_classification",
        "license": "apache-2.0",
        "approx_size_mb": 327,
        "source": "https://huggingface.co/prithivMLmods/Deep-Fake-Detector-v2-Model",
        "files_needed": ["config.json", "preprocessor_config.json", "model.safetensors"],
        "manipulation_labels": {"deepfake", "fake", "manipulated", "spoof", "synthetic", "ai", "artificial"},
        "authentic_labels": {"realism", "real", "authentic", "human", "bonafide"},
        # CRITICAL VERIFIED OVERRIDE (2026-12-22):
        # Upstream config.json declares {0: 'Realism', 1: 'Deepfake'},
        # but empirical validation across two independent labelled datasets
        # (Hemg/deepfake-and-real-images + UniDataPro real portraits, n=17)
        # proved raw logits are inverted: ROC-AUC jumped from 0.0278 -> 0.9394
        # (and accuracy on n=12 Hemg jumped from 0.083 -> 0.917) with {0: 'Deepfake', 1: 'Realism'}.
        "id2label_override": {0: "Deepfake", 1: "Realism"},
        "limitations": (
            "Trained primarily on real vs deepfake portrait/image benchmarks. "
            "Empirical audit found upstream config.json swaps indices 0 and 1; "
            "SecureX applies a verified override (0=Deepfake, 1=Realism). "
            "Not guaranteed to catch all unseen modern diffusion generators or "
            "subtle partial face-swap edits. Heavy compression/resizing can degrade accuracy. "
            "Outputs are uncalibrated softmax scores, not statistically calibrated probabilities."
        ),
    },
    "image_ai_generated": {
        "model_id": "Organika/sdxl-detector",
        "version": "swin-sdxl-v1",
        "architecture": "SwinForImageClassification",
        "task_scope": "ai_generated_image_classification",
        "license": "apache-2.0",
        "approx_size_mb": 350,
        "source": "https://huggingface.co/Organika/sdxl-detector",
        "files_needed": ["config.json", "preprocessor_config.json", "model.safetensors"],
        "manipulation_labels": {"artificial", "ai", "fake", "generated"},
        "authentic_labels": {"human", "real", "authentic"},
        "limitations": (
            "Specialized for diffusion/AI-generated image artifacts (e.g., SDXL), "
            "NOT designed as a primary face-swap deepfake detector."
        ),
    },
    "audio_antispoof": {
        "model_id": "mo-thecreator/Deepfake-audio-detection",
        "version": "wav2vec2-base-antispoof-v1",
        "architecture": "Wav2Vec2ForSequenceClassification (wav2vec2-base)",
        "task_scope": "synthetic_and_spoofed_speech_detection",
        "license": "apache-2.0",
        "approx_size_mb": 361,
        "source": "https://huggingface.co/mo-thecreator/Deepfake-audio-detection",
        "files_needed": ["config.json", "preprocessor_config.json", "model.safetensors"],
        "manipulation_labels": {"fake", "spoof", "deepfake", "synthetic"},
        "authentic_labels": {"real", "bonafide", "authentic", "genuine"},
        "limitations": (
            "Detects acoustic artifacts associated with synthetic/spoofed speech. "
            "Does NOT verify speaker identity (cannot confirm who is speaking). "
            "Background noise, phone-line compression, or very short clips (<1.5s) "
            "reduce reliability. Outputs are uncalibrated softmax scores. "
            "Training dataset details are sparsely documented on the upstream model card; "
            "results should be interpreted alongside independent verification."
        ),
    },
}

# Community awareness safeguard for media threats:
# Do NOT publish a single uncertain media result to community awareness.
MEDIA_AWARENESS_MIN_SCORE = 0.80
MEDIA_AWARENESS_ALLOWED_TYPES = {"image", "audio", "video"}
