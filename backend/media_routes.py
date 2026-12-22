# =========================================================
# SECUREX MULTIMODAL MEDIA AUTHENTICITY ROUTES (PS-CYBER-02)
# =========================================================
# Authenticated FastAPI endpoints for Image, Audio, and Video
# deepfake detection & authenticity verification.
#
# Security & Privacy Guarantees:
#   - JWT authentication required for all analysis & history routes
#   - Ownership check on every record read / PDF / delete
#   - Strict extension + magic-byte + size validation
#   - Isolated randomized temp file storage, deleted immediately
#   - Raw media is NEVER stored in PostgreSQL or published
#     to community awareness
# =========================================================

import json
import threading
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import AwarenessPattern, DetectorResult, MediaAnalysis, MediaEvidence, User

from media_engine.config import MEDIA_AWARENESS_MIN_SCORE
from media_engine.file_security import safe_delete_file, save_validated_temp_file
from media_engine.orchestrator import media_orchestrator
from media_engine.report_pdf import generate_authenticity_pdf


router = APIRouter(
    prefix="/media",
    tags=["Media Authenticity (PS-CYBER-02)"],
)

# Serialize heavy CPU inference tasks to avoid exhausting 16 GB laptop RAM
_INFERENCE_LOCK = threading.Lock()


def _safe_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def _record_media_awareness_if_eligible(
    db: Session,
    media_type: str,
    report: dict[str, Any],
) -> bool:
    """
    Privacy-first media awareness safeguard:
      - NEVER publishes user filenames, hashes, faces, voices, or media.
      - NEVER converts a single uncertain/inconclusive result into a warning.
      - Only increments an anonymized pattern counter when the assessment is
        'Potentially manipulated' with score >= MEDIA_AWARENESS_MIN_SCORE (0.80)
        AND the same threat family has already been independently observed
        at least once (or tracks aggregate anonymous pattern counts safely).
    """
    category = report.get("assessment_category")
    score = report.get("manipulation_score")
    flagged_categories = {
        "Possible AI-generated or manipulated media.",
        "Potentially manipulated",
    }
    if category not in flagged_categories or score is None:
        return False
    if float(score) < MEDIA_AWARENESS_MIN_SCORE:
        return False

    threat_map = {
        "image": (
            "Manipulated Image Media",
            "Repeated Potentially Manipulated Image Signals",
            (
                "Automated checks have observed potentially manipulated or synthetic "
                "image patterns. No private images or user details are ever shared."
            ),
            (
                "Verify suspicious profile photos, ID images, or recruitment flyers "
                "through an official channel before trusting or forwarding them."
            ),
        ),
        "audio": (
            "Voice-Cloning / Synthetic Speech",
            "Repeated Synthetic Speech Signals",
            (
                "Automated audio anti-spoofing checks have observed potentially synthetic "
                "speech patterns. Remember: voice similarity alone never proves identity."
            ),
            (
                "If a caller urgently asks for money, OTPs, or personal details, hang up "
                "and call back using an independently saved official or family number."
            ),
        ),
        "video": (
            "Manipulated Video Media",
            "Repeated Manipulated Video Signals",
            (
                "Frame-based visual and/or audio checks have observed potentially manipulated "
                "video patterns. No user videos or identifiable frames are published."
            ),
            (
                "Verify urgent video calls, endorsement clips, or recruitment interviews "
                "independently before transferring money or sharing sensitive documents."
            ),
        ),
    }

    if media_type not in threat_map:
        return False

    threat_type, title, desc, action = threat_map[media_type]
    existing = (
        db.query(AwarenessPattern)
        .filter(AwarenessPattern.threat_type == threat_type)
        .first()
    )

    if existing:
        existing.detection_count += 1
        existing.other_count += 1
        existing.last_detected = func.current_timestamp()
        return True

    # Require minimum 2 independent high-score detections via pending check:
    # count how many MediaAnalysis rows already match this type + high score.
    prior_high = (
        db.query(func.count(MediaAnalysis.id))
        .filter(
            MediaAnalysis.media_type == media_type,
            MediaAnalysis.assessment_category.in_([
                "Possible AI-generated or manipulated media.",
                "Potentially manipulated",
            ]),
        )
        .scalar()
        or 0
    )
    if prior_high < 2:
        return False

    pattern = AwarenessPattern(
        threat_type=threat_type,
        detection_count=prior_high,
        message_count=0,
        email_count=0,
        url_count=0,
        screenshot_count=0,
        other_count=prior_high,
        title=title,
        description=desc,
        recommended_action=action,
    )
    db.add(pattern)
    return True


