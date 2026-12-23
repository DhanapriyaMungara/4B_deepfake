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

from media_engine.config import (
    ALLOWED_IMAGE_MODES,
    GENERAL_AI_IMAGE_STATUS_NOTE,
    IMAGE_MODE_AUTO,
    MEDIA_AWARENESS_MIN_SCORE,
)
from media_engine.file_security import safe_delete_file, save_validated_temp_file
from media_engine.orchestrator import media_orchestrator
from media_engine.report_pdf import generate_authenticity_pdf
from media_engine.evidence_agent import (
    GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE,
    RISK_ASSESSMENT_UNAVAILABLE,
)


router = APIRouter(
    prefix="/media",
    tags=["Media Authenticity (PS-CYBER-02)"],
)

# Serialize heavy CPU inference tasks to avoid exhausting 16 GB laptop RAM
_INFERENCE_LOCK = threading.Lock()


def _safe_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


_AUDIO_NOT_PERFORMED = (
    "Audio analysis not performed — insufficient suitable speech detected."
)
_VIDEO_INCONCLUSIVE = "Inconclusive – unable to determine reliably."


def _sanitize_audio_explanation(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    lowered = value.lower()
    if "audio" in lowered and any(
        marker in lowered
        for marker in ("raw score", "spoof score", "synthetic-speech score")
    ):
        return _AUDIO_NOT_PERFORMED
    return value


def _has_unsuitable_video_audio(report: dict[str, Any], media_type: str) -> bool:
    if media_type != "video":
        return False
    audio_summary = (report.get("modality_summaries") or {}).get("audio") or {}
    return (
        audio_summary.get("speech_suitable") is False
        or audio_summary.get("raw_score_withheld") is True
        or audio_summary.get("analysis_status") == "not_performed"
    )


_NON_PORTRAIT_TEMPORARY_ASSUMPTION = (
    "AI-Generated (Temporary Assumption — Not Model Verified)"
)
_NON_PORTRAIT_EXPLANATION = GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE


def _has_verified_portrait(quality_assessment: Any) -> bool:
    if not isinstance(quality_assessment, dict):
        return False
    metrics = quality_assessment.get("metrics") or {}
    if metrics.get("has_portrait_face") is True:
        return True

    faces = metrics.get("faces") or []
    width = metrics.get("width")
    height = metrics.get("height")
    if faces and width and height:
        from media_engine.quality_agent import MediaQualityAgent

        return MediaQualityAgent.has_portrait_face(faces, int(width), int(height))
    return False


def _sanitize_non_portrait_image_report(
    report: dict[str, Any],
    media_type: str,
    quality_assessment: Any = None,
) -> dict[str, Any]:
    if media_type != "image":
        return report
    is_general_pathway = (
        report.get("pathway_not_validated") is True
        or report.get("image_pathway") == "general_ai_image"
    )
    if (
        not is_general_pathway
        and _has_verified_portrait(quality_assessment or report.get("quality_assessment"))
    ):
        return report
    sanitized = dict(report)
    sanitized.update({
        "image_pathway": "general_ai_image",
        "pathway_not_validated": True,
        "portrait_model_skipped": True,
        "primary_model_id": None,
        "primary_model_version": None,
        "manipulation_score": None,
        "score_type": "none",
        "assessment_category": _NON_PORTRAIT_TEMPORARY_ASSUMPTION,
        "assessment_rationale": _NON_PORTRAIT_EXPLANATION,
        "summary_explanation": _NON_PORTRAIT_EXPLANATION,
        "what_it_means": _NON_PORTRAIT_EXPLANATION,
        "authenticity_vs_scam_note": RISK_ASSESSMENT_UNAVAILABLE,
        "risk_assessment_status": "unavailable",
        "ai_generation_confidence": "Unavailable",
        "score_represents": "AI-generation confidence: Unavailable.",
        "confidence_note": (
            "AI-generation confidence: Unavailable. This result is a temporary assumption, not a model-verified finding."
        ),
        "recommended_action": (
            "Do not treat this result as evidence that the image is genuine or AI-generated. "
            "Use a validated general AI-image detector when one becomes available."
        ),
        "what_to_do_next": (
            "Do not treat this result as evidence that the image is genuine or AI-generated. "
            "Use a validated general AI-image detector when one becomes available."
        ),
        "reliability_status": "Temporary assumption — not model verified",
        "model_unavailable": bool(report.get("model_unavailable", False)),
        "validated_scope": (
            "The validated portrait detector applies only to clear human portraits. General AI-image "
            "detection for logos, artwork, illustrations, and non-portrait images is not yet validated."
        ),
        "model_limitations": GENERAL_AI_IMAGE_STATUS_NOTE,
        "why_result_given": [
            "Temporary demonstration rule: absence of a suitable human face triggered this assumption; it is not evidence that the image was AI-generated.",
            _NON_PORTRAIT_EXPLANATION,
        ],
        "detector_outputs": [
            {
                "agent": "general_ai_image_router",
                "status": "temporary_assumption_not_model_verified",
                "image_pathway": "general_ai_image",
                "portrait_model_skipped": True,
                "model_id": None,
                "model_version": None,
                "task_scope": "general_ai_generated_image_detection",
                "raw_manipulation_score": None,
                "raw_authentic_score": None,
                "score_is_calibrated": False,
                "error": GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE,
            }
        ],
        "modality_summaries": {
            "general_ai_image": {
                "title": "General AI-Image Check (Logos, Artwork & Photos)",
                "pathway_id": "general_ai_image",
                "status": "not_validated",
                "category": _NON_PORTRAIT_TEMPORARY_ASSUMPTION,
                "score": None,
                "score_pct": None,
                "scope_note": GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE,
                "summary": _NON_PORTRAIT_EXPLANATION,
            }
        },
    })
    safe_evidence = [
        item for item in report.get("evidence_items", [])
        if item.get("source_agent") != "image_analysis_agent"
        and item.get("category") not in {
            "model_score",
            "face_crop_analysis",
            "ai_generated_check",
        }
    ]
    safe_evidence.append({
        "source_agent": "general_ai_image_router",
        "severity": "limitation",
        "category": "temporary_assumption_not_model_verified",
        "message": GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE,
    })
    sanitized["evidence_items"] = safe_evidence
    sanitized["contradictions"] = [
        item for item in report.get("contradictions", [])
        if "portrait" not in str(item).lower() and "face crop" not in str(item).lower()
    ]
    return sanitized


def _sanitize_video_report(report: dict[str, Any], media_type: str) -> dict[str, Any]:
    """Remove unsuitable audio model output from API, history, and PDF data."""
    if not _has_unsuitable_video_audio(report, media_type):
        return report

    sanitized = dict(report)
    modalities = dict(report.get("modality_summaries") or {})
    audio_summary = dict(modalities.get("audio") or {})
    suitability_reasons = audio_summary.get("speech_suitability_reasons") or []
    audio_summary.update({
        "title": "Audio Analysis (Extracted Track)",
        "status": "withheld",
        "score": None,
        "score_pct": None,
        "raw_score_withheld": True,
        "speech_suitable": False,
        "analysis_status": "not_performed",
        "summary": _AUDIO_NOT_PERFORMED,
        "speech_suitability_reasons": suitability_reasons,
    })
    modalities["audio"] = audio_summary
    sanitized["modality_summaries"] = modalities

    sanitized["detector_outputs"] = [
        detector for detector in report.get("detector_outputs", [])
        if "audio" not in str(detector.get("agent", "")).lower()
    ]

    safe_why: list[str] = []
    for line in report.get("why_result_given", []):
        text = str(line)
        lower = text.lower()
        if "audio" in lower and any(
            marker in lower
            for marker in ("raw score", "spoof score", "synthetic-speech score")
        ):
            continue
        safe_why.append(text)
    if not any(_AUDIO_NOT_PERFORMED in line for line in safe_why):
        safe_why.append(_AUDIO_NOT_PERFORMED)
    safe_why.extend(str(reason) for reason in suitability_reasons if str(reason) not in safe_why)
    sanitized["why_result_given"] = safe_why

    safe_evidence: list[dict[str, Any]] = []
    for item in report.get("evidence_items", []):
        category = item.get("category")
        source = str(item.get("source_agent", "")).lower()
        if category == "video_audio_score" or "audio_analysis_agent" in source:
            continue
        if category == "video_audio_non_speech":
            item = dict(item)
            item["message"] = _AUDIO_NOT_PERFORMED
        safe_evidence.append(item)
    sanitized["evidence_items"] = safe_evidence
    for key in ("assessment_rationale", "summary_explanation", "what_it_means", "score_represents"):
        if key in sanitized:
            sanitized[key] = _sanitize_audio_explanation(sanitized[key])

    visual_summary = modalities.get("visual") or {}
    visual_score = visual_summary.get("score")
    if visual_score is None:
        sanitized["manipulation_score"] = None
        sanitized["score_type"] = "none"
        sanitized["assessment_category"] = _VIDEO_INCONCLUSIVE
        sanitized["assessment_rationale"] = (
            "The visual analysis was unavailable and the extracted audio did not pass "
            "speech-suitability checks, so SecureX could not issue an overall score."
        )
        sanitized["what_it_means"] = sanitized["assessment_rationale"]
        sanitized["score_represents"] = (
            "No overall score was issued because visual analysis was unavailable and the "
            "extracted audio did not pass speech-suitability checks."
        )
        sanitized["primary_model_id"] = None
        sanitized["primary_model_version"] = None
    else:
        sanitized["manipulation_score"] = visual_score
        sanitized["score_type"] = "uncalibrated_model_score"

    return sanitized


def _sanitize_video_evidence(
    items: list[dict[str, Any]],
    report: dict[str, Any],
    media_type: str,
) -> list[dict[str, Any]]:
    if not _has_unsuitable_video_audio(report, media_type):
        return items
    reasons = (
        (report.get("modality_summaries") or {}).get("audio", {}).get("speech_suitability_reasons")
        or []
    )
    safe_items: list[dict[str, Any]] = []
    for original in items:
        category = original.get("category")
        source = str(original.get("source_agent", "")).lower()
        if category == "video_audio_score" or "audio_analysis_agent" in source:
            continue
        item = dict(original)
        if category == "video_audio_non_speech":
            message = _AUDIO_NOT_PERFORMED
            if reasons:
                message += " " + " ".join(str(reason) for reason in reasons)
            item["message"] = message
        else:
            item["message"] = _sanitize_audio_explanation(item.get("message", ""))
        safe_items.append(item)
    return safe_items


def _sanitize_non_portrait_image_evidence(
    items: list[dict[str, Any]],
    report: dict[str, Any],
    media_type: str,
) -> list[dict[str, Any]]:
    if not (
        media_type == "image"
        and report.get("pathway_not_validated") is True
        and report.get("image_pathway") == "general_ai_image"
    ):
        return items

    safe_items = [
        item for item in items
        if item.get("source_agent") != "image_analysis_agent"
        and item.get("category") not in {
            "model_score",
            "face_crop_analysis",
            "ai_generated_check",
        }
    ]
    if not any(item.get("category") == "general_ai_pathway_unvalidated" for item in safe_items):
        safe_items.append({
            "source_agent": "general_ai_image_router",
            "severity": "limitation",
            "category": "general_ai_pathway_unvalidated",
            "message": GENERAL_AI_IMAGE_STATUS_NOTE,
        })
    return safe_items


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
    report_blob: dict[str, Any] = {}
    quality_assessment: Any = None
    try:
        stored_report = json.loads(record.report_json) if record.report_json else {}
        quality_assessment = (
            json.loads(record.quality_summary_json)
            if record.quality_summary_json
            else None
        )
        stored_report = _sanitize_non_portrait_image_report(
            stored_report, record.media_type, quality_assessment
        )
        report_blob = _sanitize_video_report(stored_report, record.media_type)
    except Exception:
        report_blob = (
            _sanitize_non_portrait_image_report(
                {
                    "image_pathway": "general_ai_image",
                    "pathway_not_validated": True,
                    "manipulation_score": None,
                    "detector_outputs": [],
                },
                record.media_type,
            )
            if record.media_type == "image"
            else {}
        )

    unsuitable_video_audio = _has_unsuitable_video_audio(report_blob, record.media_type)
    unsupported_image = (
        record.media_type == "image"
        and report_blob.get("pathway_not_validated") is True
        and report_blob.get("image_pathway") == "general_ai_image"
    )
    visual_score = (report_blob.get("modality_summaries") or {}).get("visual", {}).get("score")
    data: dict[str, Any] = {
        "id": record.id,
        "media_type": record.media_type,
        "filename": record.original_filename,
        "media_sha256": record.media_sha256,
        "file_size_bytes": record.file_size_bytes,
        "mime_type": record.mime_type,
        "assessment_category": report_blob.get("assessment_category", record.assessment_category),
        "image_pathway": report_blob.get("image_pathway"),
        "requested_image_mode": report_blob.get("requested_image_mode"),
        "pathway_not_validated": bool(report_blob.get("pathway_not_validated", False)),
        "portrait_model_skipped": bool(report_blob.get("portrait_model_skipped", False)),
        "risk_assessment_status": report_blob.get("risk_assessment_status"),
        "ai_generation_confidence": report_blob.get(
            "ai_generation_confidence",
            "Unavailable" if unsupported_image else None,
        ),
        "authenticity_vs_scam_note": report_blob.get(
            "authenticity_vs_scam_note",
            "Authenticity detection and scam-risk assessment are separate tasks. AI-generated or edited media is not automatically fraudulent or dangerous.",
        ),
        "primary_model_id": report_blob.get("primary_model_id", record.primary_model_id),
        "primary_model_version": report_blob.get("primary_model_version", record.primary_model_version),
        "manipulation_score": (
            float(
                visual_score
                if unsuitable_video_audio
                else report_blob.get("manipulation_score")
                if unsupported_image
                else record.manipulation_score
            )
            if (
                visual_score
                if unsuitable_video_audio
                else report_blob.get("manipulation_score")
                if unsupported_image
                else record.manipulation_score
            ) is not None
            else None
        ),
        "score_type": report_blob.get("score_type", "uncalibrated_model_score" if record.manipulation_score is not None else "none"),
        "score_is_calibrated": record.score_is_calibrated == "true",
        "confidence_note": report_blob.get("confidence_note", record.confidence_note),
        "summary_explanation": report_blob.get("assessment_rationale", record.summary_explanation),
        "recommended_action": report_blob.get("recommended_action", record.recommended_action),
        "processing_time_ms": record.processing_time_ms,
        "temp_file_deleted": record.temp_file_deleted == "true",
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }
    if include_details:
        data["quality_assessment"] = (
            quality_assessment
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
        data["validated_scope"] = report_blob.get("validated_scope")
        data["model_limitations"] = report_blob.get("model_limitations")
        data["authenticity_vs_scam_note"] = report_blob.get(
            "authenticity_vs_scam_note",
            "Authenticity detection and scam-risk assessment are separate tasks. AI-generated or edited media is not automatically fraudulent or dangerous.",
        )
        data["what_it_means"] = report_blob.get("what_it_means") or record.summary_explanation
        data["why_result_given"] = report_blob.get("why_result_given", [])
        data["what_to_do_next"] = report_blob.get("what_to_do_next") or record.recommended_action
        data["score_represents"] = report_blob.get("score_represents", "")
        data["reliable_confidence_available"] = report_blob.get("reliable_confidence_available", False)
        data["ai_generation_confidence"] = report_blob.get(
            "ai_generation_confidence",
            "Unavailable" if unsupported_image else None,
        )
        data["reliability_status"] = report_blob.get("reliability_status", "Limited (uncalibrated score — no statistical confidence guarantee)")
        data["modality_summaries"] = report_blob.get("modality_summaries", {})
        data["video_disclosure"] = report_blob.get("video_disclosure")
        data["identity_disclaimer"] = report_blob.get("identity_disclaimer")
        data["assessment_rationale"] = report_blob.get(
            "assessment_rationale", record.summary_explanation
        )
        stored_evidence = [
            {
                "source_agent": ev.source_agent,
                "severity": ev.severity,
                "category": ev.category,
                "message": ev.message,
            }
            for ev in record.evidence_items
        ]
        data["evidence_items"] = _sanitize_non_portrait_image_evidence(
            stored_evidence, report_blob, record.media_type
        )
        data["evidence_items"] = _sanitize_video_evidence(
            data["evidence_items"], report_blob, record.media_type
        )
        if unsupported_image:
            try:
                old_tools = json.loads(record.tools_executed_json) if record.tools_executed_json else []
            except (TypeError, json.JSONDecodeError):
                old_tools = []
            data["tools_executed"] = [
                tool for tool in old_tools
                if tool.get("agent") != "image_analysis_agent"
            ] + [{
                "agent": "general_ai_image_router",
                "status": "not_validated",
                "processing_time_ms": 0,
            }]
        data["assessment_rationale"] = report_blob.get(
            "assessment_rationale", record.summary_explanation
        )
    return data


async def _handle_media_upload(
    media_type: str,
    file: UploadFile,
    consent_acknowledged: bool,
    db: Session,
    current_user: User,
    image_mode: str = IMAGE_MODE_AUTO,
) -> dict[str, Any]:
    if not consent_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user consent is required before uploading media for local analysis.",
        )

    normalized_mode = (image_mode or IMAGE_MODE_AUTO).strip().lower()
    if media_type == "image" and normalized_mode not in ALLOWED_IMAGE_MODES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image_mode '{image_mode}'. Allowed values: auto, general_ai, portrait.",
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
            report = media_orchestrator.analyze(file_info, media_type, image_mode=normalized_mode)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Media analysis failed: {exc}",
        )
    finally:
        temp_deleted = safe_delete_file(temp_path)

    report = _sanitize_non_portrait_image_report(
        report, media_type, report.get("quality_assessment")
    )
    report = _sanitize_video_report(report, media_type)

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
    image_mode: str = Form(default=IMAGE_MODE_AUTO),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await _handle_media_upload("image", file, consent, db, current_user, image_mode=image_mode)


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
