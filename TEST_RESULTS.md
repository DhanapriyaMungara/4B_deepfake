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

---

## 8. Option B — Independent Candidate Model Selection & Evaluation (Evaluation-Only)

All candidate weights (`candidate_cache/`, `3,625.7 MB`), `onnxruntime==1.32.0` (`ort_libs/`), and newly built evaluation sets were kept **strictly isolated outside the repo and production caches**. No production models, code, UI, or PostgreSQL records were modified (`backend/models_cache/` holds only `prithivMLmods/Deep-Fake-Detector-v2-Model`, `mo-thecreator/Deepfake-audio-detection`, and `face_detection_yunet_2023mar.onnx`). All fixed-threshold metrics below use `thr=0.50` (never tuned on test data).

### 8a. General AI-Generated Image Detection (Separate Task from Portraits)

Duplicate check across all **215** images (`parvesh_ai: 50`, `portraits_test: 50`, `flux_paired: 75`, `luckycow_web: 40`): **`0` exact SHA-256 duplicates** and **`0` perceptual near-duplicates (`dHash ≤ 4`)**. All cross-resolution datasets were evaluated both raw and center-cropped/resized to matched **`512×512`** to remove size shortcuts.

| Model (Arch, License, Size) | Eval Split (`n`, R/F) | Acc | Prec | Rec | F1 | FPR | FNR | ROC-AUC | CM (TN/FP/FN/TP) | ms/img |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| `Ateeqq/ai-vs-human-image-detector` *(SigLIP2, Apache 2.0, 354 MB)* | `Parveshiiii` matched-512 (50, 25/25) | **0.9600** | 0.9259 | 1.0000 | 0.9615 | 0.0800 | 0.0000 | **1.0000** | 23 / 2 / 0 / 25 | 311.3 |
| `Ateeqq/ai-vs-human-image-detector` | `FLUX.1-dev` paired raw (50, 25/25) | 0.8400 | 0.7931 | 0.9200 | 0.8519 | 0.2400 | 0.0800 | 0.9392 | 19 / 6 / 2 / 23 | 351.1 |
| `Ateeqq/ai-vs-human-image-detector` | **`FLUX.1-dev` paired matched-512 (50, 25/25)** | **0.9200** | 0.9200 | 0.9200 | **0.9200** | 0.0800 | 0.0800 | **0.9568** | 23 / 2 / 2 / 23 | 339.8 |
| `Ateeqq/ai-vs-human-image-detector` | **`FLUX Realism LoRA` matched-512 (50, 25/25)** | **0.9200** | 0.9200 | 0.9200 | **0.9200** | 0.0800 | 0.0800 | **0.9696** | 23 / 2 / 2 / 23 | 334.9 |
| `Ateeqq/ai-vs-human-image-detector` | `LuckyCow` web raw (40, 20/20, CC0) | 0.6500 | 0.6667 | 0.6000 | 0.6316 | 0.3000 | 0.4000 | 0.6325 | 14 / 6 / 8 / 12 | 390.6 |
| `Ateeqq/ai-vs-human-image-detector` | `LuckyCow` web matched-512 (40, 20/20) | 0.6250 | 0.6923 | 0.4500 | 0.5455 | 0.2000 | 0.5500 | 0.5525 | 16 / 4 / 11 / 9 | 297.8 |
| `Ateeqq/ai-vs-human-image-detector` | `Hemg` portraits test (50, 25/25) | 0.4400 | 0.0000 | 0.0000 | 0.0000 | 0.1200 | 1.0000 | 0.3328 | 22 / 3 / 25 / 0 | 323.4 |
| `Organika/sdxl-detector` *(Swin, **`cc-by-nc-3.0`**, 331 MB)* | `Parveshiiii` matched-512 (50, 25/25) | 0.8000 | 0.7143 | 1.0000 | 0.8333 | 0.4000 | 0.0000 | 0.9712 | 15 / 10 / 0 / 25 | 391.9 |
| `Organika/sdxl-detector` | `FLUX.1-dev` matched-512 (50, 25/25) | 0.8200 | 0.8077 | 0.8400 | 0.8235 | 0.2000 | 0.1600 | 0.8864 | 20 / 5 / 4 / 21 | 345.8 |
| `Organika/sdxl-detector` | `FLUX Realism LoRA` matched-512 (50, 25/25) | 0.8200 | 0.8077 | 0.8400 | 0.8235 | 0.2000 | 0.1600 | 0.8864 | 20 / 5 / 4 / 21 | 340.6 |
| `Organika/sdxl-detector` | `LuckyCow` web matched-512 (40, 20/20) | 0.4750 | 0.4783 | 0.5500 | 0.5116 | 0.6000 | 0.4500 | 0.5525 | 8 / 12 / 9 / 11 | 332.5 |
| `Organika/sdxl-detector` | `Hemg` portraits test (50, 25/25) | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.4192 | 25 / 0 / 25 / 0 | 402.2 |
| `prod_vit_v2` *(current, Apache 2.0, 327 MB)* | `FLUX.1-dev` matched-512 (50, 25/25) | 0.5000 | 0.5000 | 0.0400 | 0.0741 | 0.0400 | 0.9600 | 0.5840 | 24 / 1 / 24 / 1 | 261.0 |
| `prod_vit_v2` | `LuckyCow` web matched-512 (40, 20/20) | 0.4500 | 0.3333 | 0.1000 | 0.1538 | 0.2000 | 0.9000 | 0.3875 | 16 / 4 / 18 / 2 | 274.3 |
| `prithivMLmods/deepfake-detector-model-v1` *(SigLIP2, Apache 2.0)* | `Parveshiiii` matched-512 / `Hemg` portraits | 0.3800 / 0.3000 | — | — | — | 0.4800 / 0.8800 | — | 0.3040 / 0.3056 | — | 318–329 |

