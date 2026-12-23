# SecureX Media Detection Accuracy Improvement Roadmap (PS-CYBER-02)

Date: 2026-12-23  
Phase: **Planning & Baseline Audit Only** *(no production code modified, no new models downloaded)*  
Hardware Target: Windows 11 • Intel Core i5-1334U • 16 GB RAM • Intel Iris Xe (CPU-only, `torch==2.16.0+cpu`) • Compact local disk footprint (within 16 GB budget; ~100+ GB free)  
Engineering Target: **≥ 92% accuracy** per independently defined task, while meeting the hard **Evaluation Standard** (`Acc ≥ 90%`, `Prec ≥ 90%`, `Rec ≥ 90%`, `FPR ≤ 10%`, `FNR ≤ 10%`, `ROC-AUC ≥ 0.90`).

> **Scope & Preservation Rule:** All existing SecureX functionality (FastAPI backend, PostgreSQL 18 schema & records, bcrypt/JWT auth, Privacy Gate, URL/message/email detectors, anonymous Community Awareness, HTML/CSS/JS frontend, PDF export, and current production cache `backend/models_cache/`) remains preserved throughout this project. Candidate evaluation stays strictly isolated from production.

---

## 1. Strictly Separated Detection Tasks

| Task ID | Task Definition | Strictly NOT Conflated With | Current Production Status |
| :--- | :--- | :--- | :--- |
| **IMG-AI** | **General AI-generated image detection** (text-to-image / diffusion / photorealistic synthesis across diverse scenes) | Portrait face-swap manipulation | **Not deployed** (`prod_vit_v2` scores at chance: `AUC=0.512–0.584`) |
| **IMG-FACE** | **Portrait & face manipulation detection** (deepfake / synthetic / edited portraits) | General AI artwork or full-motion video face swaps | Deployed: `prithivMLmods/Deep-Fake-Detector-v2-Model` *(verified `0=Deepfake` override)* |
| **AUD-SYNTH** | **Synthetic & spoofed speech detection** (TTS, voice cloning, vocoder/codec spoofing) | **Speaker identity verification** *(separate optional consented feature; out of core scope)* | Deployed: `mo-thecreator/Deepfake-audio-detection` *(with non-speech gate)* |
| **VID-SWAP** | **Video face-swap detection** (identity-swapped / facial reenactment deepfake videos) | General AI-generated video (Sora/Kling/Runway) | Frame-based ViT fallback only *(misses Celeb-DF v2 face swaps)* |
| **VID-GEN** | **General AI-generated / temporal video manipulation detection** (fully synthetic clips, frame interpolation, lip-sync edits) | Face-swap detection | **Not deployed** *(no validated model yet)* |

---

## 2. Current Verified Baseline (All Metrics Measured Locally at `thr=0.50`)

All confidence intervals below are exact **Wilson 95% CIs**. Prior production RAM footprint (live FastAPI with `prod_vit_v2` + `prod_wav2vec2` loaded): `1,367.1 MB` RSS / `1,695.2 MB` peak RSS.

### 2.1 Image — General AI-Generated (`IMG-AI`)

| Model (Size, License) | Dataset (`n`, R/F) | Acc `[95% CI]` | Prec | Rec | F1 | FPR `[95% CI]` | FNR `[95% CI]` | ROC-AUC | CM (TN/FP/FN/TP) | ms/img |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: |
| `prod_vit_v2` *(327 MB, Apache 2.0)* | `Parveshiiii` m512 (50, 25/25) | `0.500` `[0.366, 0.634]` | `0.000` | `0.000` | `0.000` | `0.000` | `1.000` | `0.512` | 25/0/25/0 | 261 |
| `prod_vit_v2` | `FLUX.1-dev` m512 (50, 25/25) | `0.500` `[0.366, 0.634]` | `0.500` | `0.040` | `0.074` | `0.040` `[0.007, 0.195]` | `0.960` `[0.805, 0.993]` | `0.584` | 24/1/24/1 | 261 |
| `Ateeqq/ai-vs-human-image-detector` *(354 MB, Apache 2.0, cand.)* | `Parveshiiii` m512 (50, 25/25) | **`0.960`** `[0.865, 0.989]` | `0.926` | `1.000` | `0.962` | `0.080` `[0.022, 0.250]` | `0.000` `[0.000, 0.133]` | **`1.000`** | 23/2/0/25 | 311 |
| `Ateeqq` *(cand.)* | `FLUX.1-dev` m512 (50, 25/25) | **`0.920`** `[0.812, 0.969]` | `0.920` | `0.920` | `0.920` | `0.080` `[0.022, 0.250]` | `0.080` `[0.022, 0.250]` | **`0.957`** | 23/2/2/23 | 340 |
| `Ateeqq` *(cand.)* | `FLUX Realism LoRA` m512 (50, 25/25) | **`0.920`** `[0.812, 0.969]` | `0.920` | `0.920` | `0.920` | `0.080` `[0.022, 0.250]` | `0.080` `[0.022, 0.250]` | **`0.970`** | 23/2/2/23 | 335 |
| `Ateeqq` *(cand.)* | `LuckyCow` web m512 (40, 20/20, CC0) | `0.625` `[0.470, 0.758]` | `0.692` | `0.450` | `0.546` | `0.200` `[0.081, 0.416]` | `0.550` `[0.342, 0.742]` | `0.553` | 16/4/11/9 | 298 |
| `Organika/sdxl-detector` *(331 MB, **`cc-by-nc-3.0`**, cand.)* | `Parveshiiii` m512 (50, 25/25) | `0.800` `[0.670, 0.888]` | `0.714` | `1.000` | `0.833` | `0.400` `[0.234, 0.593]` | `0.000` `[0.000, 0.133]` | `0.971` | 15/10/0/25 | 392 |
| `Organika` *(cand.)* | `FLUX.1-dev` m512 (50, 25/25) | `0.820` `[0.692, 0.902]` | `0.808` | `0.840` | `0.824` | `0.200` `[0.089, 0.391]` | `0.160` `[0.064, 0.347]` | `0.886` | 20/5/4/21 | 346 |
| `Organika` *(cand.)* | `LuckyCow` web m512 (40, 20/20) | `0.475` `[0.329, 0.625]` | `0.478` | `0.550` | `0.512` | `0.600` `[0.387, 0.781]` | `0.450` `[0.258, 0.658]` | `0.553` | 8/12/9/11 | 333 |

