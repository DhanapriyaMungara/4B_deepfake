# SecureX — Privacy-First Cybersecurity & Agentic Multimodal Deepfake Detection (PS-CYBER-02)

SecureX preserves the original FastAPI + PostgreSQL + HTML/CSS/JS cybersecurity platform (authentication, URL/message/email threat analysis, Privacy Gate, anonymous Community Awareness) and extends it with real local CPU-compatible **image, audio, and frame-based video** deepfake detection and authenticity verification.

---

## Key Features

### Preserved Original SecureX Features
- **Authentication**: Register/login on first use, bcrypt password hashing, JWT Bearer auth, session & logout.
- **Privacy Gate (`backend/privacy_engine.py`)**: Detects & redacts emails, Indian phone numbers, OTPs, payment cards (fixed ordering before Aadhaar!), Aadhaar numbers, PANs, bank account numbers, UPI IDs (fixed trailing punctuation bug!), IP addresses, URL secret parameters, and license numbers.
- **Cyber Threat Analysis (`detector.py` + `nlp_engine.py`)**: Rule-based detector (clamped 0–100) fused with existing local joblib ML models (`securex_text_ml.joblib`, `securex_raw_url_ml.joblib`, `securex_url_ml.joblib`).
- **Anonymous Community Awareness**: Aggregated channel counts per threat family; never publishes raw user content or private media.
- **Existing Dashboard, History, Settings**: Preserved with original dark navy, cyan, and green visual identity.

### New PS-CYBER-02 Multimodal Modules (`backend/media_engine/`)
- **Image Deepfake Detection** (`image_agent.py`): Local CPU inference with `prithivMLmods/Deep-Fake-Detector-v2-Model` (Apache 2.0, ViT-base 224×224, ~327 MB). Full-image primary inference + informational YuNet ONNX face-crop check + real PyTorch input-gradient saliency overlay.
- **Audio Anti-Spoofing** (`audio_agent.py`): Local CPU inference with `mo-thecreator/Deepfake-audio-detection` (Apache 2.0, Wav2Vec2-base 16 kHz mono, ~361 MB). Sliding 4-second windows + FFmpeg MP3 decoding. **Does NOT claim speaker identity.**
- **Video Verification** (`video_agent.py`): OpenCV frame sampling + bundled FFmpeg audio extraction + real visual & audio detectors + basic stream duration/motion-energy consistency heuristic. **Explicitly labeled frame-based analysis.**
- **Media Quality Agent** (`quality_agent.py`): Resolution, sharpness (Laplacian variance), brightness/contrast, JPEG 8×8 blockiness estimate, YuNet ONNX face detection (`cv2.FaceDetectorYN`, OpenCV 5.1.0 compatible, ~227 KB MIT, Haar fallback on OpenCV 4.x), audio duration/clipping/silence/SNR proxy, and speech-suitability gate.
- **Provenance Agent** (`provenance_agent.py`): EXIF/PNG metadata inspection and honest C2PA/JUMBF marker check (uses `c2pa-python` if installed; otherwise reports header-only check).
- **Evidence & Report Agent** (`evidence_agent.py`): Preserves individual detector scores, flags contradictions, downgrades low-quality high scores to `Inconclusive`, distinguishes uncalibrated softmax scores from probabilities.
- **PDF Report Export** (`report_pdf.py`): Downloadable ReportLab PDF report per analysis (`GET /media/history/{id}/report.pdf`).
- **PostgreSQL Storage**: Safe additive migration (`migrate_db.py`) adding `media_analyses`, `detector_results`, `media_evidence`, `model_evaluations` while preserving existing `users`, `analyses`, and `awareness_patterns` data.

---

## Pretrained Models & Licenses

| Modality | Model ID | License | Approx Size | Task Scope |
| :--- | :--- | :--- | ---: | :--- |
| Image | `prithivMLmods/Deep-Fake-Detector-v2-Model` | Apache 2.0 | ~327 MB | Binary deepfake vs realism classification |
| Audio | `mo-thecreator/Deepfake-audio-detection` | Apache 2.0 | ~361 MB | Synthetic / spoofed vs real speech detection |
| Face Detector | OpenCV Zoo `face_detection_yunet_2023mar.onnx` | MIT | ~0.23 MB | OpenCV 5.x-compatible face detection (quality & informational crop only) |
| Image (optional) | `Organika/sdxl-detector` | Apache 2.0 | ~350 MB | SDXL / AI-generated image detection (`--include-sdxl`) |

> **Important Note on `id2label` (Verified 2026-12-22)**: Audio checkpoint uses `0='fake', 1='real'`. Upstream `prithivMLmods/Deep-Fake-Detector-v2-Model` declares `0='Realism', 1='Deepfake'` in `config.json`, but empirical validation on labelled real/fake images (`n=17`, Hemg + UniDataPro) proved the logits are swapped (`AUC 0.0278 → 0.9394` when corrected). SecureX applies an explicit, documented `id2label_override: {0: 'Deepfake', 1: 'Realism'}` in `backend/media_engine/config.py`.

---

## Windows Setup & Execution (CMD)

Use the **root virtual environment** (`C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake\venv`, Python 3.13.7, `bcrypt==4.0.1` compatible with `passlib 1.7.4`). Do **not** use `backend\venv` (it has `bcrypt==5.0.0` and lacks ML packages).

### 1. First-Time Setup (if not already done)
```bat
cd /d "C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake"
venv\Scripts\activate
cd backend
python migrate_db.py
python setup_models.py
```

### 2. One-Click Startup
Double-click or run:
```bat
start_securex.bat
```

