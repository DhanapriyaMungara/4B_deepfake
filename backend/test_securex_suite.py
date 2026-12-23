# =========================================================
# SECUREX COMPREHENSIVE PYTEST SUITE
# =========================================================
# Verifies preserved legacy functionality AND new PS-CYBER-02
# security, privacy, database, API, PDF, and AI modules.
# =========================================================

import io
import base64
import json
import re
import subprocess
import uuid
import zlib
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from PIL import Image

from main import app
from database import SessionLocal, test_database_connection as check_db_connection
from models import MediaAnalysis, MediaEvidence, User
from detector import analyze_message
from privacy_engine import sanitize_content
from nlp_engine import analyze_securex, ask_ollama
from media_engine.file_security import (
    detect_magic_mime,
    safe_delete_file,
    sanitize_display_filename,
    save_validated_temp_file,
)
from media_engine.image_agent import ImageAnalysisAgent
from media_engine.audio_agent import AudioAnalysisAgent
from media_engine.evidence_agent import EvidenceReportAgent
from media_engine.report_pdf import generate_authenticity_pdf
from auth import create_access_token
import media_routes


client = TestClient(app)


# ---------------------------------------------------------
# 1. PRESERVED CORE & DATABASE
# ---------------------------------------------------------

def test_root_and_database_health():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "running"

    db_r = client.get("/database-test")
    assert db_r.status_code == 200
    assert db_r.json()["status"] == "connected"
    assert check_db_connection() is True


def test_privacy_engine_redaction_and_detection_count():
    raw = (
        "My email is victim@example.com, phone is 9876543210, "
        "OTP is 583921, PAN is ABCDE1234F, UPI is rahul@upi, "
        "and card number is 4111 1111 1111 1111."
    )
    res = sanitize_content(raw)
    assert res["sensitive_data_detected"] is True
    assert res["detection_count"] >= 5
    for secret in ["victim@example.com", "9876543210", "583921", "ABCDE1234F", "rahul@upi", "4111 1111 1111 1111"]:
        assert secret not in res["sanitized_content"]
    # Context words preserved for threat detection
    assert "OTP" in res["sanitized_content"]


def test_detector_bounds_and_threat_categories():
    safe = analyze_message("Good morning! Our computer networks class is at 10 AM.")
    assert safe["risk_level"] == "LOW"
    assert 0 <= safe["risk_score"] <= 100

    phish = analyze_message(
        "URGENT! Your bank account will be suspended today. "
        "Verify immediately by entering your password and OTP at http://secure-login.example.com."
    )
    assert phish["risk_level"] == "CRITICAL"
    assert phish["threat_type"] == "Phishing"
    assert 0 <= phish["risk_score"] <= 100

    remote = analyze_message(
        "Install AnyDesk immediately and give us remote access to fix your bank account."
    )
    assert remote["threat_type"] == "Remote Access Scam"
    assert 0 <= remote["risk_score"] <= 100


def test_nlp_engine_backward_compatibility():
    res = ask_ollama("URGENT: share your OTP immediately to avoid account suspension.")
    assert "risk_score" in res and 0 <= res["risk_score"] <= 100
    msg_res = analyze_securex(
        "Congratulations! Claim your free cash prize immediately by clicking http://bit.ly/win",
        input_type="message",
    )
    assert msg_res["risk_score"] >= 30


# ---------------------------------------------------------
# 2. MEDIA FILE SECURITY & VALIDATION
# ---------------------------------------------------------

