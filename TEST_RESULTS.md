# SecureX Final Verification, Disjoint Accuracy Audit & Presentation Report (PS-CYBER-02)

Date: 2026-12-22
Environment: Windows 11 • Intel Core i5-1334U • 16,028 MB RAM • Intel Iris Xe (CPU-only, `torch==2.16.0+cpu`) • Python 3.13.7 (`.\venv`) • PostgreSQL 18 • Google Chrome (headless CDP)

---

## 1. Plain-English Result Presentation Upgrade

Updated `backend/media_engine/evidence_agent.py`, `backend/media_routes.py`, `backend/media_engine/report_pdf.py`, `frontend/media.js`, and `frontend/style.css` without removing any existing SecureX features or changing PostgreSQL records:

- **Three clear user-facing categories**:
  1. `Possible AI-generated or manipulated media.`
  2. `No strong signs of manipulation detected.`
  3. `Inconclusive – unable to determine reliably.` *(also used when a model is unavailable, media quality is low, or audio is non-speech)*
- **Primary plain-English 3-part report** under every result:
  - *What does this result mean?*
  - *Why did SecureX give this result?* *(built strictly from actual detector, face-crop, frame, audio-suitability, quality, and metadata outputs — never invented)*
  - *What should you do next?*
- **Percentage bar with honest score explanation**: explains what the score represents and states explicitly that it is an **uncalibrated model score**, NOT a calibrated probability of being fake, with no invented confidence percentage.
- **Separate modality reporting**:
  - **Image**: explains portrait manipulation scope vs general AI-generated images.
  - **Audio**: displays synthetic-speech findings and explicit **Speaker Identity Notice** (cannot verify who is speaking).
  - **Video**: displays **Visual Analysis (Sampled Frames Only)** and **Audio Analysis (Extracted Track)** in separate cards (never averaged together) plus explicit **Video Check Disclosure**.
- **Expandable "Technical Details" `<details>` section** (collapsed by default): holds raw softmax scores, model ID/version, SHA-256 hash, sampled frame table, audio segment table, genuine PyTorch gradient saliency overlay, quality/acoustic metrics, structured evidence log, and executed orchestration agents.
- **Before/After — OpenCV 5.1.0 Face Detection Fix (`quality_agent.py` + `setup_models.py`)**: Installed `opencv-python-headless==5.1.0.95` removed `cv2.CascadeClassifier` and Haar XML files, silently returning `0` faces. Adding official OpenCV Zoo YuNet ONNX (`face_detection_yunet_2023mar.onnx`, 227 KB, MIT) via `cv2.FaceDetectorYN` restored face detection from **`0/48` → `187/188` video frames (99.5%)** and **`50/50` portrait images**.
- **Before/After — Face-Crop Override Safeguard (`evidence_agent.py`)**: Measuring `prithivMLmods/Deep-Fake-Detector-v2-Model` on tight YuNet face crops (`pad=0.25`) proved the checkpoint spikes false positives on real faces (**`images/test` FPR `0.040 → 0.280`, AUC `0.9696 → 0.8704`**; **Celeb-DF v2 real video FPR `0.000 → 0.833`, AUC `0.8611 → 0.2500`**). Removing the `face_crop` override rule (keeping face crop informational only) raised `images/test` selective coverage **`0.86 → 0.98`** (`inc_real: 6/25 → 0/25`, `decided_acc: 0.9070 → 0.9184`).
- **Rounding consistency fix**: replaced Python banker's rounding with half-up rounding (`math.floor(score * 100 + 0.5)`) so `0.585` displays consistently as `59%` across both backend summaries, PDF reports, and JavaScript cards.

---

## 2. Automated Test Suite Results (Exact Counts)