- **Caveats**: `Ateeqq`'s model card does not name its 120k training corpus, so training overlap with `Parveshiiii` cannot be excluded (though `FLUX.1-dev`/`Realism LoRA` still achieved `0.920` acc / `0.957–0.970` AUC). On messy web-scraped `LuckyCow` images (Brave Search, noisier labels), **all 3 detectors dropped near chance (`AUC 0.39–0.55` matched-512)** — universal AI-image detection is **not** demonstrated. Note: `config.py` line 90 currently mislabels `Organika/sdxl-detector` as `apache-2.0`; Hugging Face metadata reports **`cc-by-nc-3.0`**.
- **`Ateeqq` Blur Sensitivity Sweep (matched `512×512`)**:
  - `Parveshiiii` (`n=50`): `r=0.00` (`FPR=0.08, AUC=1.000`) → `r=0.75` (`FPR=0.24, AUC=1.000`) → `r=1.00` (`FPR=0.40, AUC=0.997`) → **`r=1.25–1.50` (`FPR=0.48, AUC=0.992–0.995`)** → `r=2.00` (`FPR=0.32, AUC=0.992`) → `r=3.00` (`FPR=0.20, AUC=0.984`).
  - `FLUX.1-dev` (`n=50`): `r=0.00` (`FPR=0.08, AUC=0.957`) → `r=1.00` (`FPR=0.28, AUC=0.954`) → **`r=1.25–1.50` (`FPR=0.32, AUC=0.931–0.941`)** → `r=3.00` (`FPR=0.08, AUC=0.920`).
  - **Root cause**: Rank separation (`AUC ≥ 0.92–0.984`) remains high across every blur radius; the model associates **loss of high-frequency texture** with AI generation, pushing real photos upward past `0.50` under `r≈1.0–1.5` blur/smoothing. Any future integration MUST gate blurry images to `Inconclusive`.

### 8b. Audio Anti-Spoofing — `W2V2-AASIST` ONNX & Alternatives

- **`SpeechAntiSpoofingBenchmarks/W2V2-AASIST` (`w2v2-aasist.onnx`)**: **MIT license** (`TakHemlata/SSL_Anti-spoofing`), **`1,206.2 MB`**, `onnxruntime==1.32.0` CPU (`CPUExecutionProvider`), session load `3.97s`, measured **`1,370.9 MB` WS / Peak WS RAM**, `958.5–1,391.1 ms/clip`. Output: `logits[0]=spoof, logits[1]=bonafide`.