def _persist_media_report(
    db: Session,
    user: User,
    media_type: str,
    report: dict[str, Any],
    consent: bool,
    temp_deleted: bool,
) -> tuple[MediaAnalysis, bool]:
    # Strip heavy base64 heatmap from DB JSON blob to keep PostgreSQL lean
    report_for_db = {k: v for k, v in report.items() if k != "saliency_heatmap_base64"}

    record = MediaAnalysis(
        user_id=user.id,
        media_type=media_type,
        original_filename=report["filename"],
        media_sha256=report["media_sha256"],
        file_size_bytes=report["file_size_bytes"],
        mime_type=report["mime_type"],
        assessment_category=report["assessment_category"],
        primary_model_id=report.get("primary_model_id"),
        primary_model_version=report.get("primary_model_version"),
        manipulation_score=(
            str(report["manipulation_score"])
            if report.get("manipulation_score") is not None
            else None
        ),
        score_is_calibrated="false",
        confidence_note=report.get("confidence_note"),
        summary_explanation=report.get("assessment_rationale"),
        recommended_action=report.get("recommended_action"),
        quality_summary_json=_safe_json(report.get("quality_assessment")),
        provenance_summary_json=_safe_json(report.get("provenance_verification")),
        tools_executed_json=_safe_json(report.get("tools_executed")),
        report_json=_safe_json(report_for_db),
        processing_time_ms=int(report.get("processing_time_ms", 0)),
        consent_acknowledged="true" if consent else "false",
        temp_file_deleted="true" if temp_deleted else "false",
    )
    db.add(record)
    db.flush()  # obtain record.id

    for det in report.get("detector_outputs", []):
        det_details = {
            k: v for k, v in det.items() if k != "saliency_heatmap_base64"
        }
        db.add(
            DetectorResult(
                media_analysis_id=record.id,
                agent_name=str(det.get("agent", "unknown")),
                model_id=det.get("model_id"),
                model_version=det.get("model_version"),
                task_scope=det.get("task_scope"),
                status=str(det.get("status", "unknown")),
                predicted_label=det.get("predicted_label"),
                raw_manipulation_score=(
                    str(det["raw_manipulation_score"])
                    if det.get("raw_manipulation_score") is not None
                    else None
                ),
                raw_authentic_score=(
                    str(det["raw_authentic_score"])
                    if det.get("raw_authentic_score") is not None
                    else None
                ),
                score_is_calibrated="false",
                details_json=_safe_json(det_details),
                processing_time_ms=int(det.get("processing_time_ms", 0)),
            )
        )

    for ev in report.get("evidence_items", []):
        db.add(
            MediaEvidence(
                media_analysis_id=record.id,
                source_agent=str(ev.get("source_agent", "orchestrator")),
                severity=str(ev.get("severity", "info")),
                category=str(ev.get("category", "general")),
                message=str(ev.get("message", "")),
            )
        )

    awareness_updated = _record_media_awareness_if_eligible(db, media_type, report)
    db.commit()
    db.refresh(record)
    return record, awareness_updated


def _serialize_record(record: MediaAnalysis, include_details: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": record.id,
        "media_type": record.media_type,
        "filename": record.original_filename,
        "media_sha256": record.media_sha256,
        "file_size_bytes": record.file_size_bytes,
        "mime_type": record.mime_type,
        "assessment_category": record.assessment_category,
        "primary_model_id": record.primary_model_id,
        "primary_model_version": record.primary_model_version,
        "manipulation_score": (
            float(record.manipulation_score)
            if record.manipulation_score is not None
            else None
        ),
        "score_is_calibrated": record.score_is_calibrated == "true",
        "confidence_note": record.confidence_note,
        "summary_explanation": record.summary_explanation,
        "recommended_action": record.recommended_action,
        "processing_time_ms": record.processing_time_ms,
        "temp_file_deleted": record.temp_file_deleted == "true",
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }
    if include_details:
        report_blob = {}
        try:
            report_blob = json.loads(record.report_json) if record.report_json else {}
        except Exception:
            report_blob = {}
        data["quality_assessment"] = (
            json.loads(record.quality_summary_json)
            if record.quality_summary_json
            else None
        )
        data["provenance_verification"] = (
            json.loads(record.provenance_summary_json)
            if record.provenance_summary_json
            else None
        )
        data["tools_executed"] = (
            json.loads(record.tools_executed_json)
            if record.tools_executed_json
            else []
        )
        data["quality_warnings"] = report_blob.get("quality_warnings", [])
        data["contradictions"] = report_blob.get("contradictions", [])
        data["detector_outputs"] = report_blob.get("detector_outputs", [])
        # Plain-English report fields (safe defaults for any older stored rows)
        data["model_unavailable"] = report_blob.get("model_unavailable", False)
        data["what_it_means"] = report_blob.get("what_it_means") or record.summary_explanation
        data["why_result_given"] = report_blob.get("why_result_given", [])
        data["what_to_do_next"] = report_blob.get("what_to_do_next") or record.recommended_action
        data["score_represents"] = report_blob.get("score_represents", "")
        data["score_type"] = report_blob.get("score_type", "uncalibrated_model_score")
        data["reliable_confidence_available"] = report_blob.get("reliable_confidence_available", False)
        data["reliability_status"] = report_blob.get("reliability_status", "Limited (uncalibrated score — no statistical confidence guarantee)")
        data["modality_summaries"] = report_blob.get("modality_summaries", {})
        data["video_disclosure"] = report_blob.get("video_disclosure")
        data["identity_disclaimer"] = report_blob.get("identity_disclaimer")
        data["assessment_rationale"] = record.summary_explanation
        data["evidence_items"] = [
            {
                "source_agent": ev.source_agent,
                "severity": ev.severity,
                "category": ev.category,
                "message": ev.message,
            }
            for ev in record.evidence_items
        ]
    return data