*Status:* **`Ateeqq` is the only candidate near ≥92%**, but only on clean datasets (`n=50` each, wide CIs `[0.812, 0.969]`), and fails on noisy web-scraped `LuckyCow` (`AUC=0.553`) and `blur r=1.25–1.50` (`FPR=0.32–0.48`). Peak individual RAM for `Ateeqq` is **to be measured**.

### 2.2 Image — Portrait & Face Manipulation (`IMG-FACE`)

| Model (Size, License) | Dataset (`n`, R/F) | Acc `[95% CI]` | Prec | Rec | F1 | FPR `[95% CI]` | FNR `[95% CI]` | ROC-AUC | CM (TN/FP/FN/TP) | ms/img |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: |
| `prod_vit_v2` *(327 MB, Apache 2.0, full image)* | `Hemg` val (50, 25/25) | `0.940` | `0.923` | `0.960` | `0.941` | `0.080` | `0.040` | `0.987` | — | ~265 |
| `prod_vit_v2` *(full image)* | `Hemg` test (50, 25/25) | **`0.920`** `[0.812, 0.969]` | `0.957` | `0.880` | `0.917` | `0.040` `[0.007, 0.195]` | `0.120` `[0.042, 0.300]` | **`0.970`** | 24/1/3/22 | 269 |
| `prod_vit_v2` *(tight YuNet crop, `pad=0.25`)* | `Hemg` test (50, 25/25) | `0.800` | `0.759` | `0.880` | `0.815` | `0.280` | `0.120` | `0.870` | 18/7/3/22 | ~270 |
| `Ateeqq` *(cand.)* | `Hemg` test (50, 25/25) | `0.440` `[0.312, 0.577]` | `0.000` | `0.000` | `0.000` | `0.120` `[0.042, 0.300]` | `1.000` `[0.867, 1.000]` | `0.333` | 22/3/25/0 | 323 |
| `Organika` *(cand.)* | `Hemg` test (50, 25/25) | `0.500` | `0.000` | `0.000` | `0.000` | `0.000` | `1.000` | `0.419` | 25/0/25/0 | 402 |
| `prithivMLmods/deepfake-detector-model-v1` *(cand.)* | `Hemg` test (50, 25/25) | `0.300` | `0.353` | `0.480` | `0.407` | `0.880` | `0.520` | `0.306` | 3/22/13/12 | 329 |

*Status:* `prod_vit_v2` hits `0.920` point accuracy **on a single dataset (`Hemg`, `256×256`, `n=50`, FNR `0.120` > `0.10` limit, blurred `r=1.5` recall drops to `0.720`)**. Cross-dataset portrait manipulation (e.g., StyleGAN3, DiffSwap, face-app edits, high-res DSLR portraits) is **not yet validated**.

### 2.3 Audio — Synthetic / Spoofed Speech (`AUD-SYNTH`)

| Model (Size, License, Peak RAM) | Dataset (`n`, R/F) | Acc `[95% CI]` | Prec | Rec | F1 | FPR `[95% CI]` | FNR `[95% CI]` | ROC-AUC | CM (TN/FP/FN/TP) | ms/clip |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: |
| `prod_wav2vec2` *(361 MB, Apache 2.0)* | `garystafford` val (40, 20/20)* | `0.775` `[0.625, 0.877]` | `0.790` | `0.750` | `0.769` | `0.200` `[0.081, 0.416]` | `0.250` `[0.112, 0.469]` | `0.799` | 16/4/5/15 | ~450 |
| `prod_wav2vec2` | `garystafford` test (40, 20/20)* | `0.675` `[0.520, 0.799]` | `0.640` | `0.800` | `0.711` | `0.450` `[0.258, 0.658]` | `0.200` `[0.081, 0.416]` | `0.644` | 11/9/4/16 | 451 |
| `prod_wav2vec2` | `df24_2024_wild` (40, 20/20) | `0.600` `[0.446, 0.737]` | `0.583` | `0.700` | `0.636` | `0.500` `[0.299, 0.701]` | `0.300` `[0.146, 0.519]` | `0.583` | 10/10/6/14 | 846 |
| `prod_wav2vec2` | `UniDataPro UK` (12, 6/6) | `0.333` `[0.138, 0.609]` | `0.000` | `0.000` | `0.000` | `0.333` `[0.097, 0.700]` | `1.000` `[0.610, 1.000]` | `0.000` | 4/2/6/0 | 921 |
| `clovaai/AASIST` *(1.2 MB, MIT)* | `df24_2024_wild` (40, 20/20) | `0.650` `[0.495, 0.779]` | `0.615` | `0.800` | `0.696` | `0.500` `[0.299, 0.701]` | `0.200` `[0.081, 0.416]` | `0.688` | 10/10/4/16 | 1,121 |
| `clovaai/AASIST` | `UniDataPro UK` (12, 6/6) | `0.500` `[0.254, 0.746]` | `0.000` | `0.000` | `0.000` | `0.000` `[0.000, 0.390]` | `1.000` `[0.610, 1.000]` | `0.000` | 6/0/6/0 | 1,032 |
| `W2V2-AASIST` ONNX *(1.21 GB, MIT, `1,371 MB` Peak WS)* | `df24_2024_wild` (40, 20/20) | `0.650` `[0.495, 0.779]` | `0.615` | `0.800` | `0.696` | `0.500` `[0.299, 0.701]` | `0.200` `[0.081, 0.416]` | **`0.753`** | 10/10/4/16 | 1,353 |
| `W2V2-AASIST` ONNX | `UniDataPro UK` (12, 6/6) | `0.500` `[0.254, 0.746]` | `0.000` | `0.000` | `0.000` | `0.000` `[0.000, 0.390]` | `1.000` `[0.610, 1.000]` | **`0.833`** | 6/0/6/0 | 1,328 |
| `W2V2-AASIST` ONNX | `garystafford` test (40, 20/20)* | `0.525` `[0.375, 0.671]` | `0.513` | `1.000` | `0.678` | `0.950` `[0.764, 0.991]` | `0.000` `[0.000, 0.161]` | `0.343` | 1/19/0/20 | 1,358 |
| `AST-ASVspoof5` *(329 MB, BSD-3)* | `df24_2024_wild` (40, 20/20) | `0.425` | `0.435` | `0.500` | `0.465` | `0.650` | `0.500` | `0.416` | 7/13/10/10 | 3,810 |
| `w2v2-ASVSpoof5_TUC-N` *(361 MB, Apache 2.0)* | `df24_2024_wild` (40, 20/20) | `0.500` | `0.500` | `1.000` | `0.667` | `1.000` | `0.000` | `0.715`† | 0/20/0/20 | 831 |

