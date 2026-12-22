# SecureX Final Verification, Benchmark & Test Results (PS-CYBER-02)

Date: 2026-12-22
Environment: Windows 11 • Intel Core i5-1334U • 16,028 MB RAM • Intel Iris Xe (CPU-only, `torch==2.16.0+cpu`) • Python 3.13.7 (`.\venv`) • PostgreSQL 18 • Google Chrome (headless CDP)

---

## 1. Resolution of Earlier Test-Count Inconsistency
- Earlier output reported **`11 passed`** because `test_securex_suite.py` imported `from database import test_database_connection`, so pytest's `test_*` discovery executed that helper function directly as an 11th test (with a `PytestReturnNotNoneWarning`).
- Fixed by aliasing it as `from database import test_database_connection as check_db_connection`.
- Final pytest collection is **`10 items`**, all **`10 passed, 0 failed, 0 skipped`**.
- **Important**: The legacy standalone script `backend/test_detector.py` still fails **3/10** assertions against its legacy expected labels/thresholds (`7/10 passed, 3/10 failed`). Those 3 mismatches are reported openly below and were intentionally not masked because original `detector.py` rule weights were preserved.

---

## 2. Complete Executed Test Suite Results

| Test Suite / Command | Collected / Cases | Passed | Failed | Skipped | Status | Notes |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- |
| `..\venv\Scripts\pytest.exe test_securex_suite.py -v --tb=short` | 10 | 10 | 0 | 0 | **PASS** | 21.63s; 1 deprecation warning from `anyio` plugin. Covers root/DB health, Privacy Gate, detector 0–100 clamping, `ask_ollama()` compat, magic-byte file security & cleanup, missing-model unavailable handling, `/media/model-status`, auth enforcement, PDF export, end-to-end image & non-speech audio gate, and multi-user record ownership isolation. |
| `..\venv\Scripts\python.exe test_privacy.py` | 6 | 6 | 0 | 0 | **PASS** | Fixed `UPI_PATTERN` trailing dot bug, `CARD_PATTERN` before Aadhaar order, and added `detection_count`. |
| `..\venv\Scripts\python.exe test_awareness.py` | 5 | 5 | 0 | 0 | **PASS** | Channel aggregation rules verified; non-critical events ignored. |
| `..\venv\Scripts\python.exe test_detector.py` | 10 | 7 | 3 | 0 | **PARTIAL (7/10)** | Mismatches: `Account verification` (100/CRITICAL vs MEDIUM), `Crypto scam` (46/MEDIUM vs HIGH/CRITICAL), `Friend money request` (60/HIGH, `Social Engineering Scam` vs `Social Engineering`). Score clamping to 0–100 works. |
| `..\venv\Scripts\python.exe test_nlp.py` | 5 | 5 | 0 | 0 | **PASS** | Legacy `ask_ollama()` completes locally without Ollama (`detector_only` for `input_type="text"`). |
| `node --check frontend\script.js; node --check frontend\media.js` | 2 | 2 | 0 | 0 | **PASS** | Clean JS syntax. |

---

## 3. Non-Speech Audio Quality & Speech-Suitability Gate Verification

Added spectral/temporal suitability checks in `backend/media_engine/quality_agent.py` (top-3 bin energy ratio, spectral flatness, RMS modulation CV, ZCR std, 100–4000 Hz speech-band energy ratio, spectral bandwidth, duration >= 1.0s, silence/quiet gate) and enforced them in `backend/media_engine/evidence_agent.py` for both standalone audio and video audio tracks.

| Probe Recording | `speech_suitable` | Raw Uncalibrated Model Score | Final Category | Result |
| :--- | :--- | ---: | :--- | :--- |
| `sine_tone_3s.wav` | `False` | `1.000` (withheld) | **Inconclusive** | **PASS** — no longer misclassified as voice cloning |
| `white_noise_3s.wav` | `False` | `0.0001` (withheld) | **Inconclusive** | **PASS** |
| `silence_3s.wav` | `False` | `0.000` (withheld) | **Inconclusive** | **PASS** |
| `short_0.5s.wav` | `False` | `0.000` (withheld) | **Inconclusive** | **PASS** |
| 12 real/fake speech WAVs (`garystafford/deepfake-audio-detection`) | `True` (12/12) | 0.000–1.000 | Scored normally | **PASS** — zero false rejections of real speech |

---

## 4. Labelled Real/Fake Model Benchmark Results (Small Public Subsets)

> **Statistical Caveat**: These subsets are small (`n=12` images, `n=17` cross-dataset images, `n=12` audio clips, `n=6` videos) and are **NOT** large-scale statistically definitive benchmarks. Scores are uncalibrated softmax outputs evaluated at threshold `0.50`.

