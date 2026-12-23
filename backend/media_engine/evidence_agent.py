# =========================================================
# SECUREX EVIDENCE & AUTHENTICITY REPORT AGENT
# =========================================================
# Integrates outputs from executed agents WITHOUT blindly
# averaging unrelated scores. Preserves every detector's
# individual score, detects contradictions, checks quality
# sufficiency, and emits one of three plain-English verdicts:
#
#   - "Possible AI-generated or manipulated media."
#   - "No strong signs of manipulation detected."
#   - "Inconclusive – unable to determine reliably."
#
# Every report also returns structured plain-English fields:
#   - what_it_means
#   - why_result_given  (list of real detector evidence lines)
#   - what_to_do_next
#   - score_represents  (what the numerical score means)
#   - score_type        ("uncalibrated_model_score")
#   - reliable_confidence_available (False until calibrated)
#   - reliability_status
#   - modality_summaries (separate visual & audio for video)
#   - video_disclosure / identity_disclaimer
# =========================================================

import time
from typing import Any

from .config import (
    AUTHENTIC_LOW_THRESHOLD,
    GENERAL_AI_IMAGE_STATUS_NOTE,
    IMAGE_BLUR_LAPLACIAN_THRESHOLD,
    IMAGE_PATHWAY_GENERAL_AI,
    IMAGE_PATHWAY_PORTRAIT,
    MANIPULATION_HIGH_THRESHOLD,
    MODEL_REGISTRY,
)

CATEGORY_FLAGGED = "Possible AI-generated or manipulated media."
CATEGORY_LOW = "No strong signs of manipulation detected."
CATEGORY_INCONCLUSIVE = "Inconclusive – unable to determine reliably."
CATEGORY_GENERAL_AI_UNVALIDATED = (
    "AI-Generated (Temporary Assumption — Not Model Verified)"
)
GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE = (
    "Temporary demonstration rule: because no suitable human face was detected, this image is labeled AI-Generated. "
    "This is NOT actual AI-generation detection, and the image's origin has not been verified."
)
RISK_ASSESSMENT_UNAVAILABLE = "Unavailable"
AUTHENTICITY_VS_SCAM_NOTE = (
    "Authenticity detection and scam-risk assessment are separate tasks. "
    "AI-generated or edited media is not automatically fraudulent or dangerous — "
    "always consider the sender, context, and whether money, OTPs, or personal data are requested."
)


def _category_from_score(score: float | None, quality_tier: str) -> tuple[str, str]:
    """
    Map a single uncalibrated manipulation score [0..1] into a plain-English
    verdict while respecting media quality warnings.
    """
    if score is None:
        return (
            CATEGORY_INCONCLUSIVE,
            "The AI detection model could not run or is unavailable locally, so SecureX could not check this file.",
        )

    if score >= MANIPULATION_HIGH_THRESHOLD:
        if quality_tier == "low":
            return (
                CATEGORY_INCONCLUSIVE,
                "The model noticed unusual patterns, but this file has low quality "
                "(such as blur, heavy compression, noise, or very short length). "
                "Because poor quality can confuse AI detectors, SecureX marked this result as Inconclusive.",
            )
        return (
            CATEGORY_FLAGGED,
            "The detector found patterns that strongly resemble AI-generated or manipulated media "
            "from the examples it was trained on.",
        )

    if score <= AUTHENTIC_LOW_THRESHOLD:
        return (
            CATEGORY_LOW,
            "The detector did not find strong signs of AI generation or manipulation in this file. "
            "However, no detector catches every fake, so this is not proof that the file is genuine.",
        )

    return (
        CATEGORY_INCONCLUSIVE,
        "The model score fell in the uncertain middle range, so SecureX cannot reliably tell "
        "whether this media is genuine or altered.",
    )


def _pct_int(score: float | None) -> int | None:
    """Half-up percentage rounding so Python backend and JS Math.round() always agree."""
    if score is None:
        return None
    import math
    return int(math.floor(float(score) * 100.0 + 0.5))


def _format_pct(score: float | None) -> str:
    val = _pct_int(score)
    return "N/A" if val is None else f"{val}%"