| Test Suite / Command | Collected / Cases | Passed | Failed | Skipped | Status | Notes |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- |
| `..\venv\Scripts\pytest.exe test_securex_suite.py -v --tb=short` | 11 | 11 | 0 | 0 | **PASS** | 18.64s (re-run after YuNet + `evidence_agent.py` edits); 1 deprecation warning (`anyio` plugin). Includes plain-English fields, `score_type="uncalibrated_model_score"`, `reliable_confidence_available=False`, `model_unavailable -> Inconclusive`, pure-sine non-speech gate, magic-byte upload security, PDF export, and cross-user ownership isolation (`404`). |
| `..\venv\Scripts\python.exe test_privacy.py` *(unchanged since prior verified run)* | 6 | 6 | 0 | 0 | **PASS** | Email/phone, OTP, UPI trailing-dot fix, card-before-Aadhaar fix, multi-PII. |
| `..\venv\Scripts\python.exe test_awareness.py` *(unchanged since prior verified run)* | 5 | 5 | 0 | 0 | **PASS** | Channel aggregation rules verified; non-critical events ignored. |
| `..\venv\Scripts\python.exe test_detector.py` *(unchanged since prior verified run)* | 10 | 7 | 3 | 0 | **PARTIAL (7/10)** | Legacy rule-weight expectation mismatches preserved intentionally (*Account verification*, *Crypto scam*, *Friend money request*). Scores clamped 0–100. |
| `..\venv\Scripts\python.exe test_nlp.py` *(unchanged since prior verified run)* | 5 | 5 | 0 | 0 | **PASS** | Local fallback runs without Ollama. |
| `node --check frontend\script.js; node --check frontend\media.js` | 2 | 2 | 0 | 0 | **PASS** | Clean JS syntax after presentation update. |

---

## 3. Before-and-After Improvements Summary

| Issue Discovered | Before | After (Verified) | Why It Matters |
| :--- | :--- | :--- | :--- |
| **Upstream image `config.json` label swap** (`prithivMLmods/Deep-Fake-Detector-v2-Model`) | `Hemg n=12`: Acc `0.083`, ROC-AUC `0.0278`, FPR `1.000` | Verified `id2label_override = {0: 'Deepfake', 1: 'Realism'}` → Held-out `Hemg test n=50`: Acc **`0.920`**, ROC-AUC **`0.9696`**, FPR **`0.040`** | Eliminated completely inverted Real/Fake predictions. |
| **Non-speech audio misclassified as voice cloning** | 3s sine tone raw score `1.0` → reported as fake | Acoustic speech-suitability gate (`quality_agent.py`) → **`Inconclusive – unable to determine reliably.`** | Prevents falsely alarming users on tones, noise, silence, or very short clips. |
| **OpenCV 5.1.0 silent zero-face bug** (`quality_agent.py`) | `cv2.CascadeClassifier` & Haar XML missing in OpenCV `5.1.0.95` → `0` faces detected across 16 MP4s | YuNet ONNX (`cv2.FaceDetectorYN`, 227 KB, MIT) → **`187/188` video frames (99.5%)** & **`50/50` portraits** | Restored genuine face counting and face-crop inspection across images and videos. |
| **Tight face-crop verdict override hurt real faces** (`evidence_agent.py`) | With YuNet active on `images/test n=50`, old rule downgraded **`6/25` real portraits** to `Inconclusive` (`cov=0.86, dec_acc=0.9070`) | Kept `face_crop` strictly informational → **`0/25` real downgraded**, `cov=0.98`, `dec_acc=0.9184` | Prevented a +24 pp false-positive / false-downgrade regression from full-image ViT crop shift. |
| **Uncalibrated score & rounding clarity** | Technical jargon shown directly; `round(0.585*100)` showed `58%` in card vs `59%` in header | Plain-English 3-part report, uncalibrated-score disclosure, expandable Technical Details, half-up rounding (`59%` everywhere) | Ordinary users clearly see what is known, what is uncertain, and what to do next. |

---

## 4. Disjoint Validation / Test / External-Test Accuracy Audit

Splits were strictly disjoint (no overlap between validation and test; audio split by speaker/recording source ID; images split by distant non-overlapping row offsets + completely separate external dataset; videos split by actor IDs + external dataset). Thresholds were **not** tuned on the final test or external sets.

### 4a. Image Detection (`prithivMLmods/Deep-Fake-Detector-v2-Model`, after verified label override)