*\*`garystafford` contains a `44.1 kHz` real vs `16 kHz` fake source confound.*  
*†`TUC-N` classifier head is **collapsed** (`lg1 − lg0 = 2.250 ± 0.001`, outputting `~0.905` on every clip).*  
*Robustness summary (`gs_test` + `noise_20db` + `8 kHz`):* Every tested model collapsed under `20 dB` noise and `8 kHz` resampling (`prod_wav2vec2`: `noise rec=0.000`, `8 kHz FPR=0.700–0.900`; `W2V2-AASIST`: `noise/8 kHz FPR=0.950`; `AASIST`: `noise/8 kHz FPR=1.000`).  
*Status:* **FAR from ≥90% target** (gap: **+25–35 pp accuracy**, **−40–50 pp FPR**).

### 2.4 Video — Face-Swap (`VID-SWAP`) & General Manipulation (`VID-GEN`)

| Model (Size, License, Peak RAM) | Dataset (`n`, R/F) | Mode | Acc `[95% CI]` | Prec | Rec | F1 | FPR `[95% CI]` | FNR `[95% CI]` | ROC-AUC | CM (TN/FP/FN/TP) | s/vid |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: |
| `prod_vit_v2` *(12f frame loop)* | Mixed initial (16, 6/10) | Full mean | `0.438` `[0.231, 0.668]` | `1.000` | `0.100` | `0.182` | `0.000` `[0.000, 0.390]` | `0.900` `[0.596, 0.982]` | `0.817` | 6/0/9/1 | 4.5–7.1 |
| `prod_vit_v2` *(YuNet crop)* | Celeb-DF v2 (12, 6/6) | Crop mean | `0.417` | `0.444` | `0.667` | `0.533` | `0.833` | `0.333` | `0.250` | 1/5/2/4 | ~5–7 |
| `VideoMAE-ffc23` *(329 MB, MIT, `798 MB` Peak WS)* | Mixed initial (16, 6/10) | Crop (16f) | `0.688` `[0.444, 0.858]` | `0.857` | `0.600` | `0.706` | `0.167` `[0.030, 0.564]` | `0.400` `[0.168, 0.687]` | `0.800` | 5/1/4/6 | 3.0–5.9 |
| `VideoMAE-ffc23` | `Google DFD` (20, 10/10) | Full (16f) | `0.450` `[0.258, 0.658]` | `0.467` | `0.700` | `0.560` | **`0.800`** `[0.490, 0.943]` | `0.300` `[0.108, 0.603]` | **`0.540`** | 2/8/3/7 | 2.75 |
| `VideoMAE-ffc23` | `Google DFD` (20, 10/10) | Crop (16f) | `0.400` `[0.219, 0.613]` | `0.429` | `0.600` | `0.500` | **`0.800`** `[0.490, 0.943]` | `0.400` `[0.168, 0.687]` | **`0.500`** | 2/8/4/6 | 3.99 |
| `VideoMAE-ffc23` | `Celeb-DF` new (16, 6/10) | Crop (16f) | `0.563` `[0.332, 0.769]` | `0.667` | `0.600` | `0.632` | `0.500` `[0.188, 0.812]` | `0.400` `[0.168, 0.687]` | `0.533` | 3/3/4/6 | 4.46 |
| `VideoMAE-ffc23` | **Combined multi (60, 30/30)** | Full (16f) | `0.567` `[0.441, 0.684]` | `0.571` | `0.533` | `0.552` | `0.400` `[0.246, 0.577]` | `0.467` `[0.302, 0.639]` | `0.647` | 18/12/14/16 | 3.41 |
| `VideoMAE-ffc23` | **Combined multi (60, 30/30)** | Crop (16f) | `0.583` `[0.457, 0.699]` | `0.581` | `0.600` | `0.590` | `0.433` `[0.274, 0.608]` | `0.400` `[0.246, 0.639]` | `0.640` | 17/13/12/18 | 4.13 |

*Status:* **FAR from ≥90% target** (gap: **+34 pp accuracy**, **−33 pp FPR**). **`VID-GEN` has zero baseline yet.**

---

## 3. Main Technical Weaknesses by Task

