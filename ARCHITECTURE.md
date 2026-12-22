# SecureX Architecture (PS-CYBER-02 Enhanced)

## High-Level System Diagram

```mermaid
flowchart TD
    UI["Existing SecureX Frontend (HTML/CSS/JS :5500)"] -->|"JWT + REST JSON"| API["FastAPI Backend (main.py :8000)"]
    UI -->|"JWT + Multipart Upload + Consent"| MEDIA_API["Media Routes (/media/*)"]

    subgraph Legacy["Preserved Legacy Cyber Pipeline"]
        API --> AUTH["auth_routes.py + auth.py (bcrypt + JWT)"]
        API --> PRIV["privacy_engine.py (PII Redaction Gate)"]
        PRIV --> NLP["nlp_engine.py (detector.py + Local Joblib ML)"]
        NLP --> AWARE["analysis_routes.py (/analysis/awareness)"]
    end

    subgraph Agentic["PS-CYBER-02 Agentic AI Media Pipeline"]
        MEDIA_API --> SEC["file_security.py (Magic Bytes + Size + UUID + SHA-256)"]
        SEC --> ORCH["MediaOrchestrator (Sequential CPU Workflow)"]
        ORCH --> Q["MediaQualityAgent (Sharpness / Blockiness / SNR / Faces)"]
        ORCH --> P["ProvenanceAgent (EXIF / PNG Info / C2PA Header Check)"]
        ORCH --> IMG["ImageAnalysisAgent (ViT-base + Face Crop + Saliency)"]
        ORCH --> AUD["AudioAnalysisAgent (Wav2Vec2-base + 16kHz Windows)"]
        ORCH --> VID["VideoAnalysisAgent (OpenCV Frames + FFmpeg Audio + AV Heuristic)"]
        Q --> EV["EvidenceReportAgent (Thresholding + Contradiction Check)"]
        P --> EV
        IMG --> EV
        AUD --> EV
        VID --> EV
        EV --> PDF["report_pdf.py (ReportLab PDF Export)"]
        SEC -.->|"finally: safe_delete_file()"| DEL["Immediate Temp File Deletion"]
    end

    AUTH --> DB["PostgreSQL (securex_db)"]
    NLP --> DB
    AWARE --> DB
    EV --> DB
```

## Database Tables (PostgreSQL `securex_db`)

### Preserved Original Tables (untouched data)
- `users` — Registered accounts (`id`, `email`, `password_hash`, `created_at`)
- `analyses` — Private sanitized text/URL/email risk analyses
- `awareness_patterns` — Anonymous community threat counters

### Added PS-CYBER-02 Tables (created safely via `migrate_db.py`)
- `media_analyses` — Metadata & assessment summaries only (NEVER raw media bytes)
- `detector_results` — Separate per-agent/per-model uncalibrated scores & statuses
- `media_evidence` — Structured indicators, warnings, contradictions, limitations
- `model_evaluations` — Robustness evaluation metrics across degradations

## Design & Honesty Principles

1. **CPU-First Hardware Compatibility**: Sequential orchestration avoids running multiple heavy models concurrently on 16 GB RAM laptops (Intel i5-1334U / Iris Xe).
2. **No Fabricated Results**: Missing checkpoints return `Model unavailable`; uncertain scores return `Inconclusive`; saliency overlays are computed from actual PyTorch input gradients.
3. **Uncalibrated vs Calibrated Scores**: All softmax outputs are explicitly tagged `score_is_calibrated = false`.
4. **Modality Separation**: URL risk scores, text ML scores, image ViT scores, and audio Wav2Vec2 scores are never averaged together as the same mathematical quantity.
5. **Privacy-First Media Handling**: Raw uploads require explicit consent, use randomized UUID filenames inside isolated `backend/tmp_media/`, are deleted immediately after inference, and never enter PostgreSQL or public awareness updates.