| Model (License, Disk) | Split (`n`, R/F) | Acc | Prec | Rec | F1 | FPR | FNR | ROC-AUC | EER | Logit / Score Spread |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| **`W2V2-AASIST` ONNX** *(MIT, 1.21 GB)* | **`df24_2024_wild` (40, 20/20, SR-balanced)** | **0.6500** | 0.6154 | 0.8000 | **0.6957** | 0.5000 | 0.2000 | **0.7525** | **0.3000** | `ld_std=(8.67, 6.03)` — **NOT collapsed** |
| `W2V2-AASIST` ONNX | **`unidata_uk_12` (12, 6/6, FFmpeg)** | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | **0.8333** | **0.1667** | Shifted negative: real `−14.50..−9.94`, fake `−13.86..−4.31` |
| `W2V2-AASIST` ONNX | `garystafford_test` (40, 20/20, SR-confounded) | 0.5250 | 0.5128 | 1.0000 | 0.6780 | 0.9500 | 0.0000 | 0.3425 | 0.6750 | Saturated high (`med=+10.17 / +7.80`) |
| `W2V2-AASIST` ONNX | `gs_test_noise20db` (40) | 0.5250 | 0.5128 | 1.0000 | 0.6780 | 0.9500 | 0.0000 | 0.3025 | 0.6500 | Saturated high (`FPR=0.95`) |
| `W2V2-AASIST` ONNX | `gs_test_8khz` (40) | 0.5250 | 0.5128 | 1.0000 | 0.6780 | 0.9500 | 0.0000 | 0.4050 | 0.6750 | Saturated high (`FPR=0.95`) |
| `prod_wav2vec2` *(Apache 2.0, 361 MB)* | `df24_2024_wild` (40) / `unidata_uk_12` (12) | 0.600 / 0.333 | — | 0.700 / 0.000 | 0.636 / 0.000 | 0.500 / 0.333 | — | 0.5825 / 0.0000 | — | Degrades heavily out-of-domain |
| `clovaai/AASIST` *(MIT, 1.2 MB)* | `df24_2024_wild` (40) / `unidata_uk_12` (12) | 0.650 / 0.500 | — | 0.800 / 0.000 | 0.696 / 0.000 | 0.500 / 0.000 | — | 0.6875 / 0.0000 | — | Collapses on `UniDataPro`, `gs`, noise (`FPR=1.0`) |
| `MattyB95/AST-ASVspoof5` *(BSD-3, 329 MB)* | `df24_2024_wild` (40) / `unidata_uk_12` (12 FFmpeg) | 0.425 / — | — | 0.500 / 1.000 | — | 0.650 / 0.333 | — | 0.4163 / 1.0000 | — | Saturated + 4.5× slower (`2.1–4.1 s/clip`) |
| `DavidCombei/w2v2-ASVSpoof5_TUC-N` *(Apache 2.0)* | `df24_2024_wild` (40) / `unidata_uk_12` (12 FFmpeg) | 0.500 / — | — | 1.000 / — | — | 1.000 / — | — | 0.7150 / 0.5833 | — | **Collapsed head**: `lg1−lg0 = 2.250 ± 0.001` |

- **Note on `SpeechAntiSpoofingBenchmarks/Wav2Vec2-Small-AntiDeepfake`** (`363 MB`): licensed **`cc-by-nc-sa-4.0`** (non-commercial, share-alike) and its model card strictly forbids evaluation on ASVspoof / WaveFake / FLEURS / LibriTTS / CodecFake corpora. Not evaluated for production recommendation due to license restrictions.

### 8c. Video Deepfake Detection — Expanded Multi-Source `VideoMAE-ffc23` (`n=60`)