def _make_png_bytes(w=256, h=256) -> bytes:
    arr = np.full((h, w, 3), 128, dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def _make_wav_bytes(duration_sec=2.0, sr=16000) -> bytes:
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    sig = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    buf = io.BytesIO()
    sf.write(buf, sig, sr, format="WAV")
    return buf.getvalue()


_VIDEO_AUDIO_SCORE = 0.987654
_VIDEO_AUDIO_WINDOW_SCORE = 0.876543
_VIDEO_AUDIO_SECOND_WINDOW_SCORE = 0.765432
_UNSUPPORTED_IMAGE_SCORE = 0.314159


def _build_video_report(*, visual_score: float | None, speech_suitable: bool) -> dict:
    audio = {
        "agent": "audio_analysis_agent",
        "status": "completed",
        "model_id": "test-audio-model",
        "model_version": "test-v1",
        "task_scope": "synthetic_and_spoofed_speech_detection",
        "predicted_label": "fake",
        "raw_manipulation_score": _VIDEO_AUDIO_SCORE,
        "raw_authentic_score": 1.0 - _VIDEO_AUDIO_SCORE,
        "window_results": [
            {"start_sec": 0.0, "end_sec": 1.0, "raw_manipulation_score": _VIDEO_AUDIO_WINDOW_SCORE},
            {"start_sec": 1.0, "end_sec": 2.0, "raw_manipulation_score": _VIDEO_AUDIO_SECOND_WINDOW_SCORE},
        ],
    }
    visual = (
        {
            "status": "completed",
            "model_id": "test-visual-model",
            "model_version": "test-v1",
            "mean_manipulation_score": visual_score,
            "max_manipulation_score": visual_score + 0.03,
            "frames_analyzed": 2,
            "flagged_frames_count": 0,
            "frame_results": [],
        }
        if visual_score is not None
        else {"status": "unavailable", "model_id": None, "model_version": None}
    )
    video_result = {
        "status": "completed",
        "analysis_mode": "frame_based_video_analysis",
        "temporal_limitation_note": (
            "Only selected still frames are checked; a low score does not prove the entire video authentic."
        ),
        "video_metadata": {"has_audio": True},
        "visual_analysis": visual,
        "audio_analysis": audio,
        "audio_quality": {
            "speech_suitable": speech_suitable,
            "quality_tier": "moderate",
            "speech_suitability_reasons": (
                ["Most energy lies outside the primary speech band."]
                if not speech_suitable
                else []
            ),
        },
        "audio_video_consistency": {"status": "unavailable"},
    }
    return EvidenceReportAgent().build_report(
        media_type="video",
        file_info={
            "display_filename": "synthetic-video.mp4",
            "sha256": "a" * 64,
            "mime_type": "video/mp4",
            "file_size_bytes": 1234,
        },
        quality_result={
            "agent": "media_quality_agent",
            "status": "completed",
            "warnings": [],
            "quality_tier": "moderate",
            "metrics": {},
        },
        provenance_result={
            "agent": "provenance_verification_agent",
            "status": "completed",
            "notes": [],
            "editing_software_hints": [],
        },
        primary_outputs={"video_analysis": video_result},
        tools_executed=[],
        total_elapsed_ms=5,
    )


def _pdf_uncompressed_content(pdf_bytes: bytes) -> bytes:
    streams = re.findall(
        rb"(?<!end)stream\r?\n(.*?)endstream",
        pdf_bytes,
        re.DOTALL,
    )
    decoded = []
    for stream in streams:
        stream = stream.rstrip(b"\r\n")
        try:
            decoded.append(zlib.decompress(stream))
        except zlib.error:
            try:
                ascii85_data = stream.removesuffix(b"~>")
                decoded.append(zlib.decompress(base64.a85decode(ascii85_data)))
            except (ValueError, zlib.error):
                decoded.append(stream)
    return b"\n".join(decoded)


def _assert_no_unsuitable_audio_scores(payload: object) -> None:
    serialized = json.dumps(payload, ensure_ascii=True, default=str)
    for secret in (
        str(_VIDEO_AUDIO_SCORE),
        str(_VIDEO_AUDIO_WINDOW_SCORE),
        str(_VIDEO_AUDIO_SECOND_WINDOW_SCORE),
        "98.8%",
        "87.7%",
        "76.5%",
    ):
        assert secret not in serialized


def test_video_unsuitable_audio_never_contributes_to_overall_score():
    report = _build_video_report(visual_score=0.23, speech_suitable=False)
    audio_summary = report["modality_summaries"]["audio"]
    assert report["manipulation_score"] == 0.23
    assert audio_summary["score"] is None
    assert audio_summary["score_pct"] is None
    assert audio_summary["status"] == "withheld"
    assert audio_summary["analysis_status"] == "not_performed"
    assert audio_summary["speech_suitability_reasons"] == [
        "Most energy lies outside the primary speech band."
    ]
    assert not any("audio" in d.get("agent", "").lower() for d in report["detector_outputs"])
    _assert_no_unsuitable_audio_scores(report)
    assert any("outside the primary speech band" in line for line in report["why_result_given"])


def test_video_unsuitable_audio_without_visual_result_is_inconclusive_without_scores():
    report = _build_video_report(visual_score=None, speech_suitable=False)
    assert report["manipulation_score"] is None
    assert report["score_type"] == "none"
    assert report["assessment_category"] == "Inconclusive – unable to determine reliably."
    assert report["modality_summaries"]["audio"]["score"] is None
    assert not any("audio" in d.get("agent", "").lower() for d in report["detector_outputs"])
    _assert_no_unsuitable_audio_scores(report)


def test_video_suitable_audio_only_scoring_remains_available():
    report = _build_video_report(visual_score=None, speech_suitable=True)
    assert report["manipulation_score"] == 0.9877
    assert report["modality_summaries"]["audio"]["score"] == 0.9877
    assert report["modality_summaries"]["audio"]["score_pct"] == 99
    assert report["modality_summaries"]["audio"]["status"] == "completed"
    assert report["modality_summaries"]["audio"]["analysis_status"] == "completed"
    assert any(d.get("agent") == "audio_analysis_agent" for d in report["detector_outputs"])


def test_completed_portrait_detector_without_verified_face_is_inconclusive():
    report = EvidenceReportAgent().build_report(
        media_type="image",
        file_info={
            "display_filename": "synthetic-logo.png",
            "filename": "synthetic-logo.png",
            "sha256": "0" * 64,
            "media_sha256": "0" * 64,
            "file_size_bytes": 123,
            "mime_type": "image/png",
        },
        quality_result={
            "status": "completed",
            "quality_tier": "good",
            "metrics": {"face_count": 0, "has_portrait_face": False},
            "warnings": [],
        },
        provenance_result={"status": "completed", "findings": []},
        primary_outputs={
            "image_analysis": {
                "agent": "image_analysis_agent",
                "status": "completed",
                "requested_image_mode": "auto",
                "image_pathway": "portrait_manipulation",
                "model_id": "synthetic-portrait-model",
                "model_version": "test",
                "raw_manipulation_score": _UNSUPPORTED_IMAGE_SCORE,
                "predicted_label": "real",
                "score_is_calibrated": False,
            }
        },
        tools_executed=[],
        total_elapsed_ms=1,
    )
    assert report["image_pathway"] == "general_ai_image"
    assert report["assessment_category"] == (
        "AI-Generated (Temporary Assumption — Not Model Verified)"
    )
    assert report["manipulation_score"] is None
    assert report["score_type"] == "none"
    serialized = json.dumps(report)
    assert str(_UNSUPPORTED_IMAGE_SCORE) not in serialized
    assert "No strong signs of manipulation detected." not in serialized
    assert "synthetic-portrait-model" not in serialized


def test_frontend_hides_unsuitable_audio_technical_scores():
    frontend_path = Path(__file__).resolve().parent.parent / "frontend" / "media.js"
    node_test = r"""
const fs = require("fs");
const vm = require("vm");
let source = fs.readFileSync(process.argv[1], "utf8");
source = source.replace(/\}\)\(\);\s*$/, "globalThis.__renderers = { renderTechnicalDetails, renderModalityCards };})();");
if (!source.includes("globalThis.__renderers")) throw new Error("Could not expose report renderers");
const context = { document: { querySelectorAll: () => [], getElementById: () => null } };
vm.runInNewContext(source, context);
const data = {
    media_type: "video",
    modality_summaries: {
        visual: { title: "Visual Analysis (Sampled Frames Only)", category: "No strong signs", score_pct: 23, summary: "Sampled visual results remain available." },
        audio: { title: "Audio Analysis (Extracted Track)", category: "Inconclusive", speech_suitable: false, raw_score_withheld: true, analysis_status: "not_performed", score_pct: 99, summary: "old stored summary" }
    },
    detector_outputs: [
        { agent: "audio_analysis_agent", raw_manipulation_score: 0.987654, window_results: [{ raw_manipulation_score: 0.876543 }] },
        { agent: "video_visual_frame_detector", raw_manipulation_score: 0.23, details: { frame_results: [] } }
    ],
    evidence_items: [],
    tools_executed: []
};
const rendered = context.__renderers.renderTechnicalDetails(data) + context.__renderers.renderModalityCards(data);
for (const forbidden of ["0.987654", "0.876543", "98.8%", "87.7%", "99% raw score"]) {
    if (rendered.includes(forbidden)) throw new Error("Leaked withheld score: " + forbidden);
}
if (!rendered.includes("Audio analysis not performed — insufficient suitable speech detected.")) {
    throw new Error("Missing unsuitable-audio status message");
}
if (!rendered.includes("23% raw score") || !rendered.includes("Sampled visual results remain available.")) {
    throw new Error("Visual findings were not retained independently");
}
"""
    result = subprocess.run(
        ["node", "-e", node_test, str(frontend_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_frontend_hides_unvalidated_portrait_scores():
    frontend_path = Path(__file__).resolve().parent.parent / "frontend" / "media.js"
    node_test = r"""
const fs = require("fs");
const vm = require("vm");
let source = fs.readFileSync(process.argv[1], "utf8");
source = source.replace(/\}\)\(\);\s*$/, "globalThis.__renderers = { renderTechnicalDetails, renderModalityCards, renderReport };})();");
const panel = { innerHTML: "", querySelector: () => null };
const context = {
    document: {
        querySelectorAll: () => [],
        getElementById: (id) => id === "mediaAnalysisResult" ? panel : null
    }
};
vm.runInNewContext(source, context);
const data = {
    id: 9001,
    media_type: "image",
    filename: "synthetic-logo.png",
    image_pathway: "general_ai_image",
    pathway_not_validated: true,
    manipulation_score: 0.314159,
    score_type: "uncalibrated_model_score",
    assessment_category: "No strong signs of manipulation detected.",
    assessment_rationale: "Legacy portrait result 31.4%.",
    detector_outputs: [
        { agent: "image_analysis_agent", raw_manipulation_score: 0.314159 }
    ],
    modality_summaries: {},
    quality_warnings: [],
    evidence_items: [],
    tools_executed: []
};
context.__renderers.renderReport(data);
const rendered = panel.innerHTML + context.__renderers.renderTechnicalDetails(data);
for (const forbidden of ["0.314159", "31.4%", "No strong signs of manipulation detected."]) {
    if (rendered.includes(forbidden)) throw new Error("Leaked unsupported portrait result: " + forbidden);
}
if (!rendered.includes("AI-Generated (Temporary Assumption — Not Model Verified)")) {
    throw new Error("Missing temporary-assumption label");
}
if (!rendered.includes("Temporary demonstration rule: because no suitable human face was detected")) {
    throw new Error("Missing temporary-assumption explanation");
}
if (!rendered.includes("NOT actual AI-generation detection")) {
    throw new Error("Missing non-detection disclaimer");
}
if (!rendered.includes("AI-generation confidence") || !rendered.includes("Unavailable")) {
    throw new Error("Missing unavailable AI-generation confidence");
}
if (!rendered.includes("Risk Assessment:</strong> Unavailable")) {
    throw new Error("Missing unavailable risk assessment status");
}
"""
    result = subprocess.run(
        ["node", "-e", node_test, str(frontend_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_video_unsuitable_audio_api_history_and_pdf_export():
    db = SessionLocal()
    created_ids: list[int] = []
    try:
        user = db.query(User).first()
        assert user is not None, "Need at least one existing user in PostgreSQL."
        token = create_access_token({"sub": str(user.id)})
        headers = {"Authorization": "Bearer " + token}
        report = _build_video_report(visual_score=0.23, speech_suitable=False)
        file_info = {
            "temp_path": Path("unused-test-video.mp4"),
            "display_filename": "synthetic-video.mp4",
            "sha256": report["media_sha256"],
            "mime_type": "video/mp4",
            "file_size_bytes": report["file_size_bytes"],
        }
        with (
            patch.object(media_routes, "save_validated_temp_file", return_value=file_info),
            patch.object(media_routes, "safe_delete_file", return_value=True),
            patch.object(media_routes.media_orchestrator, "analyze", return_value=report),
        ):
            response = client.post(
                "/media/analyze/video",
                files={"file": ("synthetic-video.mp4", b"synthetic-test-video", "video/mp4")},
                data={"consent": "true"},
                headers=headers,
            )
        assert response.status_code == 200, response.text
        created = response.json()
        created_ids.append(created["id"])
        assert created["manipulation_score"] == 0.23
        assert created["modality_summaries"]["audio"]["score"] is None
        assert created["modality_summaries"]["audio"]["score_pct"] is None
        assert created["modality_summaries"]["audio"]["status"] == "withheld"
        assert not any("audio" in d.get("agent", "").lower() for d in created["detector_outputs"])
        _assert_no_unsuitable_audio_scores(created)

        history = client.get("/media/history?limit=25", headers=headers)
        assert history.status_code == 200, history.text
        list_item = next(item for item in history.json()["items"] if item["id"] == created["id"])
        assert list_item["manipulation_score"] == 0.23
        assert list_item["assessment_category"] == created["assessment_category"]
        _assert_no_unsuitable_audio_scores(list_item)

        detail = client.get(f"/media/history/{created['id']}", headers=headers)
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["modality_summaries"]["visual"]["score"] == 0.23
        assert detail_body["modality_summaries"]["audio"]["score"] is None
        _assert_no_unsuitable_audio_scores(detail_body)

        pdf_response = client.get(
            f"/media/history/{created['id']}/report.pdf", headers=headers
        )
        assert pdf_response.status_code == 200
        assert pdf_response.content.startswith(b"%PDF")
        pdf_text = _pdf_uncompressed_content(pdf_response.content)
        for secret in (b"0.987654", b"0.876543", b"0.765432", b"98.8%", b"87.7%"):
            assert secret not in pdf_text
        assert b"Audio analysis not performed" in pdf_text
        assert b"Visual Analysis" in pdf_text
        assert b"selected still frames" in pdf_text

        no_visual_report = _build_video_report(
            visual_score=None, speech_suitable=False
        )
        no_visual_file_info = {
            **file_info,
            "sha256": no_visual_report["media_sha256"],
            "file_size_bytes": no_visual_report["file_size_bytes"],
        }
        with (
            patch.object(
                media_routes,
                "save_validated_temp_file",
                return_value=no_visual_file_info,
            ),
            patch.object(media_routes, "safe_delete_file", return_value=True),
            patch.object(
                media_routes.media_orchestrator,
                "analyze",
                return_value=no_visual_report,
            ),
        ):
            no_visual_response = client.post(
                "/media/analyze/video",
                files={"file": ("synthetic-video.mp4", b"synthetic-test-video", "video/mp4")},
                data={"consent": "true"},
                headers=headers,
            )
        assert no_visual_response.status_code == 200, no_visual_response.text
        no_visual = no_visual_response.json()
        created_ids.append(no_visual["id"])
        assert no_visual["manipulation_score"] is None
        assert no_visual["score_type"] == "none"
        assert no_visual["assessment_category"] == "Inconclusive – unable to determine reliably."
        assert not any(
            "audio" in detector.get("agent", "").lower()
            for detector in no_visual["detector_outputs"]
        )
        _assert_no_unsuitable_audio_scores(no_visual)
    finally:
        for record_id in created_ids:
            record = db.query(MediaAnalysis).filter(MediaAnalysis.id == record_id).first()
            if record:
                db.delete(record)
        db.commit()
        db.close()


def test_historical_video_report_scores_are_sanitized_in_history_and_pdf():
    db = SessionLocal()
    record_id = None
    try:
        user = db.query(User).first()
        assert user is not None, "Need at least one existing user in PostgreSQL."
        token = create_access_token({"sub": str(user.id)})
        headers = {"Authorization": "Bearer " + token}
        legacy_report = {
            "media_type": "video",
            "assessment_category": "Inconclusive – unable to determine reliably.",
            "assessment_rationale": "The audio score 98.8% was withheld.",
            "what_it_means": "An audio raw score of 0.987654 was withheld.",
            "why_result_given": [
                "Extracted audio did not resemble clear human speech; its raw score (98.8%) was withheld."
            ],
            "score_type": "uncalibrated_model_score",
            "modality_summaries": {
                "visual": {
                    "title": "Visual Analysis (Sampled Frames Only)",
                    "status": "unavailable",
                    "score": None,
                    "score_pct": None,
                    "summary": "Visual detector unavailable.",
                },
                "audio": {
                    "title": "Audio Analysis (Extracted Track)",
                    "status": "completed",
                    "speech_suitable": False,
                    "raw_score_withheld": True,
                    "score": None,
                    "score_pct": None,
                    "summary": "Old report with withheld score.",
                },
            },
            "detector_outputs": [
                {
                    "agent": "audio_analysis_agent",
                    "raw_manipulation_score": _VIDEO_AUDIO_SCORE,
                    "window_results": [
                        {"raw_manipulation_score": _VIDEO_AUDIO_WINDOW_SCORE}
                    ],
                }
            ],
            "evidence_items": [
                {
                    "source_agent": "media_quality_agent",
                    "severity": "warning",
                    "category": "video_audio_non_speech",
                    "message": f"raw score {_VIDEO_AUDIO_SCORE} withheld",
                }
            ],
        }
        old = MediaAnalysis(
            user_id=user.id,
            media_type="video",
            original_filename="legacy-video.mp4",
            media_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
            file_size_bytes=1234,
            mime_type="video/mp4",
            assessment_category="Inconclusive – unable to determine reliably.",
            primary_model_id="legacy-audio-model",
            primary_model_version="old",
            manipulation_score=str(_VIDEO_AUDIO_SCORE),
            score_is_calibrated="false",
            confidence_note="No calibrated confidence.",
            summary_explanation="The audio raw score 0.987654 was withheld.",
            recommended_action="Verify independently.",
            quality_summary_json="{}",
            provenance_summary_json="{}",
            tools_executed_json="[]",
            report_json=json.dumps(legacy_report),
            processing_time_ms=1,
            consent_acknowledged="true",
            temp_file_deleted="true",
        )
        db.add(old)
        db.flush()
        record_id = old.id
        db.add(
            MediaEvidence(
                media_analysis_id=old.id,
                source_agent="media_quality_agent",
                severity="warning",
                category="video_audio_non_speech",
                message=f"raw score {_VIDEO_AUDIO_SCORE} withheld",
            )
        )
        db.add(
            MediaEvidence(
                media_analysis_id=old.id,
                source_agent="audio_analysis_agent",
                severity="info",
                category="video_audio_score",
                message=f"audio score {_VIDEO_AUDIO_SCORE}",
            )
        )
        db.commit()

        history = client.get("/media/history?limit=25", headers=headers)
        assert history.status_code == 200, history.text
        list_item = next(item for item in history.json()["items"] if item["id"] == record_id)
        assert list_item["manipulation_score"] is None
        assert list_item["score_type"] == "none"
        assert list_item["assessment_category"] == "Inconclusive – unable to determine reliably."
        _assert_no_unsuitable_audio_scores(list_item)

        detail = client.get(f"/media/history/{record_id}", headers=headers)
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["manipulation_score"] is None
        assert detail_body["score_type"] == "none"
        assert detail_body["assessment_category"] == "Inconclusive – unable to determine reliably."
        assert detail_body["detector_outputs"] == []
        assert detail_body["modality_summaries"]["audio"]["score"] is None
        _assert_no_unsuitable_audio_scores(detail_body)

        pdf_response = client.get(f"/media/history/{record_id}/report.pdf", headers=headers)
        assert pdf_response.status_code == 200
        assert pdf_response.content.startswith(b"%PDF")
        pdf_text = _pdf_uncompressed_content(pdf_response.content)
        for secret in (b"0.987654", b"0.876543", b"98.8%"):
            assert secret not in pdf_text
        assert b"Audio analysis not performed" in pdf_text
    finally:
        if record_id is not None:
            record = db.query(MediaAnalysis).filter(MediaAnalysis.id == record_id).first()
            if record:
                db.delete(record)
                db.commit()
        db.close()


def test_historical_non_portrait_image_scores_are_sanitized_in_history_and_pdf():
    db = SessionLocal()
    record_id = None
    try:
            user = db.query(User).first()
            assert user is not None, "Need at least one existing user in PostgreSQL."
            token = create_access_token({"sub": str(user.id)})
            app.dependency_overrides[media_routes.get_current_user] = lambda: user
            headers = {"Authorization": f"******"}
            legacy_report = {
                "media_type": "image",
                "assessment_category": "No strong signs of manipulation detected.",
                "assessment_rationale": "No clear front-facing face was detected; portrait score 31.4%.",
                "what_it_means": "No strong signs of manipulation detected.",
                "why_result_given": [
                    f"Legacy uncalibrated portrait score: {_UNSUPPORTED_IMAGE_SCORE}."
                ],
                "score_type": "uncalibrated_model_score",
                "detector_outputs": [{
                    "agent": "image_analysis_agent",
                    "status": "completed",
                    "model_id": "legacy-portrait-detector",
                    "raw_manipulation_score": _UNSUPPORTED_IMAGE_SCORE,
                }],
                "evidence_items": [{
                    "source_agent": "image_analysis_agent",
                    "severity": "info",
                    "category": "model_score",
                    "message": f"Portrait score {_UNSUPPORTED_IMAGE_SCORE}",
                }],
            }
            old = MediaAnalysis(
                user_id=user.id,
                media_type="image",
                original_filename="legacy-logo.png",
                media_sha256=uuid.uuid4().hex + uuid.uuid4().hex,
                file_size_bytes=123,
                mime_type="image/png",
                assessment_category="No strong signs of manipulation detected.",
                primary_model_id="legacy-portrait-detector",
                primary_model_version="old",
                manipulation_score=str(_UNSUPPORTED_IMAGE_SCORE),
                score_is_calibrated="false",
                confidence_note="Legacy confidence note.",
                summary_explanation="No strong signs of manipulation detected.",
                recommended_action="No action needed.",
                quality_summary_json=json.dumps({
                    "metrics": {"face_count": 0, "has_portrait_face": False}
                }),
                provenance_summary_json="{}",
                tools_executed_json=json.dumps([
                    {"agent": "image_analysis_agent", "status": "completed"}
                ]),
                report_json=json.dumps(legacy_report),
                processing_time_ms=1,
                consent_acknowledged="true",
                temp_file_deleted="true",
            )
            db.add(old)
            db.flush()
            record_id = old.id
            db.add(MediaEvidence(
                media_analysis_id=old.id,
                source_agent="image_analysis_agent",
                severity="info",
                category="model_score",
                message=f"Legacy portrait score {_UNSUPPORTED_IMAGE_SCORE}",
            ))
            db.commit()

            history = client.get("/media/history?limit=25")
            assert history.status_code == 200, history.text
            list_item = next(item for item in history.json()["items"] if item["id"] == record_id)
            assert list_item["manipulation_score"] is None
            assert list_item["assessment_category"] == (
                "AI-Generated (Temporary Assumption — Not Model Verified)"
            )
            assert list_item["ai_generation_confidence"] == "Unavailable"
            assert list_item["authenticity_vs_scam_note"] == "Unavailable"
            assert list_item["image_pathway"] == "general_ai_image"
            assert "legacy-portrait-detector" not in json.dumps(list_item)
            assert str(_UNSUPPORTED_IMAGE_SCORE) not in json.dumps(list_item)

            detail = client.get(f"/media/history/{record_id}")
            assert detail.status_code == 200
            detail_body = detail.json()
            assert detail_body["manipulation_score"] is None
            assert detail_body["assessment_category"] == list_item["assessment_category"]
            assert detail_body["detector_outputs"][0]["raw_manipulation_score"] is None
            assert detail_body["recommended_action"].startswith("Do not treat this result as evidence")
            assert not any(
                item["source_agent"] == "image_analysis_agent"
                for item in detail_body["evidence_items"]
            )
            assert all(
                tool["agent"] != "image_analysis_agent"
                for tool in detail_body["tools_executed"]
            )
            assert "No strong signs of manipulation detected." not in json.dumps(detail_body)
            assert str(_UNSUPPORTED_IMAGE_SCORE) not in json.dumps(detail_body)

            pdf_response = client.get(f"/media/history/{record_id}/report.pdf")
            assert pdf_response.status_code == 200
            assert pdf_response.content.startswith(b"%PDF")
            pdf_text = _pdf_uncompressed_content(pdf_response.content)
            assert str(_UNSUPPORTED_IMAGE_SCORE).encode() not in pdf_text
            assert b"31.4%" not in pdf_text
            assert b"No strong signs of manipulation detected." not in pdf_text
            assert b"AI-Generated" in pdf_text
            assert b"Temporary Assumption" in pdf_text
            assert b"Not Model Verified" in pdf_text
            assert b"Temporary demonstration rule" in pdf_text
            assert b"NOT actual AI-generation detection" in pdf_text
            assert b"AI-generation confidence" in pdf_text
            assert b"Unavailable" in pdf_text
            assert b"Risk Assessment" in pdf_text
    finally:
            app.dependency_overrides.pop(media_routes.get_current_user, None)
            if record_id is not None:
                record = db.query(MediaAnalysis).filter(MediaAnalysis.id == record_id).first()
                if record:
                    db.delete(record)
                    db.commit()
            db.close()


def test_file_security_magic_bytes_and_cleanup():
    png = _make_png_bytes()
    assert detect_magic_mime(png[:32]) == "image/png"

    info = save_validated_temp_file(png, "../../evil/name?.png", "image")
    assert info["mime_type"] == "image/png"
    assert ".." not in info["display_filename"]
    assert info["temp_path"].exists()
    assert safe_delete_file(info["temp_path"]) is True
    assert not info["temp_path"].exists()

    # Spoofed extension: plain text disguised as .png
    with pytest.raises(ValueError, match="does not match"):
        save_validated_temp_file(b"NOT A REAL PNG FILE AT ALL", "fake.png", "image")

    # Empty file
    with pytest.raises(ValueError, match="empty"):
        save_validated_temp_file(b"", "empty.png", "image")

    # Unsupported extension
    with pytest.raises(ValueError, match="Unsupported"):
        save_validated_temp_file(png, "script.exe", "image")

    # Filename traversal sanitization
    assert sanitize_display_filename("..\\..\\secret.jpg") == "secret.jpg"


# ---------------------------------------------------------
# 3. MISSING MODEL HONEST HANDLING
# ---------------------------------------------------------

def test_missing_model_returns_unavailable_not_fake():
    img_agent = ImageAnalysisAgent()
    with patch.object(img_agent, "_is_cached_locally", return_value=False):
        img = Image.fromarray(np.zeros((224, 224, 3), dtype=np.uint8))
        res = img_agent.analyze_pil_image(img, compute_saliency=False)
        assert res["status"] == "unavailable"
        assert res["raw_manipulation_score"] is None

    aud_agent = AudioAnalysisAgent()
    with patch.object(aud_agent, "_is_cached_locally", return_value=False):
        wav = np.zeros(16000, dtype=np.float32)
        res = aud_agent.analyze_waveform(wav, 16000)
        assert res["status"] == "unavailable"
        assert res["raw_manipulation_score"] is None


# ---------------------------------------------------------
# 4. API & AUTH PROTECTION
# ---------------------------------------------------------

def test_model_status_endpoint():
    r = client.get("/media/model-status")
    assert r.status_code == 200
    body = r.json()
    assert "image" in body and "audio" in body and "video" in body
    assert body["tools"]["ffmpeg_available"] is True


def test_media_endpoints_require_auth():
    png = _make_png_bytes()
    r = client.post(
        "/media/analyze/image",
        files={"file": ("test.png", png, "image/png")},
        data={"consent": "true"},
    )
    assert r.status_code in (401, 403)

    h = client.get("/media/history")
    assert h.status_code in (401, 403)


def test_pdf_generator_produces_valid_pdf():
    pdf = generate_authenticity_pdf({
        "id": 999,
        "filename": "sample.png",
        "media_type": "image",
        "media_sha256": "a" * 64,
        "file_size_bytes": 1234,
        "created_at": "2026-12-22T12:00:00",
        "processing_time_ms": 420,
        "primary_model_id": "test-model",
        "primary_model_version": "v1",
        "assessment_category": "Inconclusive – unable to determine reliably.",
        "manipulation_score": 0.51,
        "what_it_means": "Uncertain score.",
        "why_result_given": ["Detector score fell in the uncertain band."],
        "what_to_do_next": "Verify independently.",
        "reliability_status": "Limited (uncalibrated score)",
        "summary_explanation": "Test explanation.",
        "confidence_note": "Uncalibrated model score.",
        "quality_warnings": ["Low sharpness."],
        "evidence_items": [{"severity": "info", "source_agent": "test", "message": "ok"}],
        "tools_executed": [{"agent": "test_agent", "status": "completed", "processing_time_ms": 12}],
        "recommended_action": "Verify independently.",
    })
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 800


def test_missing_model_report_returns_inconclusive_with_flag():
    from media_engine.evidence_agent import EvidenceReportAgent

    ea = EvidenceReportAgent()
    rep = ea.build_report(
        media_type="image",
        file_info={
            "display_filename": "x.png",
            "sha256": "b" * 64,
            "mime_type": "image/png",
            "file_size_bytes": 500,
        },
        quality_result={"agent": "media_quality_agent", "status": "completed", "warnings": [], "quality_tier": "good", "metrics": {}},
        provenance_result={"agent": "provenance_verification_agent", "status": "completed", "notes": [], "editing_software_hints": []},
        primary_outputs={"image_analysis": {"agent": "image_analysis_agent", "status": "unavailable", "error": "Weights missing"}},
        tools_executed=[],
        total_elapsed_ms=5,
    )
    assert rep["model_unavailable"] is True
    assert rep["assessment_category"] == (
        "AI-Generated (Temporary Assumption — Not Model Verified)"
    )
    assert rep["manipulation_score"] is None
    assert rep["reliable_confidence_available"] is False


# ---------------------------------------------------------
# 5. END-TO-END WORKFLOW (uses existing user token, cleans up test row!)
# ---------------------------------------------------------

def test_end_to_end_image_and_audio_workflow_with_cleanup():
    db = SessionLocal()
    created_ids = []
    try:
        user = db.query(User).first()
        assert user is not None, "Need at least one existing user in PostgreSQL."
        token = create_access_token({"sub": str(user.id)})
        headers = {"Authorization": f"Bearer {token}"}

        # 5a. Consent rejected
        png = _make_png_bytes()
        r_no_consent = client.post(
            "/media/analyze/image",
            files={"file": ("test.png", png, "image/png")},
            data={"consent": "false"},
            headers=headers,
        )
        assert r_no_consent.status_code == 400

        # 5b. Spoofed file rejected
        r_bad = client.post(
            "/media/analyze/image",
            files={"file": ("bad.jpg", b"hello world not jpeg", "image/jpeg")},
            data={"consent": "true"},
            headers=headers,
        )
        assert r_bad.status_code == 400

        # 5c. Non-portrait image uses the temporary, explicitly unverified assumption -> DB -> PDF -> Delete
        r_img = client.post(
            "/media/analyze/image",
            files={"file": (f"pytest_{uuid.uuid4().hex[:6]}.png", png, "image/png")},
            data={"consent": "true"},
            headers=headers,
        )
        assert r_img.status_code == 200, r_img.text
        img_body = r_img.json()
        created_ids.append(img_body["id"])
        assert img_body["temp_file_deleted"] is True
        assert img_body["score_is_calibrated"] is False
        assert img_body["image_pathway"] == "general_ai_image"
        assert img_body["pathway_not_validated"] is True
        assert img_body["portrait_model_skipped"] is True
        assert img_body["manipulation_score"] is None
        assert img_body["score_type"] == "none"
        assert (
            img_body["assessment_category"]
            == "AI-Generated (Temporary Assumption — Not Model Verified)"
        )
        assert img_body["what_it_means"]
        assert isinstance(img_body["why_result_given"], list) and len(img_body["why_result_given"]) >= 1
        assert img_body["what_to_do_next"]
        assert img_body["reliable_confidence_available"] is False
        assert "authenticity_vs_scam_note" in img_body
        assert img_body["authenticity_vs_scam_note"] == "Unavailable"
        assert img_body["risk_assessment_status"] == "unavailable"
        assert img_body["ai_generation_confidence"] == "Unavailable"
        assert img_body["what_it_means"] == (
            "Temporary demonstration rule: because no suitable human face was detected, this image is labeled AI-Generated. This is NOT actual AI-generation detection, and the image's origin has not been verified."
        )
        assert len(img_body["tools_executed"]) >= 3

        # PDF export check
        r_pdf = client.get(f"/media/history/{img_body['id']}/report.pdf", headers=headers)
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert r_pdf.content.startswith(b"%PDF")

        # Valid audio analysis -> DB (pure sine tone MUST fail speech-suitability -> Inconclusive!)
        wav = _make_wav_bytes()
        r_aud = client.post(
            "/media/analyze/audio",
            files={"file": (f"pytest_{uuid.uuid4().hex[:6]}.wav", wav, "audio/wav")},
            data={"consent": "true"},
            headers=headers,
        )
        assert r_aud.status_code == 200, r_aud.text
        aud_body = r_aud.json()
        created_ids.append(aud_body["id"])
        assert aud_body["temp_file_deleted"] is True
        assert aud_body["quality_assessment"]["speech_suitable"] is False
        assert aud_body["assessment_category"] == "Inconclusive – unable to determine reliably."
        assert aud_body["identity_disclaimer"]

        # Multi-user ownership isolation check (read-only on existing users)
        users = db.query(User).limit(2).all()
        if len(users) >= 2:
            other_token = create_access_token({"sub": str(users[1].id)})
            other_headers = {"Authorization": f"Bearer {other_token}"}
            assert client.get(f"/media/history/{img_body['id']}", headers=other_headers).status_code == 404
            assert client.get(f"/media/history/{img_body['id']}/report.pdf", headers=other_headers).status_code == 404
            assert client.delete(f"/media/history/{img_body['id']}", headers=other_headers).status_code == 404

        # Clean up test records via API DELETE
        for cid in created_ids:
            rd = client.delete(f"/media/history/{cid}", headers=headers)
            assert rd.status_code == 200
            assert rd.json()["deleted"] is True
        created_ids.clear()
    finally:
        for cid in created_ids:
            row = db.query(MediaAnalysis).filter(MediaAnalysis.id == cid).first()
            if row:
                db.delete(row)
        db.commit()
        db.close()