### 4a. Critical Finding & Fix — Image Model Inverted `config.json` Labels
- Upstream `prithivMLmods/Deep-Fake-Detector-v2-Model` declares `id2label = {0: 'Realism', 1: 'Deepfake'}`.
- On `Hemg/deepfake-and-real-images` (`n=12`: 6 real, 6 fake), raw upstream labels produced **accuracy `0.083`, ROC-AUC `0.0278`, FPR `1.000`**.
- Visual inspection of `hemg_0_fake.png`, `hemg_150001_real.png`, and `unidata_real_imgs/3.jpg` confirmed the checkpoint logits are inverted.
- Applying verified `id2label_override = {0: 'Deepfake', 1: 'Realism'}` in `backend/media_engine/config.py` + `image_agent.py` raised cross-dataset accuracy (`n=17`: 11 real + 6 fake across Hemg + UniDataPro) to **`0.8824` (ROC-AUC `0.9394`)**.

### 4b. Image Robustness Benchmark (`Hemg/deepfake-and-real-images`, `n=12`: 6 real, 6 fake, after override)
| Condition | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | EER | Avg Time (ms) | Confusion (TN/FP/FN/TP) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `original` | 0.9167 | 1.0000 | 0.8333 | 0.9091 | 0.0000 | 0.1667 | 0.9722 | 0.1667 | 2,756 (incl. cold load) | 6 / 0 / 1 / 5 |
| `jpeg_q40` | 0.9167 | 1.0000 | 0.8333 | 0.9091 | 0.0000 | 0.1667 | 0.9722 | 0.1667 | 322 | 6 / 0 / 1 / 5 |
| `resized_160` | 0.9167 | 1.0000 | 0.8333 | 0.9091 | 0.0000 | 0.1667 | 0.9444 | 0.0833 | 296 | 6 / 0 / 1 / 5 |
| `blurred` (r=1.5) | 0.6667 | 1.0000 | 0.3333 | 0.5000 | 0.0000 | 0.6667 | 0.9444 | 0.0833 | 326 | 6 / 0 / 4 / 2 |
| `center_crop_75` | 0.9167 | 0.8571 | 1.0000 | 0.9231 | 0.1667 | 0.0000 | 1.0000 | 0.0000 | 298 | 5 / 1 / 0 / 6 |

### 4c. Audio Robustness Benchmark (`garystafford/deepfake-audio-detection`, CC-BY-4.0, `n=12`: 6 real, 6 fake)
| Condition | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | EER | Avg Time (ms) | Confusion (TN/FP/FN/TP) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `original` | 0.7500 | 0.8000 | 0.6667 | 0.7273 | 0.1667 | 0.3333 | 0.8333 | 0.3333 | 3,946 (incl. cold load) | 5 / 1 / 2 / 4 |
| `gaussian_noise_20db` | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.5000 | 0.5000 | 566 | 6 / 0 / 6 / 0 |
| `low_volume` | 0.7500 | 0.8000 | 0.6667 | 0.7273 | 0.1667 | 0.3333 | 0.8333 | 0.3333 | 602 | 5 / 1 / 2 / 4 |
| `resampled_8khz` | 0.7500 | 0.6667 | 1.0000 | 0.8000 | 0.5000 | 0.0000 | 0.9583 | 0.1667 | 618 | 3 / 3 / 0 / 6 |

**Key Audio Limitation**: Additive Gaussian noise (`20 dB`) caused complete recall collapse (`0.000`). Narrowband 8 kHz resampling raised false positives on real clips (`FPR = 0.500`).

### 4d. Video Frame-Based Evaluation (`n=6`: 2 real Celeb-DF v2, 2 fake Celeb-DF v2, 2 fake UniDataPro)
| File | True Label | Has Audio | Visual Mean Score | Audio Score | Final Category | Time (ms) |
| :--- | :--- | :--- | ---: | ---: | :--- | ---: |
| `id0_0000.mp4` | real | False | 0.1755 | `null` | No strong manipulation indicators detected | 7,093 |
| `id0_0001.mp4` | real | False | 0.1525 | `null` | No strong manipulation indicators detected | 4,513 |
| `id0_id16_0000.mp4` | fake | False | 0.1765 | `null` | No strong manipulation indicators detected (**missed**) | 4,500 |
| `id0_id16_0001.mp4` | fake | False | 0.1472 | `null` | No strong manipulation indicators detected (**missed**) | 5,198 |
| `unidata_3.mp4` | fake | True | 0.1911 | 0.0013 (withheld: non-speech) | Inconclusive | 6,911 |
| `unidata_4.mp4` | fake | True | 0.5850 (max `0.8702`, 4/10 > 0.65) | 1.0000 (withheld: non-speech) | Inconclusive | 6,497 |

**Key Video Limitation**: The frame-based ViT detector **missed both Celeb-DF v2 face-swap videos** (`0.1765`, `0.1472`), showing a general image deepfake model is **not** a reliable standalone detector for high-realism video face-swaps without dedicated face-swap/temporal modeling. On `unidata_4.mp4`, the system correctly withheld the non-speech audio score (`1.0`) and flagged 4 high-scoring visual frames (`max 0.8702`) as a contradiction.

---

## 5. Live Google Chrome CDP Browser Walkthrough (`:5500` + `:8000`)