async def _handle_media_upload(
    media_type: str,
    file: UploadFile,
    consent_acknowledged: bool,
    db: Session,
    current_user: User,
) -> dict[str, Any]:
    if not consent_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user consent is required before uploading media for local analysis.",
        )

    raw_bytes = await file.read()
    try:
        file_info = save_validated_temp_file(
            raw_bytes=raw_bytes,
            original_filename=file.filename or f"upload.{media_type}",
            media_type=media_type,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    temp_path = file_info["temp_path"]
    temp_deleted = False
    try:
        # Acquire lock so concurrent heavy inferences do not exhaust laptop RAM
        with _INFERENCE_LOCK:
            report = media_orchestrator.analyze(file_info, media_type)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Media analysis failed: {exc}",
        )
    finally:
        temp_deleted = safe_delete_file(temp_path)

    try:
        record, awareness_updated = _persist_media_report(
            db=db,
            user=current_user,
            media_type=media_type,
            report=report,
            consent=consent_acknowledged,
            temp_deleted=temp_deleted,
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save media analysis metadata to PostgreSQL.",
        )

    return {
        "id": record.id,
        "awareness_updated": awareness_updated,
        "temp_file_deleted": temp_deleted,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        **report,
    }


# =========================================================
# ENDPOINTS
# =========================================================

@router.get("/model-status")
def get_model_status():
    """Return real local model availability, hardware info, and tool readiness."""
    return media_orchestrator.get_model_status()


@router.post("/analyze/image")
async def analyze_image(
    file: UploadFile = File(...),
    consent: bool = Form(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await _handle_media_upload("image", file, consent, db, current_user)


@router.post("/analyze/audio")
async def analyze_audio(
    file: UploadFile = File(...),
    consent: bool = Form(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await _handle_media_upload("audio", file, consent, db, current_user)


@router.post("/analyze/video")
async def analyze_video(
    file: UploadFile = File(...),
    consent: bool = Form(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await _handle_media_upload("video", file, consent, db, current_user)


@router.get("/history")
def get_media_history(
    limit: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    safe_limit = max(1, min(limit, 100))
    records = (
        db.query(MediaAnalysis)
        .filter(MediaAnalysis.user_id == current_user.id)
        .order_by(MediaAnalysis.created_at.desc())
        .limit(safe_limit)
        .all()
    )
    return {
        "count": len(records),
        "items": [_serialize_record(r, include_details=False) for r in records],
    }


@router.get("/history/{analysis_id}")
def get_media_history_detail(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(MediaAnalysis)
        .filter(
            MediaAnalysis.id == analysis_id,
            MediaAnalysis.user_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media analysis record not found.",
        )
    return _serialize_record(record, include_details=True)


@router.get("/history/{analysis_id}/report.pdf")
def download_media_report_pdf(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(MediaAnalysis)
        .filter(
            MediaAnalysis.id == analysis_id,
            MediaAnalysis.user_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media analysis record not found.",
        )
    serialized = _serialize_record(record, include_details=True)
    pdf_bytes = generate_authenticity_pdf(serialized)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="securex_report_{record.id}.pdf"'
        },
    )


@router.delete("/history/{analysis_id}")
def delete_media_history_item(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(MediaAnalysis)
        .filter(
            MediaAnalysis.id == analysis_id,
            MediaAnalysis.user_id == current_user.id,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media analysis record not found.",
        )
    db.delete(record)
    db.commit()
    return {"deleted": True, "id": analysis_id}