Evaluated `Vansh180/VideoMae-ffc23-deepfake-detector` (MIT, `329 MB`, measured **`775.5 MB` WS / `798.4 MB` Peak WS RAM**) on **44 brand-new unseen videos** (`10` Google DFD real, `10` Google DFD fake, `8` Celeb-DF YouTube-real, `6` unseen Celeb-DF real, `10` unseen Celeb-DF fake) plus the prior `16` videos (**`n=60` combined**, `30` real / `30` fake):

| Subset (`n`, R/F) | Mode | Acc | Prec | Rec | F1 | FPR | FNR | ROC-AUC | CM (TN/FP/FN/TP) | Avg s/vid |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| `Google DFD` new (20, 10/10) | Full-frame | 0.4500 | 0.4667 | 0.7000 | 0.5600 | **0.8000** | 0.3000 | **0.5400** | 2 / 8 / 3 / 7 | 2.75 |
| `Google DFD` new (20, 10/10) | YuNet face-crop | 0.4000 | 0.4286 | 0.6000 | 0.5000 | **0.8000** | 0.4000 | **0.5000** | 2 / 8 / 4 / 6 | 3.99 |
| `Celeb-DF` new only (16, 6/10) | YuNet face-crop | 0.5625 | 0.6667 | 0.6000 | 0.6316 | 0.5000 | 0.4000 | **0.5333** | 3 / 3 / 4 / 6 | 4.46 |
| `Celeb-DF` new + `YT-real` (24, 14/10) | Full-frame | 0.7083 | 0.6667 | 0.6000 | 0.6316 | 0.2143 | 0.4000 | 0.6643 | 11 / 3 / 4 / 6 | 3.96 |
| `Celeb-DF` new + `YT-real` (24, 14/10) | YuNet face-crop | 0.6667 | 0.6000 | 0.6000 | 0.6000 | 0.2857 | 0.4000 | 0.7357 | 10 / 4 / 4 / 6 | 4.25 |
| **Combined all sources (60, 30/30)** | Full-frame | **0.5667** | 0.5714 | 0.5333 | 0.5517 | **0.4000** | 0.4667 | **0.6467** | 18 / 12 / 14 / 16 | 3.41 |
| **Combined all sources (60, 30/30)** | YuNet face-crop | **0.5833** | 0.5806 | 0.6000 | 0.5902 | **0.4333** | 0.4000 | **0.6400** | 17 / 13 / 12 / 18 | 4.13 |

- **Critical finding**: The `n=16` improvement (`acc=0.688, FPR=0.167`) did **NOT** hold on independent multi-source data. On `Google DFD` it performed at chance (`AUC=0.500–0.540, FPR=0.800`), and on unseen `Celeb-real` vs `Celeb-synthesis` it scored `AUC=0.533` (`YouTube-real` clips alone inflated the combined Celeb-DF AUC). **Do NOT promote `VideoMAE-ffc23` to production.**

### 8d. Final Evidence-Based Modality Recommendations (Awaiting Explicit Approval)