1. **`IMG-AI` (General AI-Generated Images):**
   - **Texture-smoothing shortcut (blur FPR spike):** `Ateeqq` keeps `AUC ≥ 0.920–0.995` under Gaussian blur while pushing real photo FPR from `0.08 → 0.48` (`r=1.25–1.50`), proving it conflates missing high-frequency detail with AI generation.
   - **Messy web distribution shift:** On Brave-scraped `LuckyCow`, all 3 models collapse (`AUC 0.39–0.55`), likely due to screenshots, heavy re-compression, watermarks, graphic art, and label noise.
   - **Training provenance opacity:** `Ateeqq` does not disclose its 120k training corpus, so overlap with `Parveshiiii` cannot be excluded.
   - **Severe miscalibration:** Softmax outputs cluster near `0.000` and `1.000`; uncalibrated thresholds distort real-world confidence.
   - **Single-model blind spot:** Zero overlap in skill between `IMG-AI` (`Ateeqq`) and `IMG-FACE` (`prod_vit_v2`); using one for both guarantees failure.

2. **`IMG-FACE` (Portrait & Face Manipulation):**
   - **Single-dataset benchmark (`Hemg`, `256×256`):** Missing modern diffusion face-swaps, GAN-v3 portraits, partial edits, and DSLR/phone resolutions.
   - **Crop sensitivity:** Full-image ViT (`prod_vit_v2`) jumps from `FPR=0.04 → 0.28` on tight YuNet face crops (`pad=0.25`) — it relies partly on background/context framing.
   - **Blur sensitivity:** `blur_r=1.5` drops recall from `0.88 → 0.72`.
   - **Upstream `config.json` label swap:** Requires verified override `{0: 'Deepfake', 1: 'Realism'}` and explicit verification on every new checkpoint.

3. **`AUD-SYNTH` (Synthetic / Spoofed Speech):**
   - **Severe domain/accent shift & uncalibrated logit offsets:** `W2V2-AASIST` achieves `AUC=0.833` on `UniDataPro UK` yet outputs `−14.5..−4.3` logits (0% recall at `thr=0.50`), while shifting positive (`+7.8..+10.2`) on `garystafford` (`95%` FPR).
   - **Catastrophic noise & telephony degradation:** All tested checkpoints (`prod_wav2vec2`, `AASIST`, `W2V2-AASIST`, `AST`) collapse under `20 dB` white noise or `8 kHz` narrowband resampling.
   - **Training-set shortcut artifacts:** Classic ASVspoof-LA models overfit to studio mics and vocoders; `garystafford` leaks sample rate (`44.1 kHz` real vs `16 kHz` fake); sparse model cards hide real training distributions.
   - **Extreme bimodal saturation & collapsed heads:** `AST` saturates at `1.0`; `TUC-N` has a dead classifier head (`±0.001` logits).
   - **Generator & speaker variance:** Older TTS (`po/sp`) is caught easily (`100%`), while modern expressive TTS (`ElevenLabs`, `Hume`, unseen UK voices) and certain real speakers (`yt_0012`) fail repeatedly.
   - **Non-speech out-of-distribution risk:** Already mitigated by SecureX's acoustic speech-suitability gate, which must remain active.

4. **`VID-SWAP` (Video Face-Swap) & `VID-GEN` (General Video Manipulation):**
   - **Cross-dataset overfitting:** `VideoMAE-ffc23` overfits to FaceForensics++ (`c23`) actor/encoding cues and collapses to chance (`AUC=0.50–0.54, FPR=0.80`) on Google DFD and unseen Celeb-DF v2 pairs (`AUC=0.533`).
   - **Missing face alignment & blending-boundary focus:** Coarse YuNet bounding-box crops (`pad=0.25`) are not **5-landmark aligned**, and lack explicit frequency/blending-boundary augmentation (unlike **Self-Blended Images / SBI**).
   - **Insufficient temporal modeling:** Current production `prod_vit_v2` evaluates 12 independent still frames with no inter-frame consistency, blink/landmark stability, or optical-flow signals.
   - **Silent test-set blind spot:** Celeb-DF v2 and Google DFD clips have no speech track, leaving audio-visual sync unmeasured.
   - **Dataset leakage risk:** Actor overlap and `YouTube-real` vs `Celeb-synthesis` domain gaps artificially inflate naive video AUCs.

---

## 4. Dataset & Statistical Sample-Size Requirements

### 4.1 Why `n=50` Cannot Certify ≥92% Accuracy

Exact Wilson 95% CI widths prove why larger held-out test sets are mandatory:

| Target Metric | Sample Size | Observed Count | Wilson 95% CI | Decision Meaning |
| :--- | ---: | ---: | :--- | :--- |
| Accuracy `= 92%` | `n = 50` | `46 / 50` | `[0.812, 0.969]` (`±7.8%`) | **Too wide** — could be as low as `81%` |
| Accuracy `= 92%` | `n = 100` | `92 / 100` | `[0.850, 0.959]` (`±5.4%`) | Still below `90%` lower bound |
| Accuracy `= 92%` | `n = 200` | `184 / 200` | `[0.874, 0.950]` (`±3.8%`) | Minimum screening gate |
| Accuracy `= 92%` | `n = 400` | `368 / 400` | `[0.889, 0.943]` (`±2.7%`) | **Does NOT clear `CI_low > 0.90`** |
| Accuracy `= 93%` | **`n = 400`** | `372 / 400` | **`[0.901, 0.951]` (`±2.5%`)** | **Minimum `n=400` count clearing `CI_low > 0.90`** |
| Accuracy `= 92.5%` | `n = 600` | `555 / 600` | `[0.901, 0.944]` (`±2.1%`) | High-confidence sign-off |
| Accuracy `= 94.5%` | `n = 200` | `189 / 200` | `[0.904, 0.969]` (`±3.2%`) | Screening stage only (expand before final acceptance) |
| FPR `= 5%` | `n_real = 25` | `1 / 25` | `[0.007, 0.195]` | Cannot prove `FPR ≤ 10%` |
| FPR `= 5%` | **`n_real = 200`** | `10 / 200` | **`[0.027, 0.090]`** | **Upper 95% CI `< 10%`** |

### 4.2 Required Source-Disjoint Splits Per Task

