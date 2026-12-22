# =========================================================
# SECUREX COMPREHENSIVE PYTEST SUITE
# =========================================================
# Verifies preserved legacy functionality AND new PS-CYBER-02
# security, privacy, database, API, PDF, and AI modules.
# =========================================================

import io
import uuid
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from PIL import Image

from main import app
from database import SessionLocal, test_database_connection as check_db_connection
from models import MediaAnalysis, User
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
from media_engine.report_pdf import generate_authenticity_pdf
from auth import create_access_token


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
    assert rep["assessment_category"] == "Inconclusive – unable to determine reliably."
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

        # 5c. Valid image analysis -> DB -> PDF -> Delete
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
        assert img_body["assessment_category"] in {
            "Possible AI-generated or manipulated media.",
            "No strong signs of manipulation detected.",
            "Inconclusive – unable to determine reliably.",
        }
        assert img_body["what_it_means"]
        assert isinstance(img_body["why_result_given"], list) and len(img_body["why_result_given"]) >= 1
        assert img_body["what_to_do_next"]
        assert img_body["score_type"] == "uncalibrated_model_score"
        assert img_body["reliable_confidence_available"] is False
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
