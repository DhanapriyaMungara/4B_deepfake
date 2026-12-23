# =========================================================
# SECUREX DUAL-PATHWAY IMAGE DETECTION REGRESSION SUITE
# =========================================================
# Covers all required cases after separating:
#   1. General AI-Image Detection (logos, illustrations, artwork, photos)
#   2. Portrait Manipulation Detection (faces & face swaps only)
#
# Also checks:
#   - Blurry & unsupported images
#   - Explicit image_mode routing & portrait no-face guard
#   - Backend -> History list -> History detail -> PDF consistency
#   - Authenticity vs. scam-risk separation
#   - Strict PostgreSQL test-record cleanup
# =========================================================

import io
import math
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFilter

from auth import create_access_token
from database import SessionLocal
from main import app
from media_engine.evidence_agent import (
    AUTHENTICITY_VS_SCAM_NOTE,
    CATEGORY_GENERAL_AI_UNVALIDATED,
    CATEGORY_INCONCLUSIVE,
    GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE,
    RISK_ASSESSMENT_UNAVAILABLE,
)
from models import AwarenessPattern, MediaAnalysis, User
import media_routes

client = TestClient(app)

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
SECUREX_LOGO = REPO_ROOT / "frontend" / "assets" / "securex_logo.png"
REAL_PORTRAIT = BACKEND_DIR / "eval_samples" / "images" / "real" / "hemg_150000_real.png"
FAKE_PORTRAIT = BACKEND_DIR / "eval_samples" / "images" / "fake" / "hemg_0_fake.png"

SCRATCH_CLEAN = Path(
    r"C:\Users\M.Dhanapriya\.gemini\antigravity\brain\b4a969d7-50c1-4cb5-9fc9-4494f2489757\scratch\clean_eval"
)
AI_PHOTO_FLUX = SCRATCH_CLEAN / "flux_paired" / "flux_dev" / "00_1_military_jet_fighter_flying_in_formati.png"
AI_ILLUSTRATION_JL = SCRATCH_CLEAN / "julienlucas_test" / "fake" / "jl_fake_0000.jpg"
REAL_PHOTO_WEB = SCRATCH_CLEAN / "luckycow_web" / "real" / "real_01.jpg"


def _make_solar_logo_png_bytes() -> bytes:
    """Create a clean solar-energy logo graphic (zero human faces)."""
    img = Image.new("RGB", (512, 512), (242, 248, 255))
    draw = ImageDraw.Draw(img)
    cx, cy = 256, 220
    # Sun rays
    for i in range(12):
        ang = i * (2 * math.pi / 12)
        x1 = cx + int(85 * math.cos(ang))
        y1 = cy + int(85 * math.sin(ang))
        x2 = cx + int(125 * math.cos(ang))
        y2 = cy + int(125 * math.sin(ang))
        draw.line([(x1, y1), (x2, y2)], fill=(255, 180, 0), width=10)
    # Sun disc
    draw.ellipse((cx - 70, cy - 70, cx + 70, cy + 70), fill=(255, 204, 0), outline=(240, 140, 0), width=6)
    # Solar panel grid
    draw.polygon([(120, 320), (392, 320), (430, 440), (82, 440)], fill=(15, 76, 129), outline=(10, 40, 75))
    for x in (190, 256, 322):
        draw.line([(x, 320), (x, 440)], fill=(200, 230, 255), width=4)
    for y in (360, 400):
        draw.line([(105, y), (407, y)], fill=(200, 230, 255), width=4)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _blur_image_bytes(src_path: Path, radius: float = 5.0) -> bytes:
    with Image.open(src_path) as im:
        blurred = im.convert("RGB").filter(ImageFilter.GaussianBlur(radius=radius))
        buf = io.BytesIO()
        blurred.save(buf, format="PNG")
        return buf.getvalue()