class EvidenceReportAgent:
    name = "evidence_and_report_agent"

    def build_report(
        self,
        media_type: str,
        file_info: dict[str, Any],
        quality_result: dict[str, Any],
        provenance_result: dict[str, Any],
        primary_outputs: dict[str, Any],
        tools_executed: list[dict[str, Any]],
        total_elapsed_ms: int,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        evidence_items: list[dict[str, str]] = []
        why_lines: list[str] = []
        quality_warnings: list[str] = list(quality_result.get("warnings", []))
        quality_tier = quality_result.get("quality_tier", "moderate")

        contradictions: list[str] = []
        primary_score: float | None = None
        primary_model_id: str | None = None
        primary_model_version: str | None = None
        assessment_category = CATEGORY_INCONCLUSIVE
        assessment_rationale = ""
        model_unavailable = False
        pathway_not_validated = False
        portrait_model_skipped = False
        image_pathway = None
        requested_image_mode = None
        validated_scope = None
        model_limitations = None
        score_type = "uncalibrated_model_score"
        detector_records: list[dict[str, Any]] = []
        modality_summaries: dict[str, Any] = {}
        score_represents = ""
        video_disclosure = None
        identity_disclaimer = None

        # -------------------------------------------------
        # IMAGE (TWO STRICTLY SEPARATE PATHWAYS)
        # -------------------------------------------------
        if media_type == "image":
            img_res = primary_outputs.get("image_analysis", {})
            img_status = img_res.get("status")
            requested_image_mode = img_res.get("requested_image_mode") or "auto"

            q_metrics = quality_result.get("metrics") or {}
            face_count = int(q_metrics.get("face_count", 0))
            has_portrait = q_metrics.get("has_portrait_face") is True
            lap_var = q_metrics.get("sharpness_laplacian_var")
            is_blurry = bool(
                q_metrics.get("is_blurry")
                or (lap_var is not None and float(lap_var) < IMAGE_BLUR_LAPLACIAN_THRESHOLD)
            )

            requested_pathway = img_res.get("image_pathway")
            use_general_ai_pathway = (
                requested_image_mode == "general_ai"
                or requested_pathway == IMAGE_PATHWAY_GENERAL_AI
                or img_status in {"not_validated", "skipped_no_face"}
                or not has_portrait
            )
            if use_general_ai_pathway:
                image_pathway = IMAGE_PATHWAY_GENERAL_AI
                img_status = "not_validated"
                model_unavailable = primary_outputs.get("image_analysis", {}).get("status") == "unavailable"
                portrait_model_skipped = True
                primary_model_id = None
                primary_model_version = None
                detector_records.append({
                    "agent": "general_ai_image_router",
                    "status": "not_validated",
                    "image_pathway": IMAGE_PATHWAY_GENERAL_AI,
                    "requested_image_mode": requested_image_mode,
                    "portrait_model_skipped": True,
                    "model_id": None,
                    "model_version": None,
                    "task_scope": "general_ai_generated_image_detection",
                    "raw_manipulation_score": None,
                    "raw_authentic_score": None,
                    "score_is_calibrated": False,
                    "error": GENERAL_AI_IMAGE_STATUS_NOTE,
                })
            else:
                image_pathway = IMAGE_PATHWAY_PORTRAIT
                portrait_model_skipped = bool(img_res.get("portrait_model_skipped", False))
                primary_model_id = img_res.get("model_id")
                primary_model_version = img_res.get("model_version")
                detector_records.append(img_res)

            # Pathway A: General AI-generated image (logos, illustrations, artwork, non-portrait photos)
            if use_general_ai_pathway:
                pathway_not_validated = True
                portrait_model_skipped = True
                primary_score = None
                primary_model_id = None
                primary_model_version = None
                score_type = "none"
                assessment_category = CATEGORY_GENERAL_AI_UNVALIDATED
                validated_scope = (
                    GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
                )
                model_limitations = GENERAL_AI_IMAGE_STATUS_NOTE
                assessment_rationale = GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
                if requested_image_mode == "general_ai":
                    why_lines.append(
                        "You selected General AI-Image Detection (for logos, illustrations, artwork, and photographs), so the portrait detector was intentionally skipped."
                    )
                else:
                    why_lines.append(
                        "No clear human portrait face was detected. This image may be a logo, illustration, artwork, product, scene, or another non-portrait image."
                    )
                why_lines.append(
                    GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
                )
                evidence_items.append({
                    "source_agent": "general_ai_image_router",
                    "severity": "limitation",
                    "category": "general_ai_pathway_unvalidated",
                    "message": GENERAL_AI_IMAGE_STATUS_NOTE,
                })
                modality_summaries["general_ai_image"] = {
                    "title": "General AI-Image Check (Logos, Artwork & Photos)",
                    "pathway_id": IMAGE_PATHWAY_GENERAL_AI,
                    "status": "not_validated",
                    "category": CATEGORY_GENERAL_AI_UNVALIDATED,
                    "score": None,
                    "score_pct": None,
                    "scope_note": validated_scope,
                    "summary": assessment_rationale,
                }
                score_represents = (
                    "AI-generation confidence: Unavailable. This result is a temporary assumption, not a model-verified finding."
                )

            # Pathway B (explicit portrait mode), but no human face detected
            elif img_status == "skipped_no_face":
                portrait_model_skipped = True
                primary_score = None
                primary_model_id = None
                primary_model_version = None
                score_type = "none"
                assessment_category = CATEGORY_INCONCLUSIVE
                validated_scope = MODEL_REGISTRY["image_deepfake"]["validated_scope"]
                model_limitations = MODEL_REGISTRY["image_deepfake"]["limitations"]
                assessment_rationale = (
                    "Portrait Manipulation Detection requires a clear human face, but none was detected "
                    "in this image. SecureX skipped the portrait detector so it does not produce a "
                    "misleading Real or Fake verdict for a logo, illustration, artwork, or scene."
                )
                why_lines.append(
                    "You selected Portrait Manipulation Detection, but YuNet face detection found no clear human portrait face in this image."
                )
                why_lines.append(
                    "Switch to 'Auto' or 'General AI Image' for logos, illustrations, artwork, and non-portrait photographs."
                )
                evidence_items.append({
                    "source_agent": "image_analysis_agent",
                    "severity": "warning",
                    "category": "portrait_no_face_skipped",
                    "message": "Portrait manipulation model was skipped because no clear human portrait face was detected.",
                })
                modality_summaries["portrait_manipulation"] = {
                    "title": "Portrait Manipulation Check (Faces & Face Swaps)",
                    "pathway_id": IMAGE_PATHWAY_PORTRAIT,
                    "status": "skipped_no_face",
                    "category": CATEGORY_INCONCLUSIVE,
                    "score": None,
                    "score_pct": None,
                    "scope_note": validated_scope,
                    "summary": assessment_rationale,
                }
                score_represents = (
                    "No numerical score was issued because no human portrait face was found for the "
                    "portrait manipulation detector."
                )

            # Pathway B: Portrait manipulation detection on detected human portrait
            elif img_status == "completed":
                validated_scope = MODEL_REGISTRY["image_deepfake"]["validated_scope"]
                model_limitations = MODEL_REGISTRY["image_deepfake"]["limitations"]
                score_represents = (
                    "How closely this portrait photo matches patterns seen in manipulated or deepfake "
                    "portrait examples during training (0% = closer to real portrait patterns, "
                    "100% = closer to manipulated portrait patterns). This does NOT measure general "
                    "AI-generated artwork, logos, or scam risk."
                )
                full_score = float(img_res["raw_manipulation_score"])
                primary_score = full_score

                if is_blurry:
                    assessment_category = CATEGORY_INCONCLUSIVE
                    assessment_rationale = (
                        "This portrait appears blurry or heavily smoothed, which reduces detector reliability "
                        "and can distort real vs. manipulated scores. SecureX marked this result as Inconclusive."
                    )
                    why_lines.append(
                        f"Sharpness check flagged this image as blurry (Laplacian variance {lap_var:.1f} < {IMAGE_BLUR_LAPLACIAN_THRESHOLD:.0f})."
                    )
                    why_lines.append(
                        f"For transparency, the portrait detector's raw uncalibrated score was {_format_pct(full_score)}, "
                        "but it is NOT treated as a reliable verdict on blurry images."
                    )
                else:
                    assessment_category, assessment_rationale = _category_from_score(
                        full_score, quality_tier
                    )
                    if assessment_category == CATEGORY_FLAGGED:
                        why_lines.append(
                            f"The portrait manipulation detector gave a high score ({_format_pct(full_score)} raw uncalibrated score)."
                        )
                    elif assessment_category == CATEGORY_LOW:
                        why_lines.append(
                            f"The portrait manipulation detector gave a low score ({_format_pct(full_score)} raw uncalibrated score)."
                        )
                    else:
                        why_lines.append(
                            f"The portrait manipulation detector gave a score of {_format_pct(full_score)} (raw uncalibrated score), which was not reliable enough for a clear verdict."
                        )

                if has_portrait and face_count > 0:
                    why_lines.append(
                        f"SecureX detected {face_count} clear human face(s) and routed this image to the Portrait Manipulation pathway (full-image check primary)."
                    )

                face_res = img_res.get("face_crop_result")
                if face_res:
                    face_score = float(face_res["raw_manipulation_score"])
                    why_lines.append(
                        f"On the zoomed-in face area alone (informational check), the detector gave a raw score of {_format_pct(face_score)}. "
                        "Tight face crops are not used to override the verdict because this model produces higher false-positive scores on tightly cropped real faces."
                    )
                    evidence_items.append({
                        "source_agent": "image_analysis_agent",
                        "severity": "info",
                        "category": "face_crop_analysis",
                        "message": (
                            f"Informational face-crop uncalibrated manipulation score: {face_score:.2f} "
                            f"(label: {face_res['predicted_label']}). "
                            "Kept informational only — empirical audit showed tight face crops raised FPR on real portraits "
                            "(0.04 -> 0.28) and Celeb-DF v2 real videos (0.00 -> 0.83) on this full-image ViT checkpoint."
                        ),
                    })
                    if abs(full_score - face_score) >= 0.35:
                        contradictions.append(
                            f"The full image ({_format_pct(full_score)}) and the zoomed-in face crop "
                            f"({_format_pct(face_score)}) differed noticeably. On this model, tight crops "
                            "frequently score real faces higher, so the full-image score remains primary."
                        )

                sec_res = img_res.get("secondary_ai_generated_result")
                if sec_res:
                    sec_score = float(sec_res["raw_manipulation_score"])
                    why_lines.append(
                        f"The optional AI-generated image checker gave a raw score of {_format_pct(sec_score)}."
                    )
                    evidence_items.append({
                        "source_agent": "image_analysis_agent",
                        "severity": "indicator" if sec_score >= MANIPULATION_HIGH_THRESHOLD else "info",
                        "category": "ai_generated_check",
                        "message": (
                            f"Secondary AI-generated image detector ({sec_res['model_id']}) "
                            f"uncalibrated artificial score: {sec_score:.2f}."
                        ),
                    })
                    if abs(full_score - sec_score) >= 0.40:
                        contradictions.append(
                            "The portrait manipulation checker and the AI-generated image checker gave noticeably different results."
                        )

                evidence_items.append({
                    "source_agent": "image_analysis_agent",
                    "severity": "indicator" if (not is_blurry and full_score >= MANIPULATION_HIGH_THRESHOLD) else "info",
                    "category": "model_score",
                    "message": (
                        f"Portrait manipulation full-image uncalibrated score: {full_score:.2f} "
                        f"(predicted label: {img_res.get('predicted_label')}). "
                        "This is a softmax output, NOT a calibrated probability."
                    ),
                })

                if q_metrics.get("width") and q_metrics.get("height"):
                    if min(q_metrics["width"], q_metrics["height"]) < 224:
                        why_lines.append(
                            f"The image resolution is small ({q_metrics['width']}×{q_metrics['height']} px), which lowers reliability."
                        )
                    elif quality_tier == "good":
                        why_lines.append(
                            f"Image clarity and size ({q_metrics['width']}×{q_metrics['height']} px) looked suitable for checking."
                        )
                for w in quality_warnings:
                    if "No clear human portrait face" not in w and "No clear frontal face" not in w:
                        why_lines.append(w)

                modality_summaries["portrait_manipulation"] = {
                    "title": "Portrait Manipulation Check (Faces & Face Swaps)",
                    "pathway_id": IMAGE_PATHWAY_PORTRAIT,
                    "status": "completed",
                    "category": assessment_category,
                    "score": round(full_score, 4),
                    "score_pct": _pct_int(full_score),
                    "scope_note": validated_scope,
                    "summary": assessment_rationale,
                }
            else:
                model_unavailable = True
                score_type = "none"
                assessment_category = CATEGORY_INCONCLUSIVE
                assessment_rationale = (
                    "The local portrait manipulation AI model is currently unavailable, so SecureX could not analyze this portrait."
                )
                why_lines.append(
                    img_res.get("error") or "The image detection model file is missing or failed to load."
                )

        # -------------------------------------------------
        # AUDIO
        # -------------------------------------------------
        elif media_type == "audio":
            aud_res = primary_outputs.get("audio_analysis", {})
            primary_model_id = aud_res.get("model_id")
            primary_model_version = aud_res.get("model_version")
            detector_records.append(aud_res)
            identity_disclaimer = (
                "Important: This audio check only looks for signs of computer-generated or edited speech. "
                "It CANNOT verify who is speaking (it cannot prove a caller is a family member, friend, or official)."
            )
            score_represents = (
                "How closely the speech recording matches patterns of synthetic or spoofed speech "
                "seen during training (0% = closer to natural speech patterns, "
                "100% = closer to synthetic speech patterns)."
            )

            if aud_res.get("status") == "completed":
                primary_score = float(aud_res["raw_manipulation_score"])
                speech_suitable = quality_result.get("speech_suitable", True)
                ws = aud_res.get("window_stats", {})
                n_win = ws.get("windows_analyzed", 1)

                if not speech_suitable:
                    assessment_category = CATEGORY_INCONCLUSIVE
                    assessment_rationale = (
                        "This recording does not sound like clear, usable human speech "
                        "(for example, it may be a tone, noise, silence, or too short). "
                        "SecureX withheld the AI model's raw score so it does not falsely label non-speech as a cloned voice."
                    )
                    why_lines.append(
                        "The audio failed SecureX's speech-suitability check, so the AI voice score was NOT used to decide the result."
                    )
                    for sr in quality_result.get("speech_suitability_reasons", []):
                        why_lines.append(sr)
                    why_lines.append(
                        f"For transparency, the model's raw out-of-distribution score was {_format_pct(primary_score)}, but it is NOT reliable evidence here."
                    )
                    evidence_items.append({
                        "source_agent": "media_quality_agent",
                        "severity": "warning",
                        "category": "non_speech_or_unsuitable",
                        "message": (
                            f"Raw out-of-distribution uncalibrated model score was {primary_score:.2f} "
                            f"(label: {aud_res.get('predicted_label')}), withheld from classification "
                            "because the clip does not resemble suitable human speech."
                        ),
                    })
                else:
                    assessment_category, assessment_rationale = _category_from_score(
                        primary_score, quality_tier
                    )
                    why_lines.append(
                        f"The audio passed speech-suitability checks and was analyzed across {n_win} short segment(s)."
                    )
                    if assessment_category == CATEGORY_FLAGGED:
                        why_lines.append(
                            f"The voice detector saw strong synthetic-speech patterns (average raw score {_format_pct(primary_score)})."
                        )
                    elif assessment_category == CATEGORY_LOW:
                        why_lines.append(
                            f"The voice detector found low synthetic-speech indicators (average raw score {_format_pct(primary_score)})."
                        )
                    else:
                        why_lines.append(
                            f"The voice detector score ({_format_pct(primary_score)}) was uncertain or affected by recording quality."
                        )

                    if ws.get("score_spread", 0) >= 0.40:
                        contradictions.append(
                            f"Different parts of the recording gave very different scores "
                            f"(lowest {_format_pct(ws['min_score'])}, highest {_format_pct(ws['max_score'])}). "
                            "This can happen with background noise or mixed real and AI-generated clips."
                        )
                        why_lines.append(
                            f"Scores varied widely across segments (from {_format_pct(ws['min_score'])} to {_format_pct(ws['max_score'])})."
                        )
                        if assessment_category == CATEGORY_LOW:
                            assessment_category = CATEGORY_INCONCLUSIVE
                            assessment_rationale = (
                                "The average score was low, but at least one part of the audio looked very different, "
                                "so SecureX marked this result as Inconclusive."
                            )

                for w in quality_warnings:
                    if not w.startswith("Speech-suitability gate:"):
                        why_lines.append(w)

                evidence_items.append({
                    "source_agent": "audio_analysis_agent",
                    "severity": (
                        "indicator"
                        if (speech_suitable and primary_score >= MANIPULATION_HIGH_THRESHOLD)
                        else "info"
                    ),
                    "category": "audio_antispoof_score",
                    "message": (
                        f"Mean uncalibrated spoof score across {n_win} window(s): "
                        f"{primary_score:.2f} (predicted: {aud_res.get('predicted_label')})."
                        + (" [Informational only — failed speech-suitability gate]" if not speech_suitable else "")
                    ),
                })
                evidence_items.append({
                    "source_agent": "audio_analysis_agent",
                    "severity": "limitation",
                    "category": "speaker_identity",
                    "message": (
                        "Anti-spoofing detects synthetic speech artifacts ONLY. "
                        "It CANNOT verify who is speaking (do not infer family, police, or official identity)."
                    ),
                })

                modality_summaries["audio"] = {
                    "title": "Speech Check (Synthetic / Manipulated Audio)",
                    "category": assessment_category,
                    "score": round(primary_score, 4) if speech_suitable else None,
                    "score_pct": _pct_int(primary_score) if speech_suitable else None,
                    "speech_suitable": speech_suitable,
                    "identity_disclaimer": identity_disclaimer,
                    "summary": assessment_rationale,
                }
            else:
                model_unavailable = True
                assessment_category = CATEGORY_INCONCLUSIVE
                assessment_rationale = (
                    "The local audio AI model is currently unavailable, so SecureX could not check this recording."
                )
                why_lines.append(
                    aud_res.get("error") or "The audio detection model file is missing or failed to load."
                )

        # -------------------------------------------------
        # VIDEO (separate Visual & Audio cards + Overall)
        # -------------------------------------------------
        elif media_type == "video":
            vid_res = primary_outputs.get("video_analysis", {})
            visual = vid_res.get("visual_analysis") or {}
            audio = vid_res.get("audio_analysis") or {}
            av_cons = vid_res.get("audio_video_consistency") or {}

            video_disclosure = (
                "Current limitation: SecureX checks selected still frames from the video and its "
                "extracted audio track separately. It is NOT a full frame-by-frame temporal video "
                "deepfake model and can miss subtle or high-realism face-swap videos."
            )
            identity_disclaimer = (
                "When speech is present, the audio check only looks for synthetic-speech patterns "
                "and CANNOT verify who is speaking."
            )
            score_represents = (
                "For video, visual and suitable extracted audio are analyzed separately — unrelated "
                "model scores are never averaged together."
            )

            a_quality = vid_res.get("audio_quality") or {}
            a_speech_suitable = a_quality.get("speech_suitable", True)
            audio_withheld = a_speech_suitable is False
            if visual:
                detector_records.append({
                    "agent": "video_visual_frame_detector",
                    "status": visual.get("status", "unavailable"),
                    "model_id": visual.get("model_id"),
                    "model_version": visual.get("model_version"),
                    "task_scope": "frame_based_visual_deepfake_classification",
                    "raw_manipulation_score": visual.get("mean_manipulation_score"),
                    "score_is_calibrated": False,
                    "details": visual,
                })
            if audio and not audio_withheld:
                detector_records.append(audio)

            visual_ok = visual.get("status") == "completed" and visual.get("mean_manipulation_score") is not None
            audio_ok = audio.get("status") == "completed" and audio.get("raw_manipulation_score") is not None
            audio_usable = audio_ok and a_speech_suitable

            v_score = float(visual["mean_manipulation_score"]) if visual_ok else None
            a_score = float(audio["raw_manipulation_score"]) if audio_ok else None

            if visual_ok:
                primary_model_id = visual.get("model_id")
                primary_model_version = visual.get("model_version")
                primary_score = v_score
                score_represents = (
                    "The video score is the average raw uncalibrated score across sampled still "
                    "frames only. Suitable extracted audio is scored separately."
                )
            elif audio_usable:
                primary_model_id = audio.get("model_id")
                primary_model_version = audio.get("model_version")
                primary_score = a_score
                score_represents = (
                    "Visual analysis was unavailable, so the overall score represents only the "
                    "suitable extracted audio track's uncalibrated synthetic-speech score."
                )
                score_type = "uncalibrated_model_score"

            if not visual_ok and not audio_usable and not audio_withheld:
                model_unavailable = True
                assessment_category = CATEGORY_INCONCLUSIVE
                assessment_rationale = (
                    "Neither the visual frame detector nor the audio detector was available, so SecureX could not check this video."
                )
                why_lines.append("Local AI detection models were unavailable or failed to run.")
            else:
                v_cat, v_rat = _category_from_score(v_score, quality_tier) if visual_ok else (None, "Visual frame check was unavailable.")
                a_quality_tier = a_quality.get("quality_tier", "moderate")
                speech_reasons = a_quality.get("speech_suitability_reasons", [])

                if audio_withheld:
                    a_cat = CATEGORY_INCONCLUSIVE
                    a_rat = "Audio analysis not performed — insufficient suitable speech detected."
                    if audio:
                        a_rat = (
                            "Audio analysis not performed — insufficient suitable speech detected. "
                            "The extracted track failed SecureX's speech-suitability check."
                        )
                    why_lines.append(a_rat)
                    for reason in speech_reasons:
                        why_lines.append(str(reason))
                    evidence_items.append({
                        "source_agent": "media_quality_agent",
                        "severity": "warning",
                        "category": "video_audio_non_speech",
                        "message": a_rat,
                    })
                elif audio_ok:
                    a_cat, a_rat = _category_from_score(a_score, a_quality_tier)
                else:
                    a_cat = None
                    a_rat = (
                        "This video has no usable audio track, so only sampled visual frames were checked."
                        if not (vid_res.get("video_metadata") or {}).get("has_audio")
                        else "Audio detector was unavailable for this video."
                    )

                modality_summaries["visual"] = {
                    "title": "Visual Analysis (Sampled Frames Only)",
                    "status": "completed" if visual_ok else "unavailable",
                    "category": v_cat or CATEGORY_INCONCLUSIVE,
                    "score": round(v_score, 4) if visual_ok else None,
                    "score_pct": _pct_int(v_score) if visual_ok else None,
                    "frames_analyzed": visual.get("frames_analyzed", 0),
                    "flagged_frames_count": visual.get("flagged_frames_count", 0),
                    "max_frame_score": visual.get("max_manipulation_score"),
                    "face_crop_mean_score": visual.get("face_crop_mean_score"),
                    "summary": v_rat,
                }
                modality_summaries["audio"] = {
                    "title": (
                        "Audio Analysis (Extracted Track — Overall Score)"
                        if audio_usable and not visual_ok
                        else "Audio Analysis (Extracted Track)"
                    ),
                    "status": (
                        "withheld"
                        if audio_withheld
                        else "completed"
                        if audio_ok
                        else ("no_audio" if not (vid_res.get("video_metadata") or {}).get("has_audio") else "unavailable")
                    ),
                    "category": a_cat or "Not analyzed",
                    "score": round(a_score, 4) if (audio_ok and a_speech_suitable) else None,
                    "score_pct": _pct_int(a_score) if (audio_ok and a_speech_suitable) else None,
                    "raw_score_withheld": audio_withheld,
                    "speech_suitable": a_speech_suitable if audio_withheld or audio_ok else None,
                    "analysis_status": "not_performed" if audio_withheld else ("completed" if audio_usable else "unavailable"),
                    "speech_suitability_reasons": speech_reasons if audio_withheld else [],
                    "summary": a_rat,
                }

                if v_cat == CATEGORY_FLAGGED or a_cat == CATEGORY_FLAGGED:
                    assessment_category = CATEGORY_FLAGGED
                    parts = []
                    if v_cat == CATEGORY_FLAGGED:
                        parts.append(f"sampled visual frames ({_format_pct(v_score)} average raw score)")
                    if a_cat == CATEGORY_FLAGGED:
                        parts.append(f"extracted audio track ({_format_pct(a_score)} average raw score)")
                    assessment_rationale = (
                        "Strong manipulation-pattern signals were detected in the " + " and ".join(parts) + "."
                    )
                    if (v_cat == CATEGORY_LOW and a_cat == CATEGORY_FLAGGED) or (
                        a_cat == CATEGORY_LOW and v_cat == CATEGORY_FLAGGED
                    ):
                        contradictions.append(
                            "The video frames and the audio track disagreed strongly. A real video can be paired with AI-cloned audio, or vice versa."
                        )
                elif v_cat == CATEGORY_INCONCLUSIVE or a_cat == CATEGORY_INCONCLUSIVE:
                    assessment_category = CATEGORY_INCONCLUSIVE
                    assessment_rationale = (
                        "At least one checked part (sampled visual frames or extracted audio) gave an uncertain or unsuitable result."
                    )
                else:
                    assessment_category = CATEGORY_LOW
                    assessment_rationale = (
                        "No strong signs of manipulation were seen in the sampled frames or available audio. "
                        "Because only selected still frames are checked, realistic face-swap videos can still be missed."
                    )

                if visual_ok:
                    n_fr = visual.get("frames_analyzed", 0)
                    fl_fr = visual.get("flagged_frames_count", 0)
                    max_fr = visual.get("max_manipulation_score")
                    why_lines.append(
                        f"Visual check sampled {n_fr} still frame(s): average raw score {_format_pct(v_score)}, highest single frame {_format_pct(max_fr)}, with {fl_fr} frame(s) above the alert threshold."
                    )
                    evidence_items.append({
                        "source_agent": "video_analysis_agent",
                        "severity": "indicator" if (v_score or 0) >= MANIPULATION_HIGH_THRESHOLD else "info",
                        "category": "video_frame_visual_score",
                        "message": (
                            f"Frame-based visual mean score: {v_score:.2f} "
                            f"(max frame: {max_fr}, flagged frames: {fl_fr}/{n_fr})."
                        ),
                    })
                    if fl_fr > 0 and assessment_category != CATEGORY_FLAGGED:
                        contradictions.append(
                            f"{fl_fr} individual frame(s) showed elevated signals even though the overall average was lower."
                        )
                        why_lines.append(
                            f"Although the average visual score was lower, {fl_fr} individual frame(s) scored high and deserve caution."
                        )

                if audio_ok and a_speech_suitable:
                    why_lines.append(
                        f"Audio check on the extracted track gave a raw synthetic-speech score of {_format_pct(a_score)}."
                    )
                elif not (vid_res.get("video_metadata") or {}).get("has_audio"):
                    why_lines.append("No audio track was found in this video, so only visual frames were checked.")

                if audio_usable:
                    evidence_items.append({
                        "source_agent": "audio_analysis_agent",
                        "severity": "indicator" if (a_score or 0) >= MANIPULATION_HIGH_THRESHOLD else "info",
                        "category": "video_audio_score",
                        "message": f"Extracted audio track mean uncalibrated spoof score: {a_score:.2f}.",
                    })
                elif audio and audio.get("status") == "unavailable":
                    evidence_items.append({
                        "source_agent": "audio_analysis_agent",
                        "severity": "limitation",
                        "category": "audio_unavailable",
                        "message": "Video audio track could not be checked because the audio model is unavailable.",
                    })

                if av_cons.get("status") == "completed":
                    for note in av_cons.get("notes", []):
                        evidence_items.append({
                            "source_agent": "video_analysis_agent",
                            "severity": "warning" if "mismatch" in note.lower() else "info",
                            "category": "av_consistency",
                            "message": note,
                        })
                        if "mismatch" in note.lower():
                            why_lines.append(note)

            if not visual_ok and audio_withheld:
                primary_score = None
                primary_model_id = None
                primary_model_version = None
                score_type = "none"
                score_represents = (
                    "No overall score was issued because visual analysis was unavailable and "
                    "the extracted audio did not pass speech-suitability checks."
                )

            evidence_items.append({
                "source_agent": "video_analysis_agent",
                "severity": "limitation",
                "category": "frame_based_limitation",
                "message": vid_res.get("temporal_limitation_note", video_disclosure),
            })

        if provenance_result.get("editing_software_hints"):
            why_lines.append(
                "Embedded file metadata contained editing or AI-tool software names (note: metadata can be altered or stripped)."
            )
        for c in contradictions:
            why_lines.append(c)

        dedup_why: list[str] = []
        for line in why_lines:
            clean = str(line).strip()
            if clean and clean not in dedup_why:
                dedup_why.append(clean)

        for w in quality_warnings:
            evidence_items.append({
                "source_agent": "media_quality_agent",
                "severity": "warning",
                "category": "quality_warning",
                "message": w,
            })

        for c in contradictions:
            evidence_items.append({
                "source_agent": self.name,
                "severity": "warning",
                "category": "contradiction",
                "message": c,
            })

        for hint in provenance_result.get("editing_software_hints", []):
            evidence_items.append({
                "source_agent": "provenance_verification_agent",
                "severity": "warning",
                "category": "metadata_software_hint",
                "message": hint,
            })

        for note in provenance_result.get("notes", []):
            evidence_items.append({
                "source_agent": "provenance_verification_agent",
                "severity": "info",
                "category": "provenance",
                "message": note,
            })

        what_it_means = assessment_rationale
        recommended_action = self._build_recommended_action(
            media_type,
            assessment_category,
            model_unavailable=model_unavailable,
            pathway_not_validated=pathway_not_validated,
        )

        if pathway_not_validated:
            confidence_note = (
                "AI-generation confidence: Unavailable. "
                + GENERAL_AI_IMAGE_UNAVAILABLE_MESSAGE
            )
            reliability_status = "Temporary assumption — not model verified"
        elif score_type == "none" and not model_unavailable:
            if media_type == "video":
                confidence_note = (
                    "No overall score was issued because no valid visual score was available and "
                    "the extracted audio did not pass speech-suitability checks."
                )
                reliability_status = "Not applicable — no suitable audio or visual score available"
            else:
                confidence_note = (
                    "No model score was issued because the uploaded image did not match the selected detector's scope "
                    "(no clear human portrait face was detected)."
                )
                reliability_status = "Not applicable — no portrait face detected"
        elif model_unavailable:
            confidence_note = (
                "No model score was issued because the required local AI model is unavailable."
            )
            reliability_status = "Unavailable — local model did not run"
        else:
            confidence_note = (
                "This percentage is an uncalibrated model score (0–100%), NOT the probability that the file is fake "
                "or genuine. A statistically reliable confidence estimate is NOT available because the models have "
                "not been calibrated on a large, diverse held-out dataset. Decision thresholds: >= 65% flags possible "
                "manipulation (when quality is sufficient), <= 35% shows no strong signs, and 36–64% is Inconclusive."
            )
            reliability_status = "Limited (uncalibrated score — no calibrated probability available)"

        saliency_b64 = None
        if media_type == "image":
            saliency_b64 = (primary_outputs.get("image_analysis") or {}).get("saliency_heatmap_base64")
        elif media_type == "video":
            saliency_b64 = (primary_outputs.get("video_analysis") or {}).get("saliency_heatmap_base64")

        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return {
            "filename": file_info["display_filename"],
            "media_type": media_type,
            "media_sha256": file_info["sha256"],
            "mime_type": file_info["mime_type"],
            "file_size_bytes": file_info["file_size_bytes"],
            "assessment_category": assessment_category,
            "assessment_rationale": assessment_rationale,
            "model_unavailable": model_unavailable,
            "pathway_not_validated": pathway_not_validated,
            "portrait_model_skipped": portrait_model_skipped,
            "image_pathway": image_pathway,
            "requested_image_mode": requested_image_mode,
            "validated_scope": validated_scope,
            "model_limitations": model_limitations,
            "authenticity_vs_scam_note": (
                RISK_ASSESSMENT_UNAVAILABLE
                if pathway_not_validated
                else AUTHENTICITY_VS_SCAM_NOTE
            ),
            "risk_assessment_status": (
                "unavailable" if pathway_not_validated else None
            ),
            "ai_generation_confidence": (
                "Unavailable" if pathway_not_validated else None
            ),
            "what_it_means": what_it_means,
            "why_result_given": dedup_why,
            "what_to_do_next": recommended_action,
            "score_represents": score_represents,
            "score_type": score_type,
            "score_is_calibrated": False,
            "reliable_confidence_available": False,
            "reliability_status": reliability_status,
            "modality_summaries": modality_summaries,
            "video_disclosure": video_disclosure,
            "identity_disclaimer": identity_disclaimer,
            "primary_model_id": primary_model_id,
            "primary_model_version": primary_model_version,
            "manipulation_score": round(primary_score, 4) if primary_score is not None else None,
            "confidence_note": confidence_note,
            "quality_assessment": quality_result,
            "provenance_verification": provenance_result,
            "contradictions": contradictions,
            "evidence_items": evidence_items,
            "detector_outputs": detector_records,
            "quality_warnings": quality_warnings,
            "recommended_action": recommended_action,
            "saliency_heatmap_base64": saliency_b64,
            "saliency_method": (
                "PyTorch input-gradient saliency magnitude (highlights regions influencing model logit; not pixel-exact forgery segmentation)"
                if saliency_b64
                else None
            ),
            "tools_executed": tools_executed
            + [{"agent": self.name, "status": "completed", "processing_time_ms": elapsed_ms}],
            "processing_time_ms": total_elapsed_ms + elapsed_ms,
        }

    @staticmethod
    def _build_recommended_action(
        media_type: str,
        category: str,
        model_unavailable: bool = False,
        pathway_not_validated: bool = False,
    ) -> str:
        if pathway_not_validated:
            return (
                "SecureX cannot yet reliably verify whether logos, illustrations, artwork, or general "
                "non-portrait photos are AI-generated. Check the file's original source, creator, or "
                "signed Content Credentials (C2PA) directly. Remember that AI-generated artwork is not "
                "automatically a scam — evaluate the sender and any requests for money or sensitive info separately."
            )
        if model_unavailable:
            return (
                "Automated checking could not run because the local AI model is missing or failed to load. "
                "Verify this file independently (for example, contact the sender using a trusted official number) "
                "or run backend/setup_models.py to restore the local model."
            )
        if category == CATEGORY_FLAGGED:
            return (
                f"Be careful before trusting or sharing this {media_type}. AI-generated or edited media is not "
                "automatically dangerous, but do not send money, share OTPs, or act on urgent requests based on "
                "this file alone. Confirm the sender using an official website, known phone number, or another trusted person."
            )
        if category == CATEGORY_GENERAL_AI_UNVALIDATED:
            return (
                "This AI-Generated label is a temporary demonstration assumption triggered only by the absence "
                "of a suitable human face. It is not model-verified AI-generation detection and does not verify "
                "the image's origin."
            )
        if category == CATEGORY_INCONCLUSIVE:
            return (
                f"SecureX could not give a reliable answer for this {media_type}. Do not assume it is real "
                "or fake. Double-check the source directly before acting on or forwarding it."
            )
        return (
            "No strong warning signs were found, but automated checks can still miss realistic fakes "
            "or newer AI generators. Always double-check important financial, legal, or job-offer requests "
            "through an independent trusted channel."
        )