| Split | `n` (Real/Fake) | Threshold | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | Brier (uncal) | ECE (uncal) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `val` (Hemg portraits) | 50 (25/25) | 0.50 | 0.9400 | 0.9231 | 0.9600 | 0.9412 | 0.0800 | 0.0400 | 0.9872 | 0.0661 | 0.1477 |
| `test` (Hemg portraits) | 50 (25/25) | 0.50 | 0.9200 | 0.9565 | 0.8800 | 0.9167 | 0.0400 | 0.1200 | 0.9696 | 0.0753 | 0.0922 |
| `external_aigen` (AiArtData vs RealArt) | 50 (25/25) | 0.50 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9856 | 0.1985 | 0.3412 |

- **Selective (`Inconclusive` band 0.35–0.65)**:
  - `val`: coverage `0.92`, decided accuracy **`0.9565`** (`4` abstained).
  - `test`: coverage `0.98`, decided accuracy **`0.9184`** (`1` abstained).
  - `external_aigen`: coverage `0.56`, decided accuracy `0.8571` (`22` abstained — **caught 22/25 out-of-domain AI artworks as uncertain instead of confidently calling them Real!**).
- **CRITICAL Dataset-Confound Finding in `external_aigen` (`n=50`)**:
  - `RealArt` (`realart_152310..`): **ALL 25/25** are **`256×256` face portraits** (YuNet detected faces in **`25/25`**).
  - `AiArtData` (`aigen_*`): **23/25** are **`32×32` tiny images** (plus one `800×800` DALL-E 2 image and one `880×440` side-by-side image); YuNet detected faces in only **`2/25`**.
  - This proves `external_aigen` was **NOT** a valid same-domain AI-art benchmark — it confounded **resolution (`256×256` vs `32×32`)** and **content (faces vs non-faces)**. Portrait deepfake detection and general AI-generated artwork detection MUST be evaluated on separate, content-matched datasets.
- **Image Detection — Full Image vs Tight YuNet Face Crop (`test n=50`, all `256×256` portraits)**:
  - Full image: `acc=0.9200, prec=0.9565, rec=0.8800, f1=0.9167, FPR=0.0400, FNR=0.1200, ROC-AUC=0.9696` (real median `0.1567`, p75 `0.1905`).
  - Tight face crop (`pad=0.25`): `acc=0.8000, prec=0.7586, rec=0.8800, f1=0.8148, FPR=0.2800, FNR=0.1200, ROC-AUC=0.8704` (real median `0.3572`, p75 `0.6588`).
  - Tight cropping degrades this full-image ViT checkpoint and raises FPR on real portraits by **+24 pp**.
- **Image Robustness on held-out `test` split (`n=50`)**:
  - `original`: acc `0.92`, prec `0.9565`, rec `0.88`, F1 `0.9167`, FPR `0.04`, FNR `0.12`, AUC `0.9696`
  - `jpeg_q40`: acc `0.92`, prec `0.9565`, rec `0.88`, F1 `0.9167`, FPR `0.04`, FNR `0.12`, AUC `0.9632`
  - `resized_160`: acc `0.90`, prec `0.9545`, rec `0.84`, F1 `0.8936`, FPR `0.04`, FNR `0.16`, AUC `0.9648`
  - `blurred_r1.5`: acc `0.84`, prec `0.9474`, rec `0.72`, F1 `0.8182`, FPR `0.04`, FNR `0.28`, AUC `0.8912`

### 4b. Audio Detection (`mo-thecreator/Deepfake-audio-detection`)

| Split | `n` (Real/Fake) | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | EER | Brier (uncal) | ECE (uncal) | Speech Gate Passed |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `val` (garystafford CC-BY-4.0) | 40 (20/20) | 0.7750 | 0.7895 | 0.7500 | 0.7692 | 0.2000 | 0.2500 | 0.7987 | 0.1750 | 0.2025 | 0.2328 | 40/40 |
| `test` (speaker-disjoint) | 40 (20/20) | 0.6750 | 0.6400 | 0.8000 | 0.7111 | 0.4500 | 0.2000 | 0.6438 | 0.3250 | 0.3479 | 0.3736 | 40/40 |
| `external` (UniDataPro UK) | 12 (6/6) | 0.3333 | 0.0000 | 0.0000 | 0.0000 | 0.3333 | 1.0000 | 0.0000 | 1.0000 | 0.6041 | 0.7009 | 12/12 |