Every task must keep **strictly disjoint** `train / val (calibration & thresholding) / test (locked final)` splits with **zero** SHA-256 or perceptual (`dHash ≤ 4`) duplicates, **zero** shared speakers/actors/prompts/videos across splits, and **matched resolutions, formats, and sample rates** between Real and Fake:

| Task | Required Generator / Source Diversity | Required Conditions | Min Test Size | Public Candidate Datasets (Verify License First) |
| :--- | :--- | :--- | :--- | :--- |
| **`IMG-AI`** | ≥5 generators: SD 1.5/XL, FLUX.1 (dev + realism), Midjourney v6, DALL-E 3, Imagen/Firefly; matched real photos (COCO/Wikimedia/Unsplash pre-2020) | Raw, JPEG q40/q70, WebP, resize 224/512, blur `r=0.5–2.0`, social-media screenshots, faces vs non-faces | `n ≥ 400` (200R / 200F) across ≥2 external sources | `Zitacron/real-vs-ai-corpus` (CC-BY-4.0, streaming subset), `Sarim-Hash/flux_dev_and_realism_flux`, **GenImage** (SD/MJ/ADM/VQDM), **Chameleon** / **CommunityForensics** |
| **`IMG-FACE`** | StyleGAN2/3, diffusion portraits, face-swap stills (SimSwap/Roop/InSwapper), Photoshop/re-touch edits; matched real portraits across lighting/skin tones | Full portrait, tight crop, JPEG q40, blur `r=1.0`, phone selfie vs studio | `n ≥ 400` (200R / 200F) | **DFD / Celeb-DF extracted stills** (actor-disjoint), **FF++ c23/c40**, **OpenFake / Deepfake-Eval-2024 image subset**, **Hemg** (holdout only) |
| **`AUD-SYNTH`** | Modern TTS/VC: ElevenLabs, OpenAI TTS, XTTS-v2, Bark, Hume, CosyVoice, Tortoise, Seed-VC; diverse real speakers (Indian English, UK, US, EU, regional accents, M/F) | Clean 16/44.1/48 kHz matched, MP3/AAC/Opus codecs, `8 kHz` telephony, SNR `20/10/5 dB` room/babble noise, WhatsApp voice-note re-encode, `1.5–10 s` durations | `n ≥ 400` (200R / 200F), speaker- & source-disjoint | **`Deepfake-Eval-2024-audio`** (MIT, unique stems, SR-balanced), **In-the-Wild** (CC-BY-NC-4.0, eval only), **ASVspoof 5**, **MLAAD** (multilingual), **UniDataPro** (external check) |
| **`VID-SWAP`** | ≥3 distinct pipelines: Celeb-DF v2, Google DFD, FF++ (`Deepfakes/Face2Face/FaceSwap/NeuralTextures`), modern InSwapper/DeepFaceLive | Original + H.264 `CRF 23/32/40`, `360p/720p/1080p`, variable FPS, cropped/re-encoded social video, actor-disjoint real & fake | `n ≥ 200` videos (100R / 100F) across ≥3 sources | **Google DFD**, **Celeb-DF v2** (`Celeb-real` + `Celeb-synthesis`, actor-disjoint), **FF++ c23/c40** (with approved access), **DFDC preview** |
| **`VID-GEN`** | Sora, Kling, Runway Gen-3, Pika, Luma, HunyuanVideo vs real handheld/camera clips | H.264/VP9 re-encodes, short 3–8 s clips, static vs high motion | `n ≥ 200` (100R / 100F) | **GenVideo** / **DeMamba** / **FakeSV** / **Deepfake-Eval-2024 video** *(defer until `VID-SWAP` pipeline works)* |

---

## 5. Promising Model Architectures & Candidates (Not Downloaded Yet)