All **14/14** interactive browser steps passed with **0 page exceptions** and **0 unexpected failed requests** (only intentional `401 /auth/login`, intentional `400` spoofed-image rejection, and benign `404 /favicon.ico`):
1. Login screen renders cleanly.
2. Invalid password shows error message `"Incorrect password."` (HTTP 401).
3. Authenticated Home dashboard & awareness badge load (`awarenessCount=4`).
4. URL risk analysis (`http://sbi-secure-kyc-update.example.com/verify`) → `CRITICAL / 100%`.
5. Message risk analysis + Privacy Gate (`OTP 483921`, `victim@example.com` redacted) → `MEDIUM / 54%`.
6. Email risk analysis (`https://bit.ly/reset-now`) → `HIGH / 74%`.
7. Media Authenticity model-status bar: `● Image ViT: Ready (CPU)`, `● Audio Wav2Vec2: Ready (CPU)`, `● Video + FFmpeg: Ready (Frame-Based)`, `○ C2PA Header Check Only`, `PyTorch 2.16.0+cpu (CPU)`.
8. Image upload (`hemg_0_fake.png`) → `Potentially manipulated`, score `0.901 / 1.000`, gradient saliency heatmap rendered, 4 agents executed.
9. Audio upload (`el_0001_c_part_002.wav`) → `Potentially manipulated`, score `1.000 / 1.000`, 4 agents executed.
10. Video upload (`unidata_4.mp4`) → `Inconclusive`, score `0.585 / 1.000`, gradient saliency heatmap rendered, 4 agents executed.
11. Media history list rendered `3` PostgreSQL records.
12. Browser PDF report download (`GET /media/history/{id}/report.pdf`) → HTTP `200`, `application/pdf`, `5,303 bytes`, valid `%PDF`.
13. Invalid/spoofed file upload toast: `"File content does not match a valid image format (detected: unknown)."`.
14. Community Awareness page rendered `4` PostgreSQL cards.

After cleanup of walkthrough probe rows, original PostgreSQL records were verified intact: **`users=2, analyses=70, awareness_patterns=4, media_analyses=0`**.

---

## 6. CPU & RAM Usage on Target Laptop (16 GB RAM, Intel i5-1334U, CPU-only)
Measured directly on the live `uvicorn` worker process (`PID 7508`) and Python `tracemalloc`:
- **Idle backend (before AI models loaded)**: **268.8 MB** working set (`CPU_IDLE_S = 5.69 s`)
- **Loaded backend (ViT + Wav2Vec2 loaded, after Image + Audio + Video inference)**: **1,367.1 MB** working set, **1,695.2 MB peak working set** (`CPU_TOTAL_S = 53.39 s` cumulative across startup + all 3 inferences)
- **System RAM snapshot**: `16,028 MB` total, `3,487 MB` free
- **Component allocation peaks (`tracemalloc`)**: Image ViT load ~`494.7 MB`; Audio Wav2Vec2 load ~`550.2 MB`
- **Model disk cache**: `688.1 MB` total (`327.3 MB` ViT + `360.8 MB` Wav2Vec2)
- **Warm single-item latency**: Image ~`300 ms`, Audio ~`570–620 ms`, Video ~`4.5–7.1 s` (6–12 sampled frames + optional FFmpeg audio extraction)
- **Stability note**: Sequential `_INFERENCE_LOCK` keeps peak RAM well under `1.7 GB` (~10.6% of system RAM) and prevents concurrent CPU/RAM spikes.

---

## 7. Honest Feature Status Matrix

| Category | Features |
| :--- | :--- |
| **Implemented & Successfully Tested** | FastAPI + PostgreSQL 18 integration (additive migration preserving existing rows); bcrypt/JWT auth & multi-user record ownership isolation; Privacy Gate (`privacy_engine.py` with UPI/card fixes); URL/message/email threat analysis (`detector.py` clamped 0–100 + local `.joblib` models); anonymous Community Awareness; magic-byte/size/UUID upload security & guaranteed temp-file deletion; Agentic sequential orchestrator; Image ViT inference with verified `id2label_override` & real gradient saliency overlay; Audio Wav2Vec2 inference with speech-suitability gate; Frame-based Video pipeline + bundled FFmpeg audio extraction; ReportLab PDF export; Media Authenticity web UI verified in real Chrome. |
| **Benchmark-Validated (Small Subsets Only)** | Image ViT on `n=12` Hemg (`acc=0.917, auc=0.972`) + `n=17` cross-dataset (`acc=0.882, auc=0.939`); Audio Wav2Vec2 on `n=12` CC-BY-4.0 speech (`acc=0.750, auc=0.833`, degrades under 20 dB noise); Video frame-based check on `n=6` MP4s (misses Celeb-DF v2 face-swaps). |
| **Known Partial / Caveat** | Legacy `test_detector.py` is **7/10** (3/10 rule-weight expectation mismatches preserved intentionally). Scores are **uncalibrated softmax outputs**, not statistically calibrated probabilities. |
| **Deferred / Not Implemented** | Large-scale held-out calibration & benchmarking; dedicated Celeb-DF/temporal 3D video face-swap model & neural lip-sync detector; `c2pa-python` cryptographic signature verification (header marker check only); Google Cloud Vision public-web image search; Screenshot OCR threat extraction. |