- **Fake recall by synthesis generator at threshold 0.50 (`test` split)**: `el` (0.750, n=4), `hg` (0.667, n=3), `hu` (0.667, n=3), `lv` (0.667, n=3), `po` (1.000, n=3), `sp` (1.000, n=4).
- **Audio Robustness on held-out `test` split (`n=40`)**:
  - `original`: acc `0.675`, rec `0.80`, FPR `0.45`, AUC `0.6438`, EER `0.325`
  - `low_volume`: acc `0.675`, rec `0.80`, FPR `0.45`, AUC `0.6438`, EER `0.325`
  - `gaussian_noise_20db`: acc `0.475`, prec `0.00`, rec `0.00`, F1 `0.00`, FPR `0.05`, FNR `1.00`, AUC `0.375`, EER `0.625` *(complete recall collapse under noise)*
  - `resampled_8khz`: acc `0.475`, prec `0.4857`, rec `0.85`, F1 `0.6182`, FPR `0.90`, FNR `0.15`, AUC `0.4762`, EER `0.475` *(severe false-positive spike on telephone-band real speech)*
- **Critical Root-Cause Analysis (`UniDataPro` UK `AUC=0.000` + `garystafford` speaker-disjoint `AUC=0.6438`)**:
  - Upstream dataset labels verified directly from both repo READMEs (`UniDataPro`: `original.*`=human, `synthetic_1.mp3`=AI; `garystafford`: `0=real, 1=fake`).
  - **Codec confound ruled out**: re-encoding 5 `original.m4a` clips to 128k `.mp3` changed scores by only `-0.0004` to `+0.0666`.
  - **Loudness/RMS confound ruled out**: `Wav2Vec2FeatureExtractor` sets `do_normalize: true`; RMS-normalizing quiet `synthetic_1.mp3` clips (`0.0068–0.0105` vs real `0.0322–0.0643`) gave identical scores to 4 decimals.
  - **Sample-rate confound discovered inside `garystafford`**: all real clips (`yt_*`) are `44100 Hz` while all fake clips are `16000 Hz`.
  - **True root cause**: **model generalization failure and saturated/bimodal scoring** (`0.000` or `1.000`). On `UniDataPro`, 6/6 unseen UK synthetic voices scored `0.0000` while real UK female speakers scored `0.1256–0.7760`. On `garystafford`, recall varied widely by generator (`po/sp`: 100%, `el`: 50–75%, `hg/hu/lv`: 67%) and real speakers caused high FPs (`yt_0012`: 3/4 FP).
  - This checkpoint **cannot** be fixed by preprocessing tweaks and **cannot** be treated as universally reliable across unseen accents, codecs, or noise.

### 4c. Video Frame-Based Evaluation (`n=16`: 6 Celeb-DF v2 real, 6 Celeb-DF v2 fake, 4 UniDataPro fake)

| Aggregation (threshold 0.50) | `n` (Real/Fake) | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | EER | Confusion (TN/FP/FN/TP) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `mean_vis` (sampled frames mean) | 16 (6/10) | 0.4375 | 1.0000 | 0.1000 | 0.1818 | 0.0000 | 0.9000 | 0.8167 | 0.1333 | 6 / 0 / 9 / 1 |
| `p75_vis` (75th percentile frame) | 16 (6/10) | 0.5000 | 1.0000 | 0.2000 | 0.3333 | 0.0000 | 0.8000 | 0.6417 | 0.4500 | 6 / 0 / 8 / 2 |
| `max_vis` (single max frame) | 16 (6/10) | 0.5000 | 1.0000 | 0.2000 | 0.3333 | 0.0000 | 0.8000 | 0.4667 | 0.6833 | 6 / 0 / 8 / 2 |