| Modality / Task | Recommendation | Justification |
| :--- | :--- | :--- |
| **Image — Portrait Manipulation** | **Keep `prithivMLmods/Deep-Fake-Detector-v2-Model`** *(verified `0=Deepfake` override; full-image primary, face-crop info only)* | Best tested portrait model (`acc=0.920, FPR=0.040, AUC=0.970`). |
| **Image — General AI-Generated Images** *(separate task)* | **Strongest candidate: `Ateeqq/ai-vs-human-image-detector`** *(Apache 2.0, `354 MB`, `~330 ms/img`)* — **only with blur gating to `Inconclusive` + web-image caveat** | Clear winner over `Organika` (`cc-by-nc-3.0`) and `prod_vit_v2` on `Parveshiiii` (`AUC=1.000`) and paired `FLUX.1-dev`/`Realism` (`acc=0.920, AUC=0.957–0.970`), **NOT** universal (`LuckyCow` `AUC=0.553`; blur `r=1.25–1.50` pushes real FPR to `0.32–0.48`). |
| **Audio — Synthetic / Spoofed Speech** | **Do NOT swap production blindly** — keep `prod_wav2vec2` with explicit limitations **OR** consider `W2V2-AASIST` ONNX (`1.21 GB`, MIT, `1.37 GB` Peak WS RAM) *only* as an experimental/secondary uncalibrated signal after domain-matched calibration | `W2V2-AASIST` is the **best ranker** on modern `df24_2024_wild` (`AUC=0.753`) and `UniDataPro` (`AUC=0.833`), yet fixed `thr=0.50` gives `0%` recall on `UniDataPro` and `95%` FPR on `garystafford` / noise / `8 kHz`. No tested checkpoint is universally reliable. |
| **Video — Temporal Face-Swap Detection** | **REJECT `VideoMAE-ffc23` for production; keep honest `Inconclusive` / frame-based limitations disclosure** | `n=60` multi-source evaluation dropped to `acc=0.567–0.583, FPR=0.400–0.433, AUC=0.640–0.647` (`AUC=0.500` on Google DFD). |
| **Housekeeping (pending approval)** | Fix `Organika/sdxl-detector` license metadata in `backend/media_engine/config.py` (`apache-2.0` → `cc-by-nc-3.0`) | Currently inaccurate relative to Hugging Face card. |

---

## 9. Phase 0 & Phase 1 — Independent Academic Evaluation Report (Eval-Only)

All candidate weights, `onnxruntime==1.32.0`, `efficientnet-pytorch==0.7.1`, manifests, and evaluation data stayed **strictly isolated outside production**. Zero production source files, model caches, UI, authentication, or PostgreSQL records were modified (`backend/models_cache/` untouched).

**Statistical Acceptance Rule (corrected):** Engineering objective `Acc ≥ 92%`. To claim statistically supported performance above `90%`, the **Wilson 95% CI lower bound must exceed `0.9000`** (`372/400 = 93.0%` `[0.9007, 0.9511]` passes; `368/400 = 92.0%` `[0.8892, 0.9428]` does **not** pass). `n=200` videos is screening-only.

### 9a. Phase 0 — Locked Source-Disjoint Manifests (`phase0_manifests/`)

| Task | Total | Splits & Subgroups | Cross-Split Exact SHA-256 Dups | Near `dHash ≤ 4` Dups | Notes / Licenses |
| :--- | ---: | :--- | ---: | ---: | :--- |
| **`IMG-AI`** | 165 | `val_calib`: 50 (`Parveshiiii`, MIT) • `test_locked_flux`: 75 (`25R / 25 FLUX.1-dev / 25 FLUX Realism`) • `test_locked_web`: 40 (`LuckyCow`, CC0-1.0) | **0** | **0** | Initial lockbox; expand to `n ≥ 400` final test before sign-off. |
| **`AUD-SYNTH`** | 132 | `val_calib`: 40 (`garystafford` val, CC-BY-4.0) • `test_locked_gs`: 40 (speaker-disjoint) • `test_locked_df24`: 40 (`Deepfake-Eval-2024`, MIT, SR-balanced 44.1k/48k) • `test_locked_uk`: 12 (`UniDataPro` UK) | **0** | N/A | `garystafford` carries `44.1k` real vs `16k` fake SR confound. |
| **`VID-SWAP`** | 60 | `google_dfd`: 20 (`10R/10F`) • `celebdf_v2_initial`: 12 (`6R/6F`) • `celebdf_v2_unseen`: 16 (`6R/10F`) • `celebdf_v2_yt_real`: 8 (`8R`) • `unidata_fake_only`: 4 (`4F`) | **0** | N/A | Initial screening set (below `n=200` milestone). `YouTube-real` reported separately so it cannot inflate Celeb-DF AUC. |

### 9b. Phase 1 — `IMG-AI`: `Ateeqq/ai-vs-human-image-detector` (Apache 2.0, `WS=734.5 MB`, `Peak WS=735.2 MB`, `278.2 ms/img`)

Val-only fitted parameters (`Parveshiiii` clean + `blur r=1.5`, **never** fitted on test): Temperature **`T = 2.4656`**, Laplacian blur gate **`lap_gate = 60.0`** (`val clean p10 = 315.6` vs `blur r1.5 p95 = 43.2`).

