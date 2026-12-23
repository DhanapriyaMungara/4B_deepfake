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
# Between AUTHENTIC_LOW_THRESHOLD and MANIPULATION_HIGH_THRESHOLD => "Inconclusive"
# Never claim calibrated probability without held-out calibration.
MANIPULATION_HIGH_THRESHOLD = 0.65
AUTHENTIC_LOW_THRESHOLD = 0.35

# Image detection pathways (kept strictly separate — NEVER mix scores)
IMAGE_MODE_AUTO = "auto"
IMAGE_MODE_GENERAL_AI = "general_ai"
IMAGE_MODE_PORTRAIT = "portrait"
ALLOWED_IMAGE_MODES = {IMAGE_MODE_AUTO, IMAGE_MODE_GENERAL_AI, IMAGE_MODE_PORTRAIT}

IMAGE_PATHWAY_GENERAL_AI = "general_ai_image"
IMAGE_PATHWAY_PORTRAIT = "portrait_manipulation"

# Portrait routing gate for Auto mode (YuNet face box must meet minimum size & frame share)
PORTRAIT_FACE_MIN_DIM_PX = 40
PORTRAIT_FACE_MIN_AREA_RATIO = 0.015

# Image blur quality gate (Laplacian variance < 60 => Inconclusive on portrait detector)
IMAGE_BLUR_LAPLACIAN_THRESHOLD = 60.0

# Honest Phase B validation gate for General AI-generated image detection (logos, artwork, photos).
# No evaluated candidate cleared statistical acceptance (observed acc >= 92%, Wilson 95% CI low > 90%,
# prec/rec >= 90%, FPR/FNR <= 10%, AUC >= 0.90 across independent datasets including web images).
# Do NOT enable until a candidate passes independent validation and licensing checks.
GENERAL_AI_IMAGE_VALIDATED = False
GENERAL_AI_IMAGE_STATUS_NOTE = (
    "No general AI-image detector passed independent Phase B validation across all sources "
    "(0/5 candidates achieved Wilson 95% CI lower bound > 90%). Leading candidate "
    "abacusai/Smaug-AI-Image-Detector (Apache 2.0) scored 96-98% on FLUX (n=50 splits) and "
    "was blur-resistant, but scored 89.0% on julienlucas_100 (FNR 14.0%) and 67.5% on "
    "LuckyCow web images (recall 40.0%, AUC 0.755). Ateeqq failed julienlucas_300 (75-77% acc, "
    "29-55% FPR); prithiv_3cls_siglip2 collapsed (76-100% FPR). General AI-image detection "
    "therefore returns Inconclusive without running the portrait detector."
)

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
        "task_scope": "portrait_manipulation_and_face_swap_classification",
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
        "validated_scope": (
            "Portrait manipulation benchmarks only (Hemg disjoint n=200: 91.0% acc, 0.965 ROC-AUC, "
            "3.0% FPR, 15.0% FNR; Wilson 95% CI [86.2%, 94.2%]). NOT validated for general AI-generated "
            "logos, illustrations, artwork, or non-portrait photos, and near-chance on compressed video "
            "face-swap frames (Google DFD n=81: 0.507 AUC; Celeb-DF v2 n=96: 0.453 AUC)."
        ),
        "limitations": (
            "Trained primarily on real vs deepfake portrait benchmarks — NOT for logos, illustrations, "
            "artwork, or general AI-generated scenes. Empirical audit found upstream config.json swaps "
            "indices 0 and 1; SecureX applies a verified override (0=Deepfake, 1=Realism). "
            "On disjoint Hemg portraits (n=200) accuracy was 91.0% (FNR 15.0%); on compressed video "
            "face-swap frames (DFD/Celeb-DF) it performed near chance. Outputs are uncalibrated softmax "
            "scores, not statistically calibrated probabilities."
        ),
    },
    "image_ai_generated": {
        "model_id": "Organika/sdxl-detector",
        "version": "swin-sdxl-v1",
        "architecture": "SwinForImageClassification",
        "task_scope": "ai_generated_image_classification",
        "license": "cc-by-nc-3.0",
        "approx_size_mb": 350,
        "source": "https://huggingface.co/Organika/sdxl-detector",
        "files_needed": ["config.json", "preprocessor_config.json", "model.safetensors"],
        "manipulation_labels": {"artificial", "ai", "fake", "generated"},
        "authentic_labels": {"human", "real", "authentic"},
        "limitations": (
            "Optional research-only / non-commercial checkpoint (CC-BY-NC-3.0). "
            "Specialized for SDXL-era artifacts; NOT validated as a universal general "
            "AI-image detector and NOT designed for face-swap deepfake detection."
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
