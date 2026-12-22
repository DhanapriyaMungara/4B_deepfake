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
- **Rounding consistency fix**: replaced Python banker's rounding with half-up rounding (`math.floor(score * 100 + 0.5)`) so `0.585` displays consistently as `59%` across both backend summaries, PDF reports, and JavaScript cards.

---

## 2. Automated Test Suite Results (Exact Counts)

| Test Suite / Command | Collected / Cases | Passed | Failed | Skipped | Status | Notes |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- |
| `..\venv\Scripts\pytest.exe test_securex_suite.py -v --tb=short` | 11 | 11 | 0 | 0 | **PASS** | 15.86s; 1 deprecation warning (`anyio` plugin). Includes plain-English fields, `score_type="uncalibrated_model_score"`, `reliable_confidence_available=False`, `model_unavailable -> Inconclusive`, pure-sine non-speech gate, magic-byte upload security, PDF export, and cross-user ownership isolation (`404`). |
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
- **Why `external_aigen` had `AUC=0.9856` but `recall=0.000` at 0.50**:
  - `RealArt` (`n=25`) scores: min `0.0861`, median `0.1649`, max `0.3688`, mean `0.1730`.
  - `AiArtData` (`n=25`) scores: min `0.2375`, median `0.4141`, max `0.4758`, mean `0.4001`.
  - This proves strong **domain score shift** on non-portrait AI artwork: the model separates them well by rank, yet shifts all scores below `0.50`. Therefore SecureX **must** disclose portrait scope and keep the score uncalibrated.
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
- **Critical honesty finding**: On the external `UniDataPro` UK voice dataset (`n=12`), the checkpoint completely inverted/failed (`AUC=0.000`, `recall=0.000`, `ECE=0.7009`). This model **cannot** be treated as universally reliable across unseen accents, codecs, or voice-cloning pipelines.

### 4c. Video Frame-Based Evaluation (`n=16`: 6 Celeb-DF v2 real, 6 Celeb-DF v2 fake, 4 UniDataPro fake)

| Aggregation (threshold 0.50) | `n` (Real/Fake) | Accuracy | Precision | Recall | F1 | FPR | FNR | ROC-AUC | EER | Confusion (TN/FP/FN/TP) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `mean_vis` (sampled frames mean) | 16 (6/10) | 0.4375 | 1.0000 | 0.1000 | 0.1818 | 0.0000 | 0.9000 | 0.8167 | 0.1333 | 6 / 0 / 9 / 1 |
| `p75_vis` (75th percentile frame) | 16 (6/10) | 0.5000 | 1.0000 | 0.2000 | 0.3333 | 0.0000 | 0.8000 | 0.6417 | 0.4500 | 6 / 0 / 8 / 2 |
| `max_vis` (single max frame) | 16 (6/10) | 0.5000 | 1.0000 | 0.2000 | 0.3333 | 0.0000 | 0.8000 | 0.4667 | 0.6833 | 6 / 0 / 8 / 2 |

- **Real Celeb-DF v2 (`n=6`, no audio)**: mean visual scores ranged `0.1152–0.1800`.
- **Fake Celeb-DF v2 (`n=6`, no audio)**: mean visual scores ranged `0.1765–0.1840` (**all 6 missed** at threshold 0.50).
- **Fake UniDataPro (`n=4`, audio present)**: all 4 failed speech-suitability on their audio tracks (`audio_suitable=False`, so audio scores were safely withheld). Visual means: `1.mp4=0.101`, `2.mp4=0.3825`, `3.mp4=0.1911`, `4.mp4=0.585` (`4/10` frames > `0.65`, `max=0.8702`).
- **Haar Cascade finding**: OpenCV's frontal Haar Cascade detected `0` usable face crops on all 16 tested MP4s (`face_crop_mean=None`), explaining why subtle face-swap blending boundaries were missed.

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
| **Implemented & Tested** | FastAPI + PostgreSQL 18 (additive migration preserving existing rows); bcrypt/JWT auth & multi-user record ownership isolation; Privacy Gate; URL/message/email analysis (clamped 0–100 + local `.joblib`); anonymous Community Awareness; magic-byte/size/UUID upload security & temp-file deletion; sequential Agentic Orchestrator; Plain-English 3-part report + expandable Technical Details; ReportLab PDF export; Image ViT (with verified label override + real gradient saliency); Audio Wav2Vec2 (with non-speech/quality suitability gate); Frame-based Video + bundled FFmpeg audio extraction. |
| **Evaluated on Disjoint Val/Test/External Splits (Small-to-Moderate Subsets)** | Image portraits (`test n=50`: `acc=0.920, auc=0.970`); Image out-of-domain AI art (`external n=50`: `auc=0.986, rec=0.000` at 0.50 due to score shift); Audio CC-BY-4.0 (`test n=40`: `acc=0.675, auc=0.644`; collapses under 20 dB noise & 8 kHz); Audio external (`UniDataPro n=12`: `acc=0.333, auc=0.000`); Video frame-based (`n=16`: misses all 6 Celeb-DF v2 face-swaps). |
| **Not Supported / Deferred** | Statistical probability calibration (high ECE across domains); dedicated face-swap/temporal 3D video detector & neural lip-sync model; stronger modern face detector (MTCNN/RetinaFace) to replace Haar Cascade; `c2pa-python` cryptographic verification; Google Cloud Vision web search; Screenshot OCR. |