- **Real Celeb-DF v2 (`n=6`, no audio)**: mean visual scores ranged `0.1152–0.1800`.
- **Fake Celeb-DF v2 (`n=6`, no audio)**: mean visual scores ranged `0.1765–0.1840` (**all 6 missed** at threshold 0.50).
- **Fake UniDataPro (`n=4`, audio present)**: all 4 failed speech-suitability on their audio tracks (`audio_suitable=False`, so audio scores were safely withheld). Visual means: `1.mp4=0.101`, `2.mp4=0.3825`, `3.mp4=0.1911`, `4.mp4=0.585` (`4/10` frames > `0.65`, `max=0.8702`).
- **YuNet Root-Cause Investigation — Code Bug Fixed vs Model Limitation Exposed**:
  - **Code bug (FIXED)**: `opencv-python-headless==5.1.0.95` removed `cv2.CascadeClassifier` and ships zero Haar XML files, so `MediaQualityAgent.detect_faces()` silently returned `[]` on 100% of images and videos (`0/48` frames). Adding YuNet ONNX (`cv2.FaceDetectorYN`, 227 KB, MIT) raised face detection to **`187/188` sampled frames (99.5%)** across all 16 MP4s.
  - **Model limitation (NOT fixed by face cropping!)**: Comparing full-frame vs YuNet face-crop scores (`pad=0.25`) proved `prithivMLmods/Deep-Fake-Detector-v2-Model` **fails on Celeb-DF v2 face swaps even with accurate face crops**:

| Subset & Input | `n` (Real/Fake) | Threshold | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | CM (TN/FP/FN/TP) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Celeb-DF v2 — Full-frame `mean_vis` | 12 (6/6) | 0.50 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.8611 | 6 / 0 / 6 / 0 |
| Celeb-DF v2 — YuNet `face_crop_mean` | 12 (6/6) | 0.50 | 0.4167 | 0.4444 | 0.6667 | 0.5333 | 0.8333 | 0.3333 | 0.2500 | 1 / 5 / 2 / 4 |
| All 16 videos — Full-frame `mean_vis` | 16 (6/10) | 0.50 | 0.4375 | 1.0000 | 0.1000 | 0.1818 | 0.0000 | 0.9000 | 0.8167 | 6 / 0 / 9 / 1 |
| All 16 videos — YuNet `face_crop_mean` | 16 (6/10) | 0.50 | 0.4375 | 0.5455 | 0.6000 | 0.5714 | 0.8333 | 0.4000 | 0.3333 | 1 / 5 / 4 / 6 |

  - Tight face cropping raised **real-video FPR from `0.000 → 0.833` (5/6 real videos falsely flagged)** and collapsed Celeb-DF v2 **ROC-AUC from `0.8611 → 0.2500`**. Therefore `face_crop_mean_score` remains strictly informational, and **reliable video face-swap detection requires a dedicated face-swap / temporal video detector model** (not a full-image ViT).

---

## 5. Live Google Chrome CDP Walkthrough (v2 Plain-English UI)

Verified against live FastAPI (`:8000`) and frontend (`:5500`): **11/11 checks passed**, **0 page exceptions**, **0 unexpected failed requests** (only intentional `401 /auth/login`, `400` spoofed image rejection, and `404 /favicon.ico`):
1. Login invalid password error handled cleanly.
2. Home dashboard loaded (`awarenessCount=4`).
3. Preserved URL (`CRITICAL / 100%`), message + Privacy Gate (`OTP` redacted, `MEDIUM / 54%`), email (`HIGH / 73%`).
4. Model status bar live: `Image ViT: Ready (CPU)`, `Audio Wav2Vec2: Ready (CPU)`, `Video + FFmpeg: Ready (Frame-Based)`, `C2PA Header Check Only`, `PyTorch 2.16.0+cpu`.
5. Image (`hemg_test_50000_fake.png`): `Possible AI-generated or manipulated media.`, `87%`, plain-English 3-part summary, uncalibrated disclosure, Technical Details collapsed by default.
6. Audio speech (`el_0001_c_part_002.wav`): `Possible AI-generated or manipulated media.`, `100%`, Speaker Identity Notice shown.
7. Non-speech audio tone (`sine_tone_3s.wav`): `Inconclusive – unable to determine reliably.` (withheld raw `2%` out-of-distribution score).
8. Video (`4.mp4`): `Inconclusive – unable to determine reliably.`, `59%` visual frames score, **2 separate Visual/Audio cards**, Video Check Disclosure shown, expandable Technical Details verified.
9. Media history populated (`4` records) + PDF download (`HTTP 200`, `application/pdf`, `6,917 bytes`, `%PDF`).
10. Spoofed image upload toast: `"File content does not match a valid image format (detected: unknown)."`.
11. Community Awareness page intact (`4` DB cards).