| Split (`n`, R/F) | Raw `acc` `[95% CI]` / `fpr` / `ece` | Temp `T=2.466` `ece` (`brier`) | Blur-Gated Coverage | Blur-Gated `acc` `[95% CI]` / `fpr` |
| :--- | :--- | :--- | ---: | :--- |
| `val_parvesh_clean` (50, 25/25) | `0.9600` `[0.8654, 0.9890]` / `0.080` / `0.0396` | `0.0487` (`0.0313`) | `96%` (48/50) | `0.9583` `[0.8602, 0.9885]` / `0.0833` |
| `val_parvesh_blur1.5` (50, 25/25) | `0.7600` `[0.6259, 0.8570]` / `0.480` / `0.2407` | `0.2350` (`0.2102`) | **`4%` (2/50)** | Abstained `96%` as `Inconclusive` |
| `locked_flux_dev_clean` (50, 25/25) | `0.9200` `[0.8116, 0.9685]` / `0.080` / `0.0795` | **`0.0584`** (`0.0747`) | **`96%` (48/50)** | `0.9167` `[0.8045, 0.9671]` / `0.0833` |
| `locked_flux_dev_blur1.5` (50, 25/25) | `0.8200` `[0.6920, 0.9023]` / `0.320` / `0.1834` | `0.1584` (`0.1667`) | **`2%` (1/50)** | Abstained `98%` as `Inconclusive` |
| `locked_flux_realism_clean` (50, 25/25) | `0.9200` `[0.8116, 0.9685]` / `0.080` / `0.0793` | **`0.0553`** (`0.0725`) | **`94%` (47/50)** | `0.9149` `[0.8007, 0.9664]` / `0.0833` |
| `locked_luckycow_web_clean` (40, 20/20) | `0.6250` `[0.4703, 0.7578]` / `0.200` / `0.3636` | `0.3116` (`0.3260`) | `85%` (34/40) | `0.6176` `[0.4504, 0.7610]` / `0.1875` (`AUC=0.531`) |
| `locked_luckycow_web_blur1.5` (40, 20/20) | `0.6000` `[0.4460, 0.7365]` / `0.350` / `0.4039` | `0.3652` (`0.3620`) | **`2.5%` (1/40)** | Abstained `97.5%` as `Inconclusive` |

- **Takeaway**: Temperature scaling (`T=2.466`) lowered `ECE` on clean FLUX (`0.080 → 0.055–0.058`) and `lap_gate=60.0` preserved **`94–96%` clean coverage** while abstaining **`96–98%`** of `blur r=1.5` images — fixing the blur-FPR shortcut safely. However, noisy web images (`LuckyCow`) remain poor (`AUC=0.553`), and `n=50` per clean split does **not** clear `CI_low > 0.90`.

### 9c. Phase 1 — `AUD-SYNTH`: `W2V2-AASIST` ONNX Val-Only Calibration (MIT, `Peak WS=1,370.9 MB`)

Val-only fitted parameters (`garystafford` val `n=40`, `AUC=0.6175`): Platt **`a=0.15051, b=-1.14038`**, Youden logit threshold **`7.669`**.

| Split (`n`, R/F) | `ROC-AUC` *(unchanged by cal.)* | Raw `thr=0.5` `acc` / `fpr` / `ece` | Val Platt `acc` / `fpr` / `ece` | Val Youden `acc` / `fpr` | Logit Diff Med (R / F) |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `val_garystafford` (40) | `0.6175` | `0.575` / `0.850` / `0.441` | `0.675` / `0.400` / `0.119` | `0.675` / `0.400` | `6.365` / `8.823` |
| `locked_df24_wild` (40) | **`0.7525`** | `0.650` / `0.500` / `0.335` | **`0.725`** / **`0.150`** / **`0.154`** | `0.675` / `0.150` | `0.525` / `7.787` |
| `locked_unidata_uk_12` (12) | **`0.8333`** | `0.500` / `0.000` / `0.499` | `0.500` / `0.000` / `0.448` | `0.500` / `0.000` | `−14.075` / `−12.206` |
| `locked_garystafford` (40) | `0.3425` | `0.525` / `0.950` / `0.468` | `0.425` / `0.800` / `0.195` | `0.375` / `0.800` | `10.167` / `7.801` |
| `locked_gs_noise20db` (40) | `0.3025` | `0.525` / `0.950` / `0.467` | `0.450` / `0.800` / `0.275` | `0.425` / `0.800` | `11.227` / `8.305` |
| `locked_gs_8khz` (40) | `0.4050` | `0.525` / `0.950` / `0.471` | `0.550` / `0.800` / `0.240` | `0.525` / `0.800` | `11.639` / `9.475` |