### 3. Manual Startup (Two CMD Windows)
**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```bat
cd /d "C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake"
venv\Scripts\activate
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
- API Docs: `http://127.0.0.1:8000/docs`
- DB Test: `http://127.0.0.1:8000/database-test`
- Model Status: `http://127.0.0.1:8000/media/model-status`

**Terminal 2 — Existing Frontend (`http://127.0.0.1:5500`):**
```bat
cd /d "C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake\frontend"
"C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake\venv\Scripts\python.exe" -m http.server 5500 --bind 127.0.0.1
```
Open `http://127.0.0.1:5500` in your browser.

---

## Testing & Robustness Evaluation

```bat
cd /d "C:\Users\M.Dhanapriya\OneDrive\Desktop\4B_Deepfake\backend"
..\venv\Scripts\pytest.exe test_securex_suite.py -v
..\venv\Scripts\python.exe test_privacy.py
..\venv\Scripts\python.exe test_awareness.py
..\venv\Scripts\python.exe evaluate_models.py --mode image --dataset-dir path\to\eval_images --save-db
..\venv\Scripts\python.exe evaluate_models.py --mode audio --dataset-dir path\to\eval_audio --save-db
```

---

## Feature Verification Status (See `TEST_RESULTS.md`)
- **Implemented & Tested**: FastAPI + PostgreSQL 18 additive schema (existing user records preserved); bcrypt/JWT auth & multi-user media isolation; Privacy Gate (UPI/card fixes); URL/message/email detection (clamped 0–100 + local `.joblib`); anonymous Community Awareness; magic-byte/UUID upload security & cleanup; sequential Agentic Orchestrator; plain-English 3-part report (*What does this result mean? / Why did SecureX give this result? / What should you do next?*) with expandable Technical Details; separate Video Visual/Audio cards + disclosure; Audio Speaker Identity Notice & non-speech suitability gate; ReportLab PDF export; live Chrome CDP walkthrough (`11/11` checks passed, `0` page exceptions); `pytest test_securex_suite.py`: **`11 passed, 0 failed, 0 skipped`**.
- **Disjoint Evaluation Findings (Small-to-Moderate Subsets — NOT universal guarantees)**:
  - **Image (`Hemg test n=50`)**: full image `acc=0.920, auc=0.970, fpr=0.040, fnr=0.120` (after verified `id2label_override`); tight YuNet face crop raises real FPR to `0.280` (`auc=0.870`), so face crops are informational only. Blurred `r=1.5` drops recall to `0.720`. The `external_aigen` (`n=50`) subset proved confounded (`25/25` real `256×256` portraits vs `23/25` fake `32×32` non-face images) and cannot measure general AI-art accuracy.
  - **Audio (`garystafford test n=40`)**: `acc=0.675, prec=0.640, rec=0.800, fpr=0.450, auc=0.644, eer=0.325` (`44.1 kHz` real vs `16 kHz` fake source confound present). Fails under 20 dB noise (`rec=0.000`) and 8 kHz resampling (`fpr=0.900`). External **`UniDataPro UK (n=12)`** failed (`acc=0.333, auc=0.000`; codec & RMS confounds ruled out).
  - **Video (`n=16`: 6 Celeb-DF real, 6 Celeb-DF fake, 4 UniDataPro fake)**: YuNet ONNX fixed OpenCV 5.1.0 face detection (`0/48 → 187/188` frames), but the ViT full-frame model still missed all 6 Celeb-DF v2 face-swaps (`mean_vis acc=0.438, auc=0.817, rec=0.100`) and tight face cropping raised real-video FPR to `0.833` (`auc=0.250` on Celeb-DF v2).
- **Known Partial / Caveat**: Legacy `test_detector.py` reports **7/10** (3/10 rule-weight expectation mismatches preserved intentionally). Model scores are **uncalibrated model scores**, not statistically calibrated probabilities.
- **Deferred / Not Implemented**: Large-scale held-out probability calibration; dedicated face-swap/temporal 3D video model & neural lip-sync verifier; noise-robust multi-accent audio anti-spoofing model; clean content-matched general AI-art benchmark; `c2pa-python` cryptographic signature verification (header marker check only); Google Cloud Vision public-web image search; Screenshot OCR threat extraction.

## Known Limitations & Future Scope
1. **Calibration**: Current model outputs are uncalibrated softmax scores (measured uncalibrated ECE: `0.092–0.341` image, `0.233–0.701` audio), not statistically calibrated probabilities.
2. **Upstream Image Label Swap & Crop Sensitivity**: Verified override (`0=Deepfake, 1=Realism`) corrects `prithivMLmods/Deep-Fake-Detector-v2-Model`'s swapped `config.json`. Tight face cropping increases false positives (`FPR 0.04 → 0.28` on real portraits), so face crops are informational only.
3. **Audio Generalization & Noise**: `mo-thecreator/Deepfake-audio-detection` degraded sharply on speaker-disjoint test data (`auc=0.644`), collapsed under 20 dB noise (`rec=0.000`), spiked FPR under 8 kHz resampling (`0.900`), and failed on external `UniDataPro` UK voices (`auc=0.000`) even after ruling out codec and loudness confounds. Non-speech/short clips are gated to `Inconclusive`.
4. **Video Temporal & Face-Swap Modeling**: YuNet ONNX (`cv2.FaceDetectorYN`) resolves the OpenCV 5.1.0 missing-Haar bug, but frame-based ViT classification still misses Celeb-DF v2 face swaps and flags 5/6 real videos on tight crops. Dedicated face-swap/temporal modeling is required before claiming reliable video deepfake detection.
5. **C2PA Cryptographic Verification**: Uses lightweight JUMBF header scanning unless `c2pa-python` is installed.
6. **Optional Extensions (Not Enabled)**: Google Cloud Vision public-web image search and Screenshot OCR remain clearly disabled until credentials/OCR pipeline are properly configured.