@pytest.fixture
def auth_ctx():
    db = SessionLocal()
    user = db.query(User).first()
    assert user is not None, "Need at least one existing user in PostgreSQL."
    token = create_access_token({"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}
    awareness_before = db.query(AwarenessPattern).count()
    created_ids: list[int] = []
    yield headers, created_ids, awareness_before
    try:
        for cid in created_ids:
            row = db.query(MediaAnalysis).filter(MediaAnalysis.id == cid).first()
            if row:
                db.delete(row)
        db.commit()
    finally:
        db.close()


def _assert_general_ai_unvalidated(body: dict, expected_mode: str):
    assert body["image_pathway"] == "general_ai_image"
    assert body["requested_image_mode"] == expected_mode
    assert body["pathway_not_validated"] is True
    assert body["portrait_model_skipped"] is True
    assert body["manipulation_score"] is None
    assert body["primary_model_id"] is None
    assert body["score_type"] == "none"
    assert body["score_is_calibrated"] is False
    assert body["reliable_confidence_available"] is False
    assert body["assessment_category"] == CATEGORY_GENERAL_AI_UNVALIDATED
    assert body["temp_file_deleted"] is True
    assert body["authenticity_vs_scam_note"] == RISK_ASSESSMENT_UNAVAILABLE
    assert body["risk_assessment_status"] == "unavailable"
    assert body["ai_generation_confidence"] == "Unavailable"
    assert body["what_it_means"] == GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
    assert "NOT actual AI-generation detection" in body["what_it_means"]
    assert body["awareness_updated"] is False
    assert "scam" not in body["assessment_category"].lower()
    assert any(
        "temporary demonstration rule" in s.lower()
        or "suitable human face" in s.lower()
        for s in body["why_result_given"]
    )


def _assert_history_and_pdf_consistency(headers: dict, created_body: dict):
    aid = created_body["id"]

    # History list item matches
    r_list = client.get("/media/history?limit=25", headers=headers)
    assert r_list.status_code == 200
    items = r_list.json()["items"]
    match = next((it for it in items if it["id"] == aid), None)
    assert match is not None, f"Record {aid} missing from /media/history"
    assert match["image_pathway"] == created_body["image_pathway"]
    assert match["pathway_not_validated"] == created_body["pathway_not_validated"]
    assert match["portrait_model_skipped"] == created_body["portrait_model_skipped"]
    assert match["assessment_category"] == created_body["assessment_category"]
    assert match["manipulation_score"] == created_body["manipulation_score"]
    assert match["score_type"] == created_body["score_type"]
    assert match["risk_assessment_status"] == created_body["risk_assessment_status"]
    assert match["ai_generation_confidence"] == (
        "Unavailable" if created_body["pathway_not_validated"] else None
    )
    if created_body["pathway_not_validated"]:
        assert match["summary_explanation"] == created_body["assessment_rationale"]

    # History detail matches
    r_det = client.get(f"/media/history/{aid}", headers=headers)
    assert r_det.status_code == 200
    det = r_det.json()
    assert det["image_pathway"] == created_body["image_pathway"]
    assert det["pathway_not_validated"] == created_body["pathway_not_validated"]
    assert det["assessment_category"] == created_body["assessment_category"]
    assert det["manipulation_score"] == created_body["manipulation_score"]
    assert det["authenticity_vs_scam_note"] == created_body["authenticity_vs_scam_note"]
    assert det["risk_assessment_status"] == created_body["risk_assessment_status"]
    assert det["ai_generation_confidence"] == (
        "Unavailable" if created_body["pathway_not_validated"] else None
    )
    assert det["why_result_given"] == created_body["why_result_given"]

    # PDF export works and is a valid PDF
    r_pdf = client.get(f"/media/history/{aid}/report.pdf", headers=headers)
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF")
    assert len(r_pdf.content) > 1000


def test_model_status_exposes_both_image_pathways():
    r = client.get("/media/model-status")
    assert r.status_code == 200
    img = r.json()["image"]
    assert "pathways" in img
    assert img["pathways"]["general_ai_image"]["validated_to_target"] is False
    assert img["pathways"]["general_ai_image"]["status"] == "not_validated"
    assert img["pathways"]["general_ai_image"]["selected_model"] is None
    assert img["pathways"]["portrait_manipulation"]["pathway_id"] == "portrait_manipulation"


def test_solar_logo_auto_routes_to_general_ai_not_portrait(auth_ctx):
    headers, created_ids, _ = auth_ctx
    logo_bytes = _make_solar_logo_png_bytes()
    r = client.post(
        "/media/analyze/image",
        files={"file": (f"solar_logo_{uuid.uuid4().hex[:5]}.png", logo_bytes, "image/png")},
        data={"consent": "true", "image_mode": "auto"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    created_ids.append(body["id"])
    _assert_general_ai_unvalidated(body, "auto")
    assert body["assessment_category"] == (
        "AI-Generated (Temporary Assumption — Not Model Verified)"
    )
    assert body["assessment_rationale"] == GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
    assert "No strong signs of manipulation detected." not in body["assessment_category"]
    assert body["manipulation_score"] is None
    _assert_history_and_pdf_consistency(headers, body)


@pytest.mark.parametrize("requested_mode", ["auto", "portrait"])
def test_non_face_image_does_not_call_portrait_model(auth_ctx, requested_mode):
    headers, created_ids, _ = auth_ctx
    logo_bytes = _make_solar_logo_png_bytes()
    with patch.object(
        media_routes.media_orchestrator.image_agent,
        "analyze_image_file",
    ) as portrait_model:
        response = client.post(
            "/media/analyze/image",
            files={"file": (f"no_face_{uuid.uuid4().hex[:6]}.png", logo_bytes, "image/png")},
            data={"consent": "true", "image_mode": requested_mode},
            headers=headers,
        )
    assert response.status_code == 200, response.text
    body = response.json()
    created_ids.append(body["id"])
    portrait_model.assert_not_called()
    _assert_general_ai_unvalidated(body, requested_mode)


def test_genuine_artwork_logo_never_scored_by_portrait_model(auth_ctx):
    headers, created_ids, _ = auth_ctx
    assert SECUREX_LOGO.exists()
    r = client.post(
        "/media/analyze/image",
        files={"file": ("securex_logo.png", SECUREX_LOGO.read_bytes(), "image/png")},
        data={"consent": "true", "image_mode": "auto"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    created_ids.append(body["id"])
    _assert_general_ai_unvalidated(body, "auto")
    _assert_history_and_pdf_consistency(headers, body)


def test_explicit_portrait_mode_on_logo_skips_model_honestly(auth_ctx):
    headers, created_ids, _ = auth_ctx
    logo_bytes = _make_solar_logo_png_bytes()
    r = client.post(
        "/media/analyze/image",
        files={"file": ("solar_portrait_mode.png", logo_bytes, "image/png")},
        data={"consent": "true", "image_mode": "portrait"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    created_ids.append(body["id"])
    assert body["image_pathway"] == "general_ai_image"
    assert body["portrait_model_skipped"] is True
    assert body["manipulation_score"] is None
    assert body["score_type"] == "none"
    assert body["assessment_category"] == CATEGORY_GENERAL_AI_UNVALIDATED
    _assert_history_and_pdf_consistency(headers, body)


def test_portrait_with_face_detection_failure_is_inconclusive(auth_ctx):
    headers, created_ids, _ = auth_ctx
    assert REAL_PORTRAIT.exists()
    quality_without_face = {
        "agent": "media_quality_agent",
        "status": "completed",
        "processing_time_ms": 0,
        "quality_tier": "good",
        "warnings": ["No clear human portrait face was detected."],
        "metrics": {"face_count": 0, "has_portrait_face": False},
    }
    with patch.object(
        media_routes.media_orchestrator.quality_agent,
        "assess_image",
        return_value=quality_without_face,
    ):
        response = client.post(
            "/media/analyze/image",
            files={"file": (REAL_PORTRAIT.name, REAL_PORTRAIT.read_bytes(), "image/png")},
            data={"consent": "true", "image_mode": "auto"},
            headers=headers,
        )
    assert response.status_code == 200, response.text
    body = response.json()
    created_ids.append(body["id"])
    assert body["image_pathway"] == "general_ai_image"
    assert body["assessment_category"] == CATEGORY_GENERAL_AI_UNVALIDATED
    assert body["manipulation_score"] is None
    assert not any(
        detector.get("agent") == "image_analysis_agent"
        for detector in body["detector_outputs"]
    )
    assert "No strong signs of manipulation detected." not in body["assessment_category"]
    _assert_history_and_pdf_consistency(headers, body)


def test_ai_generated_illustration_and_photo_and_real_photo(auth_ctx):
    headers, created_ids, _ = auth_ctx
    samples = [
        ("ai_illustration", AI_ILLUSTRATION_JL, "auto"),
        ("ai_photo_flux", AI_PHOTO_FLUX, "auto"),
        ("real_photo_web", REAL_PHOTO_WEB, "auto"),
    ]
    tested = 0
    for tag, path, mode in samples:
        if not path.exists():
            continue
        tested += 1
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        r = client.post(
            "/media/analyze/image",
            files={"file": (f"{tag}{path.suffix}", path.read_bytes(), mime)},
            data={"consent": "true", "image_mode": mode},
            headers=headers,
        )
        assert r.status_code == 200, f"{tag}: {r.text}"
        body = r.json()
        created_ids.append(body["id"])
        _assert_general_ai_unvalidated(body, mode)
    if tested == 0:
        pytest.skip("Optional scratch AI/real non-portrait image samples not present.")


def test_genuine_and_manipulated_portraits_use_portrait_pathway(auth_ctx):
    headers, created_ids, _ = auth_ctx
    assert REAL_PORTRAIT.exists() and FAKE_PORTRAIT.exists()

    # Genuine portrait
    r_real = client.post(
        "/media/analyze/image",
        files={"file": (REAL_PORTRAIT.name, REAL_PORTRAIT.read_bytes(), "image/png")},
        data={"consent": "true", "image_mode": "auto"},
        headers=headers,
    )
    assert r_real.status_code == 200, r_real.text
    b_real = r_real.json()
    created_ids.append(b_real["id"])
    assert b_real["image_pathway"] == "portrait_manipulation"
    assert b_real["portrait_model_skipped"] is False
    assert b_real["manipulation_score"] is not None
    assert b_real["score_type"] == "uncalibrated_model_score"
    assert b_real["score_is_calibrated"] is False
    assert b_real["validated_scope"]
    assert b_real["authenticity_vs_scam_note"] == AUTHENTICITY_VS_SCAM_NOTE
    _assert_history_and_pdf_consistency(headers, b_real)

    # Manipulated portrait
    r_fake = client.post(
        "/media/analyze/image",
        files={"file": (FAKE_PORTRAIT.name, FAKE_PORTRAIT.read_bytes(), "image/png")},
        data={"consent": "true", "image_mode": "auto"},
        headers=headers,
    )
    assert r_fake.status_code == 200, r_fake.text
    b_fake = r_fake.json()
    created_ids.append(b_fake["id"])
    assert b_fake["image_pathway"] == "portrait_manipulation"
    assert b_fake["portrait_model_skipped"] is False
    assert b_fake["manipulation_score"] is not None
    assert b_fake["score_is_calibrated"] is False
    assert b_fake["model_limitations"]

    # Explicit general_ai mode on a portrait still routes to general_ai_image (never portrait score)
    r_gen = client.post(
        "/media/analyze/image",
        files={"file": ("portrait_as_general_ai.png", REAL_PORTRAIT.read_bytes(), "image/png")},
        data={"consent": "true", "image_mode": "general_ai"},
        headers=headers,
    )
    assert r_gen.status_code == 200, r_gen.text
    b_gen = r_gen.json()
    created_ids.append(b_gen["id"])
    _assert_general_ai_unvalidated(b_gen, "general_ai")


def test_blurry_portrait_returns_inconclusive(auth_ctx):
    headers, created_ids, _ = auth_ctx
    assert REAL_PORTRAIT.exists()
    blurred_bytes = _blur_image_bytes(REAL_PORTRAIT, radius=6.0)
    r = client.post(
        "/media/analyze/image",
        files={"file": ("blurry_portrait.png", blurred_bytes, "image/png")},
        data={"consent": "true", "image_mode": "portrait"},
        headers=headers,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    created_ids.append(body["id"])
    # Either blur gate marks it Inconclusive or severe blur hides the face (skipped_no_face -> Inconclusive)
    assert "Inconclusive" in body["assessment_category"]
    assert body["score_is_calibrated"] is False


def test_unsupported_images_and_invalid_mode_rejected(auth_ctx):
    headers, _, _ = auth_ctx
    # Unsupported extension
    r_exe = client.post(
        "/media/analyze/image",
        files={"file": ("payload.exe", _make_solar_logo_png_bytes(), "application/octet-stream")},
        data={"consent": "true"},
        headers=headers,
    )
    assert r_exe.status_code == 400

    # Spoofed image bytes
    r_spoof = client.post(
        "/media/analyze/image",
        files={"file": ("fake.png", b"PLAIN TEXT NOT A PNG", "image/png")},
        data={"consent": "true"},
        headers=headers,
    )
    assert r_spoof.status_code == 400

    # Invalid image_mode
    r_mode = client.post(
        "/media/analyze/image",
        files={"file": ("logo.png", _make_solar_logo_png_bytes(), "image/png")},
        data={"consent": "true", "image_mode": "magic_ai"},
        headers=headers,
    )
    assert r_mode.status_code == 400
    assert "image_mode" in r_mode.json()["detail"].lower()