- **Takeaway (critical distinction)**: Val-only Platt scaling **only shifted the operating point** (`df24` `FPR 0.50 → 0.15`, `acc 0.650 → 0.725`, `ECE 0.335 → 0.154`). It did **NOT** change `ROC-AUC`, did **NOT** recover `0%` recall on negatively-shifted `UniDataPro UK` (`−14.08 / −12.21`), and did **NOT** fix `garystafford` / noise / `8 kHz` failure (`AUC 0.30–0.41`).
- **`lab260/AASIST4` decision record (NOT downloaded):** **`CC-BY-NC-4.0`** (non-commercial, attribution required; Copyright 2026 BitmanagerAI & lab260), **`2.22 GB`** safetensors (`w2v-bert-2.0` + 8-branch AASIST, 581M params), trained on 26k hrs / 42 sources / 40+ langs. Published EER: `0.98%` ITW, `10.34%` ASVspoof5, `4.51%` VoiceWukong (`9–14%` weak spot on OpenAI/Voicemaker/ElevenLabs English).

### 9d. Phase 1 — `VID-SWAP`: `SBI` EfficientNet-B4 & `FTIMSDeepFake` ONNX (`n=60`, Research-Only Academic Eval)

Both checkpoints are **research-only / non-commercial** (do **NOT** integrate into production or redistribute):
- **`SBI` (`SBI_FFc23.tar`, `134.7 MB`)**: Yamasaki Lab Academic/Non-profit Noncommercial Research Use Only; CVPR 2022 Oral (Shiohara & Yamasaki); `WS=500.9 MB / Peak WS=705.1 MB`, **`3.61 s/vid`**.
- **`FTIMSDeepFake` ONNX (`backbone.onnx` `66.8 MB` + `temporal.onnx` `7.6 MB`, both SHA-256 verified)**: Research & Education Only (FF++ `c23`); `WS=487.5 MB / Peak WS=496.1 MB`, **`1.03 s/vid`** (5-landmark YuNet ArcFace-aligned `224×224`).