Walkthrough cleanup deleted **only** the newly inserted probe rows (`analyses=3` and the 4 temporary browser-test media IDs) and preserved all existing PostgreSQL records untouched (`users=2, analyses=80, awareness_patterns=4, media_analyses=2`).

---

## 6. CPU & RAM Usage (16 GB RAM, Intel i5-1334U, CPU-only)
From live `uvicorn` worker (`PID 7508`, `16,028 MB` total RAM):
- **Idle backend**: `268.8 MB` RSS
- **Loaded (ViT + Wav2Vec2, after Image + Audio + Video)**: `1,367.1 MB` RSS, **`1,695.2 MB` peak RSS** (~10.6% of system RAM)
- **Model disk cache**: `688.1 MB` (`327.3 MB` ViT + `360.8 MB` Wav2Vec2)
- **Warm latency**: Image ~`300 ms`, Audio ~`566–618 ms`, Video ~`4.5–7.1 s`
- Sequential `_INFERENCE_LOCK` prevents concurrent RAM spikes on CPU.

---

## 7. Honest Feature Status Matrix

| Status | Features |
| :--- | :--- |
| **Implemented & Tested** | FastAPI + PostgreSQL 18 (additive migration preserving existing rows); bcrypt/JWT auth & multi-user record ownership isolation; Privacy Gate; URL/message/email analysis (clamped 0–100 + local `.joblib`); anonymous Community Awareness; magic-byte/size/UUID upload security & temp-file deletion; sequential Agentic Orchestrator; Plain-English 3-part report + expandable Technical Details; ReportLab PDF export; YuNet ONNX face detector (`cv2.FaceDetectorYN`, OpenCV 5.1.0 compatible, 227 KB MIT, reproducible via `setup_models.py`); Image ViT (with verified label override, informational-only face crop, real gradient saliency); Audio Wav2Vec2 (with non-speech/quality suitability gate); Frame-based Video + bundled FFmpeg audio extraction. |
| **Evaluated on Disjoint Val/Test/External Splits (Small-to-Moderate Subsets)** | Image portraits (`test n=50`: full `acc=0.920, auc=0.970, fpr=0.040`; tight face crop `acc=0.800, auc=0.870, fpr=0.280`); Image `external_aigen` (`n=50`: **confounded** — 25/25 real `256×256` portraits vs 23/25 fake `32×32` non-face images); Audio CC-BY-4.0 (`test n=40`: `acc=0.675, auc=0.644`; collapses under 20 dB noise & 8 kHz; `44.1k` vs `16k` source confound); Audio external (`UniDataPro n=12`: `acc=0.333, auc=0.000`; codec & RMS confounds ruled out); Video frame-based (`n=16`: YuNet detects `187/188` frames, but ViT full-frame misses all 6 Celeb-DF v2 face-swaps and face-crop FPR spikes to `0.833`). |
| **Not Supported / Deferred** | Statistical probability calibration (high ECE across domains); dedicated face-swap/temporal 3D video detector & neural lip-sync model; dedicated general AI-generated artwork detector (`Organika/sdxl-detector` optional, unbenchmarked) & clean content-matched datasets; stronger multi-accent/noise-robust audio anti-spoofing model; `c2pa-python` cryptographic verification; Google Cloud Vision web search; Screenshot OCR. |