| Task | Candidate Architecture / Repo | Why Promising | Size / RAM Est. | License & Restrictions | Priority |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`IMG-AI`** | **`Ateeqq/ai-vs-human-image-detector`** *(SigLIP2, already in scratch)* + **Temperature scaling + Blur-gate** | Already `0.920–0.960` acc, `0.957–1.000` AUC on clean FLUX & Parvesh; ~330 ms CPU | `354 MB` disk | **Apache 2.0** | **P1** (zero new downloads) |
| **`IMG-AI`** | **UniversalFakeDetect (CLIP ViT-L/14 linear probe)** or **AIDE / NPR (frequency + semantic)** | Explicitly designed for *cross-generator* generalization (avoids overfitting to one generator) | `~1–900 MB` (or small probe on shared CLIP) | MIT / Apache *(verify checkpoint)* | **P2** |
| **`IMG-AI`** | **SigLIP2 / ConvNeXt-Tiny fine-tune on `Zitacron` CC-BY-4.0 with heavy blur + JPEG augmentation** | Directly fixes the blur-FPR shortcut (`r=1.0–1.5`) and web-compression shift | `~110–350 MB` | Clean commercial (CC-BY-4.0 data) | **P2** |
| **`IMG-FACE`** | **Keep `prod_vit_v2` + validate on cross-dataset portraits**, compare vs **Effort / GenD-CLIP-B** or **SBI EfficientNet-B4** | Separates portrait deepfakes from AI art; SBI targets *general* blending boundaries rather than dataset artifacts | `~75–350 MB` | Check per-repo (SBI = **research-only**) | **P2** |
| **`AUD-SYNTH`** | **`SpeechAntiSpoofingBenchmarks/W2V2-AASIST` ONNX** *(already in scratch)* + **Multi-domain calibration (val-only)** | Best local ranker on `df24` (`0.753`) & `UniDataPro` (`0.833`); non-collapsed logits | `1.21 GB` disk, `1.37 GB` Peak WS | **MIT** | **P1** (already cached) |
| **`AUD-SYNTH`** | **`lab260/AASIST4`** (`w2v-bert-2.0` + AASIST4) — *check license compatibility first!* | Published **`0.98%` EER In-the-Wild**, `10.34%` ASVspoof5, `4.51%` VoiceWukong (far better than `W2V2-AASIST`'s `11.2%` ITW) | **`2.22 GB` disk**, ~`2.5–3.5 GB` RAM est. | **`cc-by-nc-4.0`** *(non-commercial only)* | **P1/P2** (if NC ok for academic/hackathon use) |
| **`AUD-SYNTH`** | **`SpeechAntiSpoofingBenchmarks/DF_Arena_500M_V_1` / `MMS-300M-AntiDeepfake`** or **RawBoost-augmented WavLM-Large** | Multilingual & codec-augmented SSL backbones targeting modern TTS/VC and Indian/non-US accents | `~1.2–2.0 GB` disk | Verify per-repo license | **P2** |
| **`AUD-SYNTH`** | **Fine-tune / LoRA WavLM-base or XLS-R on balanced SR-matched data with RawBoost + RIR + 8 kHz + MP3/Opus aug** | Directly addresses `20 dB` noise, `8 kHz` telephony, and unseen-accent gaps | `~360 MB–1.2 GB` | Clean (depends on dataset) | **P3** |
| **`VID-SWAP`** | **`mapooon/SelfBlendedImages` (SBI, EfficientNet-B4)** *(aligned 5-landmark crops via YuNet landmarks!)* | Published **`92.9–93.8%` Celeb-DF AUC** zero-shot from FF++ — specifically solves cross-dataset face-swap overfitting! | **`~70 MB` disk**, fast CPU (~`1–2 s/vid`) | **Research-only** *(commercial needs author license)* | **P1** |
| **`VID-SWAP`** | **`FTIMSDeepFake/deepfake-video-detector`** (`backbone.onnx` + `temporal.onnx`, EfficientNet-B4 + Bi-LSTM w/ attention) | True lightweight **temporal** model (`74.4 MB` ONNX total, CPU-friendly via `onnxruntime`) | **`74.4 MB` disk**, ~`500–900 MB` RAM est. | **Research-only** (FF++ c23) | **P1** |
| **`VID-SWAP`** | **`HoopitAI/video-deepfake-detection-GenD_CLIP_L_14_FF`** *(MIT, LayerNorm-tuned CLIP-L/14)* | Published `94.26%` Video AUROC, `87.56%` Acc on FF++ with hyperspherical generalization | **`1.16 GB` disk**, ~`1.6–2.0 GB` RAM est. | **MIT** | **P2** |
| **`VID-SWAP`** | **5-landmark YuNet alignment + SBI-style crop preprocessing** *(upgrade to `quality_agent.py`)* | YuNet ONNX **already outputs 5 facial landmarks** (`d[4:14]`) — enables true aligned face crops with `0 MB` extra! | **`0 MB` disk** | **MIT** (already installed) | **P1** |
| **`VID-GEN`** | **Defer until `VID-SWAP` passes acceptance**; later evaluate lightweight CLIP/temporal-flicker probes | Avoids scope creep while core PS-CYBER-02 face-swap accuracy is below 60% | TBD | TBD | **P4** |

> **Hardware Budget Check:** Total disk even if testing **SBI (`70 MB`) + FTIMSDeepFake (`74 MB`) + W2V2-AASIST (cached) + Ateeqq (cached)** is `< 2 GB` extra. Only `AASIST4` (`2.22 GB`) and `GenD_CLIP` (`1.16 GB`) are medium-sized, and **every candidate remains isolated in scratch** until passing acceptance criteria.

---

## 6. Prioritized Experiment Plan

### Phase 0 — Dataset Expansion & Clean Lockbox Construction *(Mandatory First Step)*
1. Build locked `val` and `test` manifests (`CSV` + `SHA-256` + `dHash` dedup report) meeting Section 4.2 minimum sizes:
   - **`IMG-AI`**: Expand `FLUX.1`, `Zitacron` (`SD`/`MJ`/`DALL-E`/`real`), matched resolutions `512×512` + realistic degradations (`JPEG q40`, `blur r=1.0/1.5`, `resize 224`). Separate clean-photo vs noisy-web subsets.
   - **`IMG-FACE`**: Expand actor-disjoint portrait manipulation stills (`n ≥ 200–400`) covering modern swaps + GANs + re-encoding.
   - **`AUD-SYNTH`**: Expand `Deepfake-Eval-2024-audio` (`196` real / `161` fake unique stems already verified available!), add `In-the-Wild` (eval-only, NC) & `UniDataPro` accents, plus controlled `noise 20/10 dB`, `8 kHz` telephony, and `Opus/MP3` transforms. Ensure **100% sample-rate balance**.
   - **`VID-SWAP`**: Expand to `n ≥ 100–200` actor-disjoint clips across **Google DFD**, **Celeb-DF v2** (`Celeb-real` vs `Celeb-synthesis` reported separately from `YouTube-real`!), and a third source (`UADFV` or approved FF++).

### Phase 1 — High-ROI, Low-Disk Candidate Screening *(Eval-Only)*
1. **`VID-SWAP` (highest gap from target):** Extract 5-landmark aligned `224×224` face crops directly from existing YuNet ONNX (`0 MB`), then benchmark **SBI EfficientNet-B4** (`~70 MB`) and **`FTIMSDeepFake` ONNX** (`74.4 MB`) on the expanded `VID-SWAP` test lockbox. Measure full-frame vs aligned-crop, CPU time, and Peak WS RAM.
2. **`IMG-AI` (closest to target):** Measure `Ateeqq` Peak WS RAM + test **val-only** temperature scaling and **Laplacian-sharpness blur gating** (`Inconclusive` when blurry) on the expanded `IMG-AI` lockbox. Also test **UniversalFakeDetect** / **CLIP-L linear probe** on noisy web images (`LuckyCow`) to verify whether cross-generator recall improves.
3. **`AUD-SYNTH` (hardest gap):**
   - Test **val-only** logit calibration / temperature scaling on cached `W2V2-AASIST` ONNX across `df24` + `In-the-Wild` + `UniDataPro` + `noise/8 kHz` (report both raw `thr=0.50` and val-calibrated threshold — never tune on test!).
   - Verify license acceptability (`cc-by-nc-4.0` for hackathon/research) before testing **`lab260/AASIST4`** (`2.22 GB`) on CPU; measure inference time and Peak WS RAM.
   - Check **`MMS-300M-AntiDeepfake`** / **`DF_Arena_500M`** arena metadata & licenses for multi-accent/Indian-English coverage.

### Phase 2 — Robustness & Selective Abstention Optimization *(Val-Only)*
- For every model scoring `ROC-AUC ≥ 0.90` on val, evaluate **Platt / temperature scaling** (target `ECE < 0.05`) and **selective `(low, high)` Inconclusive band** chosen solely on `val`.
- Measure **Coverage** vs **Decided Accuracy / FPR / FNR** separately on `clean`, `compressed`, `blurred`, `noisy`, and `8 kHz` test slices. Never inflate accuracy by hiding low coverage — report coverage prominently beside every selective metric.

### Phase 3 — Targeted Fine-Tuning / Augmentation *(Only If Pretrained Candidates Miss ≥90%)*
- **`IMG-AI`**: Lightweight head/LoRA fine-tuning of SigLIP2 or ConvNeXt-Tiny on `Zitacron` (CC-BY-4.0) with **blur (`r=0.5–2.0`), JPEG (`q30–80`), resize, and screenshot augmentation** specifically to eliminate the blur-FPR shortcut.
- **`AUD-SYNTH`**: RawBoost + RIR + phone-codec (`8 kHz`, Opus/AMR/MP3) + multi-accent augmentation on an SSL backbone (e.g., XLS-R / WavLM) — only feasible if pretrained `AASIST4`/Arena candidates still fail noise/telephony on CPU (training requires cloud GPU; do not run heavy training on the i5-1334U CPU).
- **`VID-SWAP`**: Keep aligned-crop SBI / `GenD` evaluation; only train/adapt if cloud GPU is used and research-only dataset licenses allow.

### Phase 4 — Final Locked Sign-Off & Staged Integration *(Requires Explicit User Approval)*
- Run full end-to-end verification on locked test sets, update `TEST_RESULTS.md` and `README.md`, fix `Organika` license metadata (`config.py:90`), run `pytest test_securex_suite.py`, live Chrome walkthrough, and confirm PostgreSQL integrity.

---

## 7. Explicit Acceptance Criteria Before Production Integration

A candidate model may be promoted to SecureX production **ONLY** when **ALL** gates below pass on a **locked, source-disjoint, duplicate-free test set** (with thresholds chosen strictly on `val`):

| Gate | Requirement |
| :--- | :--- |
| **1. Accuracy & Balance** | Engineering objective: **observed Accuracy ≥ 92%**. Statistical claim above 90%: **Wilson 95% CI lower bound `> 0.9000`** (e.g., `372/400 = 93.0%` passes `[0.9007, 0.9511]`; `368/400 = 92.0%` does **not** pass `[0.8892, 0.9428]`). Also **Precision ≥ 90%**, **Recall ≥ 90%**, **FPR ≤ 10%**, **FNR ≤ 10%**, and **ROC-AUC ≥ 0.90** on ≥2 independent source datasets (reported separately, never pooled only). |
| **2. Selective Abstention Honesty** | If using an `Inconclusive` band to reach ≥90% decided accuracy, report **Coverage** explicitly (target **≥ 85% coverage** on clean in-scope media; graceful degradation to `Inconclusive` on low-quality/out-of-domain media). |
| **3. Calibration & Uncertainty** | Validate probability calibration (`ECE` & Brier score) on held-out `val/test`. Otherwise, display scores explicitly as **uncalibrated model scores**. |
| **4. Sample-Size Rigor** | Final locked test set `n ≥ 400` images/audio (`200R/200F`); **`n=200` videos is an initial screening stage only** and must be expanded before final acceptance. Report Wilson 95% CIs for **accuracy, FPR, and FNR**, confusion matrices, and zero cross-split SHA-256 / `dHash ≤ 4` / speaker / actor leakage. |
| **5. Robustness Reporting** | Measured separately on: clean, JPEG/re-encoded, resized, blurred (images); clean, MP3/Opus, `8 kHz`, `20 dB` noise (audio); clean, `CRF 32`, low-res (video). Known failure modes gated to `Inconclusive` and disclosed in UI. |
| **6. No Collapsed / Inverted Logits** | Verify class-index mapping (`id2label`), logit standard deviation (non-collapsed), and score polarity against known ground-truth samples before integration. |
| **7. Hardware Feasibility** | CPU-only (`i5-1334U`, 16 GB RAM): Peak RSS **≤ 4.0 GB** per loaded worker (total backend comfortably `< 6 GB`), single-item latency **≤ 1.5 s** (image), **≤ 3 s** (audio), **≤ 10 s** (video). Total production model cache well within 16 GB budget. |
| **8. License Compliance** | Verified SPDX license in `config.py` matches upstream model card and training data terms. **Research-only / non-commercial weights (`cc-by-nc`, `SBI`, `FF++`-derived `FTIMSDeepFake`, `lab260/AASIST4`) are approved for isolated academic evaluation only — NOT for production integration or redistribution without commercial licensing.** |
| **9. Preservation & Regression** | Existing `pytest test_securex_suite.py` passes, all original SecureX features (auth, Privacy Gate, URL/message/email, Awareness, PDF export) work, and PostgreSQL records remain untouched. |

---

## 8. Original Immediate Next Step (Superseded by Section 9)

The following was the pre-review proposal for **Phase 0 + Phase 1 (eval-only, isolated outside production)**:
1. Expand the locked source-disjoint evaluation datasets (`IMG-AI` `n=400`, `AUD-SYNTH` `n=400` SR-balanced, `VID-SWAP` `n=100+` multi-source).
2. Add 5-landmark YuNet crop extraction in scratch and benchmark **SBI EfficientNet-B4 (`~70 MB`)** + **`FTIMSDeepFake` ONNX (`74.4 MB`)** for `VID-SWAP`.
3. Test val-only calibration + blur gating on **`Ateeqq`** (`IMG-AI`) and val-only calibration on **`W2V2-AASIST` ONNX** (`AUD-SYNTH`), while confirming whether `cc-by-nc-4.0` weights (`lab260/AASIST4`) are acceptable for evaluation under your hackathon/research rules.

## 9. IMG-AI Candidate and Training-Data Audit

### Existing candidate evaluation

The prior Phase B image report, machine-readable results, and candidate weights were found in the isolated scratch cache. No candidate has been promoted to production.

- **Smaug** (`Apache-2.0`, 877,599,816-byte weight file; base model `EmbeddingGemma-2`, also identified as Apache-2.0) reached `98%` accuracy on the `n=50` FLUX splits, but their Wilson lower bounds were `0.8950` and `0.8654`. On `julienlucas_100_m512`, accuracy was `0.8900`, recall `0.8600`, and FNR `0.1400`. On the independent `LuckyCow` web split (`n=40`), accuracy was `0.6750` `[0.5202, 0.7992]`, recall `0.4000`, FNR `0.6000`, and AUC `0.7550`. CPU inference was `4.5-5.4 s/image` with about `2.39 GB` peak working set. It fails the engineering and statistical gates, as well as the image-latency target. The model card does not identify its training corpus.
- **Ateeqq** (`Apache-2.0`, 371,567,992-byte weight file) reached `0.7533-0.7700` accuracy on the `julienlucas_300` split, with FPR `0.2933-0.3333`; under blur, accuracy was `0.6700` and FPR `0.5533`. Its model card does not identify its reported 120k-example training corpus, so training overlap cannot be ruled out.
- **Organika/sdxl-detector** is tagged `cc-by-nc-3.0` upstream and fails cross-source tests; it is not eligible for production. The `prithivMLmods` 3-class candidate has collapsed FPR on the general-image splits. The current production ViT is not a validated general AI-image detector.
- The Phase B report records **zero candidates** passing the complete gate. The detailed per-split results and confidence intervals remain in the Phase B report and JSON in the isolated scratch directory; the evaluation artifacts are not a new independent test run in this follow-up.

### Dataset suitability and decision

The local image manifests contain 465 samples total: 50 validation/calibration samples and 415 held-out samples across three source groups (300 `julienlucas`, 75 FLUX, 40 `LuckyCow`). They are evaluation data, not a training split; the FLUX rows are marked `unspecified_hf_research`. The manifests do not label general image categories such as logos, illustrations, paintings, products, or landscapes. The Phase A integrity summary also records near-duplicate matches that need resolution before claiming fully duplicate-free splits.

The follow-up inventory covers **1,033 local image files**: 515 general-image task records and 518 portrait/face-manipulation records. This includes 866 Phase A images and 167 repository evaluation/integration images. The 165-row Phase 0 manifest is a historical index into Phase A, not additional data; every Phase 0 assignment matches its Phase A assignment. All 1,033 paths exist, their recorded SHA-256 values were checked, and no exact duplicate hashes were found across this inventory. The previously reported near-duplicate pairs remain unresolved, so this is not a claim that the splits are near-duplicate-free.

No image is training-eligible: the general-image files are reserved validation, locked-test, or external-evaluation samples; the remaining files are portrait/face-manipulation data or integration samples, not general AI-generation training examples, and/or lack verified training rights. The per-image inventory (including task-specific labels, split, provenance/rights notes, hash, and exact-duplicate group size) and the dataset-level rights ledger are in the isolated research scratch directory under `dataset_audit\per_image_manifest.csv` and `dataset_audit\dataset_rights_manifest.csv`. The numeric dataset counts in the rights ledger total 1,033; its separate Phase 0 row is explicitly marked as an overlapping index and is not included in that total.

The public [Zitacron Real vs AI Corpus](https://huggingface.co/datasets/Zitacron/real-vs-ai-corpus) advertises an approximately 1.8 TB corpus. Its exposed row schema contains image, binary label, source dataset, and source license, but no category label, generator field, or locked validation/test split. Its dataset card is not sufficient evidence to certify every upstream image's rights or to prove generator-disjoint partitions:

- The listed [DiffusionDB 10k subset](https://huggingface.co/datasets/svjack/diffusiondb_random_10k) has no SPDX license metadata in its own repository card (which says more information is needed).
- [FLUX-Reason-6M](https://huggingface.co/datasets/LucasFang/FLUX-Reason-6M) is described as generated with FLUX.1-dev, whose [upstream model page](https://huggingface.co/black-forest-labs/FLUX.1-dev) specifies a non-commercial license; the dataset's Apache-2.0 tag does not resolve that image-rights discrepancy.
- [AbstractPhil's synthetic-character images](https://huggingface.co/datasets/AbstractPhil/synthetic-characters) are tagged MIT and described as FLUX Schnell outputs, but cover a narrow character/fashion/portrait domain and do not supply matched genuine categories for a general detector.

**Decision:** no capped subset has yet been proven to satisfy the requested legal provenance, category balance, and source/generator separation. In accordance with the approval condition, no external training data was downloaded, no model was trained, and no experimental prediction head was created. The supplied solar-energy logo bytes were not found in the repository or evaluation cache, so that exact smoke test remains unavailable; a synthetic fixture is not a substitute.

### Current SecureX status

The general AI-image validation gate remains disabled. The portrait-manipulation model remains a separate capability and is not treated as a general AI-image detector. No production model, authentication, database schema, audio/video behavior, or existing analysis records were changed during this audit. Production integration remains blocked until a rights-cleared, category-labelled training/calibration dataset and genuinely independent, source/generator-disjoint locked tests are available and a candidate passes every acceptance gate.