| Model | Subgroup (`n`, R/F) | Acc `[95% CI]` | Prec | Rec | F1 | FPR `[95% CI]` | FNR `[95% CI]` | ROC-AUC | EER | CM (TN/FP/FN/TP) |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | ---: | :--- |
| **`SBI` FFc23** | `google_dfd_20` (20, 10/10) | `0.6500` `[0.4329, 0.8188]` | `0.714` | `0.500` | `0.588` | `0.200` `[0.057, 0.510]` | `0.500` `[0.237, 0.763]` | **`0.7700`** | `0.300` | 8/2/5/5 |
| **`SBI` FFc23** | `celebdf_v2_initial_12` (12, 6/6) | `0.9167` `[0.6461, 0.9851]` | `0.857` | **`1.000`** | `0.923` | `0.167` `[0.030, 0.564]` | **`0.000`** `[0.000, 0.390]` | `0.8889` | `0.083` | 5/1/0/6 |
| **`SBI` FFc23** | `celebdf_v2_unseen_16` (16, 6/10) | **`0.9375`** `[0.7167, 0.9889]` | `0.909` | **`1.000`** | **`0.952`** | `0.167` `[0.030, 0.564]` | **`0.000`** `[0.000, 0.278]` | **`1.0000`** | **`0.000`** | 5/1/0/10 |
| **`SBI` FFc23** | **`celebdf_all_no_yt_28` (28, 12/16)** | **`0.9286`** `[0.7735, 0.9802]` | `0.889` | **`1.000`** | **`0.941`** | `0.167` `[0.047, 0.448]` | **`0.000`** `[0.000, 0.194]` | **`0.9792`** | **`0.042`** | 10/2/0/16 |
| **`SBI` FFc23** | `celebdf_all_with_yt_36` (36, 20/16) | `0.8889` `[0.7469, 0.9559]` | `0.800` | `1.000` | `0.889` | `0.200` `[0.081, 0.416]` | `0.000` `[0.000, 0.194]` | `0.9594` | `0.200` | 16/4/0/16 |
| **`SBI` FFc23** | `unidata_fake_only_4` (4, 0/4) | `0.7500` `[0.3006, 0.9544]` | `1.000` | `0.750` | `0.857` | — | `0.250` `[0.046, 0.699]` | — | — | 0/0/1/3 |
| **`SBI` FFc23** | **`combined_all_60` (60, 30/30)** | **`0.8000`** `[0.6822, 0.8817]` | **`0.800`** | **`0.800`** | **`0.800`** | **`0.200`** `[0.095, 0.373]` | **`0.200`** `[0.095, 0.373]` | **`0.8556`** | **`0.183`** | 24/6/6/24 |
| `FTIMSDeepFake` | `google_dfd_20` (20, 10/10) | `0.7000` `[0.4810, 0.8545]` | `0.700` | `0.700` | `0.700` | `0.300` `[0.108, 0.603]` | `0.300` `[0.108, 0.603]` | **`0.8700`** | `0.350` | 7/3/3/7 |
| `FTIMSDeepFake` | `celebdf_v2_initial_12` (12, 6/6) | `0.8333` `[0.5520, 0.9530]` | `0.750` | `1.000` | `0.857` | `0.333` `[0.097, 0.700]` | `0.000` `[0.000, 0.390]` | `0.9444` | `0.083` | 4/2/0/6 |
| `FTIMSDeepFake` | `celebdf_v2_unseen_16` (16, 6/10) | `0.6250` `[0.3864, 0.8152]` | `0.667` | `0.800` | `0.727` | `0.667` `[0.300, 0.903]` | `0.200` `[0.057, 0.510]` | `0.6000` | `0.317` | 2/4/2/8 |
| `FTIMSDeepFake` | `celebdf_all_no_yt_28` (28, 12/16) | `0.7143` `[0.5294, 0.8475]` | `0.700` | `0.875` | `0.778` | `0.500` `[0.254, 0.746]` | `0.125` `[0.035, 0.360]` | `0.7604` | `0.354` | 6/6/2/14 |
| `FTIMSDeepFake` | `unidata_fake_only_4` (4, 0/4) | `0.2500` `[0.0456, 0.6994]` | `1.000` | `0.250` | `0.400` | — | `0.750` `[0.301, 0.954]` | — | — | 0/0/3/1 |
| `FTIMSDeepFake` | `combined_all_60` (60, 30/30) | `0.6833` `[0.5577, 0.7869]` | `0.667` | `0.733` | `0.698` | `0.367` `[0.219, 0.545]` | `0.267` `[0.142, 0.445]` | `0.7911` | `0.350` | 19/11/8/22 |

- **Takeaway**: **SBI** jumped **+21.7 pp accuracy / +0.216 AUC** over `VideoMAE-ffc23` on the identical 60 videos (`0.800 / 0.856` vs `0.583 / 0.640`), hitting **`0.929` acc / `0.979` AUC** on Celeb-DF v2 without `YouTube-real`. **FTIMSDeepFake** ONNX is **3.5× faster** (`1.03 s/vid`, `496 MB` peak RAM) and hit **`0.870` AUC** on Google DFD. Neither clears the statistical acceptance gate (`n=60`, `Google DFD` FPR `0.20–0.30`), and both carry **research-only licenses**.
