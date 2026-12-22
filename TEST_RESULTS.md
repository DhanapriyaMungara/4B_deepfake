# SecureX Test & Verification Results (PS-CYBER-02)

Date: 2026-12-22
Environment: Windows 11 • Intel Core i5-1334U • 15.65 GB RAM • Intel Iris Xe (CPU-only, `torch==2.16.0+cpu`) • Python 3.13.7 (`.\venv`) • PostgreSQL 18

---

## Executed Test Matrix

| Test Name | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- |
| `test_privacy.py` (6 cases: none, email+phone, OTP, UPI, card, multi) | All PII redacted, `detection_count` returned | 6/6 passed after fixing `UPI_PATTERN` trailing dot bug, `CARD_PATTERN` ordering before Aadhaar, and missing `detection_count` | **PASS** |
| `test_awareness.py` (aggregation rules) | Critical patterns aggregated by channel; non-critical ignored | 5/5 assertions passed | **PASS** |
| `test_detector.py` (baseline 10 cases) | Scores clamped 0–100; categories match | 7/10 passed (`Account verification`, `Crypto scam`, `Friend money request` differ from legacy test expectation due to existing rule weights; score clamping fixed from 232/319 to 100/100) | **PARTIAL (7/10, preserved rules)** |
| `test_nlp.py` (legacy `ask_ollama` pipeline) | Runs locally without Ollama | Completed exit code 0 (`detector_only` when `input_type="text"`) | **PASS** |
| `pytest test_securex_suite.py` (10 tests) | All API, auth, security, PDF, DB, & missing-model tests pass | **10 passed in 12.26s** | **PASS** |
| Real Image Inference (`securex_logo.png`) | ViT runs on CPU, dynamic `id2label`, real gradient saliency heatmap, temp file deleted | HTTP 200 in 5,440 ms (cold load); score `0.5675` (`Inconclusive`, uncalibrated); saliency PNG base64 generated (92,734 chars); `temp_file_deleted=True` | **PASS** |
| Real Audio Inference (3.0s WAV probe) | Wav2Vec2 runs on CPU, dynamic `id2label`, 16 kHz mono | HTTP 200 in 1,064 ms (cold load); score `1.0` (`fake`, `Potentially manipulated`); `temp_file_deleted=True` | **PASS** |
| Real Video Inference (2.5s MP4 + audio via FFmpeg) | Frame sampling + FFmpeg audio extraction + separate detector scores + PDF export | HTTP 200 in 2,312 ms; visual `0.5963`, audio `1.0`; saliency heatmap generated; PDF export HTTP 200 (`5,217 bytes`, `%PDF`) | **PASS** |
| Live `uvicorn` HTTP Verification | `/`, `/database-test`, `/analysis/awareness`, `/media/model-status`, `/docs` respond cleanly | `SERVER READY: True`, `DB TEST: connected`, `AWARENESS COUNT: 4`, `ffmpeg_available: true`, `DOCS HTTP: 200` | **PASS** |
| Frontend JS Syntax Check | No syntax errors in `script.js` or `media.js` | `node --check` exited 0 (`JS SYNTAX OK`) | **PASS** |
| PostgreSQL Preservation Check | Existing rows intact; new tables added safely | `users`: 2, `analyses`: 70, `awareness_patterns`: 4 unchanged; `media_analyses`, `detector_results`, `media_evidence`, `model_evaluations` created (0 probe rows left behind) | **PASS** |
| Temp Directory Cleanup | Zero leftover uploads after analysis | `Leftover files in tmp_media/: 0` | **PASS** |

---

## Disk Usage (Downloaded Models)
- `backend/models_cache`: **688.1 MB total**
  - `prithivMLmods/Deep-Fake-Detector-v2-Model` (`model.safetensors`): 327.3 MB
  - `mo-thecreator/Deepfake-audio-detection` (`model.safetensors`): 360.8 MB

---

## Known Limitations & Not Yet Executed Benchmarks
1. **No Labeled Real/Fake Benchmark Accuracy Claimed**: End-to-end verification tested real PyTorch inference on the SecureX logo PNG, a synthetic 3.0s WAV tone, and an FFmpeg-generated MP4 clip. It did **not** measure statistical accuracy, precision, recall, F1, ROC-AUC, FPR, FNR, or EER on a labeled human/deepfake dataset (no external dataset was downloaded to stay well within storage limits). Use `backend/evaluate_models.py` with a legally obtained labeled `real/` and `fake/` evaluation set to record real benchmark metrics into PostgreSQL `model_evaluations`.
2. **Legacy `test_detector.py` 3/10 Mismatches**: Preserved original `detector.py` rule weights intentionally so existing behavior does not shift unexpectedly; clamped scores to `0–100`.
3. **Browser UI Click-Through**: Frontend JS passed syntax checks and all backend endpoints passed live HTTP tests; manual interactive browser upload/preview/download verification should be performed after launching `start_securex.bat`.
4. **Optional Extensions Not Implemented**:
   - C2PA cryptographic signature verification (`c2pa-python` not installed; lightweight header check only).
   - Google Cloud Vision public-web image search (requires external API credentials & consent flow).
   - Screenshot OCR threat extraction (kept disabled honestly).
   - Full temporal 3D video deepfake modeling (video uses frame-based visual sampling + audio anti-spoofing).
