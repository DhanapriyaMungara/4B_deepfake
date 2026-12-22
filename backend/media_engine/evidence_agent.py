# =========================================================
# SECUREX EVIDENCE & AUTHENTICITY REPORT AGENT
# =========================================================
# Integrates outputs from executed agents WITHOUT blindly
# averaging unrelated scores. Preserves every detector's
# individual score, detects contradictions, checks quality
# sufficiency, and emits one of four honest categories:
#
#   - "Potentially manipulated"
#   - "No strong manipulation indicators detected"
#   - "Inconclusive"
#   - "Model unavailable"
# =========================================================

import time
from typing import Any

from .config import AUTHENTIC_LOW_THRESHOLD, MANIPULATION_HIGH_THRESHOLD


def _category_from_score(score: float | None, quality_tier: str) -> tuple[str, str]:
    """
    Map a single uncalibrated manipulation score [0..1] into a user-facing
    category while respecting quality warnings.
    """
    if score is None:
        return "Model unavailable", "No valid model inference score was produced."

    if score >= MANIPULATION_HIGH_THRESHOLD:
        if quality_tier == "low":
            return (
                "Inconclusive",
                "Elevated manipulation score observed, but media quality is low "
                "(blur/compression/noise/short duration), so the result is downgraded to Inconclusive.",
            )
        return (
            "Potentially manipulated",
            f"Uncalibrated model score ({score:.2f}) exceeded the documented "
            f"manipulation threshold ({MANIPULATION_HIGH_THRESHOLD:.2f}).",
        )

    if score <= AUTHENTIC_LOW_THRESHOLD:
        return (
            "No strong manipulation indicators detected",
            f"Uncalibrated model score ({score:.2f}) was below the documented "
            f"low-indicator threshold ({AUTHENTIC_LOW_THRESHOLD:.2f}). "
            "This does NOT guarantee complete authenticity.",
        )

    return (
        "Inconclusive",
        f"Uncalibrated model score ({score:.2f}) fell in the uncertain band "
        f"({AUTHENTIC_LOW_THRESHOLD:.2f}–{MANIPULATION_HIGH_THRESHOLD:.2f}).",
    )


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
        quality_warnings: list[str] = list(quality_result.get("warnings", []))
        quality_tier = quality_result.get("quality_tier", "moderate")

        contradictions: list[str] = []
        primary_score: float | None = None
        primary_model_id: str | None = None
        primary_model_version: str | None = None
        assessment_category = "Model unavailable"
        assessment_rationale = ""
        detector_records: list[dict[str, Any]] = []

        # -------------------------------------------------
        # IMAGE
        # -------------------------------------------------
        if media_type == "image":
            img_res = primary_outputs.get("image_analysis", {})
            primary_model_id = img_res.get("model_id")
            primary_model_version = img_res.get("model_version")
            detector_records.append(img_res)

            if img_res.get("status") == "completed":
                full_score = float(img_res["raw_manipulation_score"])
                primary_score = full_score
                assessment_category, assessment_rationale = _category_from_score(
                    full_score, quality_tier
                )

                face_res = img_res.get("face_crop_result")
                if face_res:
                    face_score = float(face_res["raw_manipulation_score"])
                    evidence_items.append({
                        "source_agent": "image_analysis_agent",
                        "severity": "indicator" if face_score >= MANIPULATION_HIGH_THRESHOLD else "info",
                        "category": "face_crop_analysis",
                        "message": (
                            f"Focused face-crop uncalibrated manipulation score: {face_score:.2f} "
                            f"(label: {face_res['predicted_label']})."
                        ),
                    })
                    if abs(full_score - face_score) >= 0.35:
                        contradictions.append(
                            f"Contradiction between full-image score ({full_score:.2f}) and "
                            f"cropped-face score ({face_score:.2f}). This can happen in partial "
                            "face swaps or heavily edited backgrounds."
                        )
                        if assessment_category != "Potentially manipulated" and face_score >= MANIPULATION_HIGH_THRESHOLD:
                            assessment_category = "Inconclusive"
                            assessment_rationale = (
                                "Full-image and face-crop passes disagreed substantially; "
                                "marked Inconclusive for manual verification."
                            )

                sec_res = img_res.get("secondary_ai_generated_result")
                if sec_res:
                    sec_score = float(sec_res["raw_manipulation_score"])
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
                            "Primary deepfake classifier and secondary AI-generated image "
                            "classifier produced divergent scores."
                        )

                evidence_items.append({
                    "source_agent": "image_analysis_agent",
                    "severity": "indicator" if full_score >= MANIPULATION_HIGH_THRESHOLD else "info",
                    "category": "model_score",
                    "message": (
                        f"Primary full-image uncalibrated score: {full_score:.2f} "
                        f"(predicted label: {img_res.get('predicted_label')}). "
                        "This is a softmax output, NOT a calibrated probability."
                    ),
                })
            else:
                assessment_category = "Model unavailable"
                assessment_rationale = img_res.get("error") or "Image detector model unavailable."

        # -------------------------------------------------
        # AUDIO
        # -------------------------------------------------
        elif media_type == "audio":
            aud_res = primary_outputs.get("audio_analysis", {})
            primary_model_id = aud_res.get("model_id")
            primary_model_version = aud_res.get("model_version")
            detector_records.append(aud_res)

            if aud_res.get("status") == "completed":
                primary_score = float(aud_res["raw_manipulation_score"])
                speech_suitable = quality_result.get("speech_suitable", True)
                if not speech_suitable:
                    assessment_category = "Inconclusive"
                    reasons_joined = " ".join(quality_result.get("speech_suitability_reasons", []))
                    assessment_rationale = (
                        "Audio did not pass speech-suitability checks, so the anti-spoofing "
                        "model score is NOT treated as evidence of voice cloning or authenticity. "
                        + reasons_joined
                    ).strip()
                    evidence_items.append({
                        "source_agent": "media_quality_agent",
                        "severity": "warning",
                        "category": "non_speech_or_unsuitable",
                        "message": (
                            f"Raw out-of-distribution uncalibrated model score was {primary_score:.2f} "
                            "(label: " + str(aud_res.get("predicted_label")) + "), withheld from "
                            "classification because the clip does not resemble suitable human speech."
                        ),
                    })
                else:
                    assessment_category, assessment_rationale = _category_from_score(
                        primary_score, quality_tier
                    )
                ws = aud_res.get("window_stats", {})
                if speech_suitable and ws.get("score_spread", 0) >= 0.40:
                    contradictions.append(
                        f"Large score variation across audio windows "
                        f"(min {ws['min_score']:.2f}, max {ws['max_score']:.2f}). "
                        "The clip may contain mixed genuine and synthetic segments or intermittent noise."
                    )
                    if assessment_category == "No strong manipulation indicators detected":
                        assessment_category = "Inconclusive"
                        assessment_rationale = (
                            "Mean score was low, but at least one audio window differed sharply; "
                            "verify suspicious segments carefully."
                        )

                evidence_items.append({
                    "source_agent": "audio_analysis_agent",
                    "severity": (
                        "indicator"
                        if (speech_suitable and primary_score >= MANIPULATION_HIGH_THRESHOLD)
                        else "info"
                    ),
                    "category": "audio_antispoof_score",
                    "message": (
                        f"Mean uncalibrated spoof score across {ws.get('windows_analyzed', 1)} window(s): "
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
            else:
                assessment_category = "Model unavailable"
                assessment_rationale = aud_res.get("error") or "Audio anti-spoofing model unavailable."

        # -------------------------------------------------
        # VIDEO (frame-based visual + optional audio kept SEPARATE)
        # -------------------------------------------------
        elif media_type == "video":
            vid_res = primary_outputs.get("video_analysis", {})
            visual = vid_res.get("visual_analysis") or {}
            audio = vid_res.get("audio_analysis") or {}
            av_cons = vid_res.get("audio_video_consistency") or {}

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
            if audio:
                detector_records.append(audio)

            visual_ok = visual.get("status") == "completed" and visual.get("mean_manipulation_score") is not None
            audio_ok = audio.get("status") == "completed" and audio.get("raw_manipulation_score") is not None

            v_score = float(visual["mean_manipulation_score"]) if visual_ok else None
            a_score = float(audio["raw_manipulation_score"]) if audio_ok else None

            if visual_ok:
                primary_model_id = visual.get("model_id")
                primary_model_version = visual.get("model_version")
                primary_score = v_score
            elif audio_ok:
                primary_model_id = audio.get("model_id")
                primary_model_version = audio.get("model_version")
                primary_score = a_score

            if not visual_ok and not audio_ok:
                assessment_category = "Model unavailable"
                assessment_rationale = "Neither visual frame model nor audio anti-spoofing model was available."
            else:
                v_cat, _ = _category_from_score(v_score, quality_tier) if visual_ok else (None, "")
                a_quality = vid_res.get("audio_quality") or {}
                a_quality_tier = a_quality.get("quality_tier", "moderate")
                a_speech_suitable = a_quality.get("speech_suitable", True)
                if audio_ok and not a_speech_suitable:
                    a_cat = "Inconclusive"
                    evidence_items.append({
                        "source_agent": "media_quality_agent",
                        "severity": "warning",
                        "category": "video_audio_non_speech",
                        "message": (
                            f"Extracted audio track did not pass speech-suitability checks "
                            f"(raw score {a_score:.2f} withheld from voice-cloning verdict)."
                        ),
                    })
                else:
                    a_cat, _ = _category_from_score(a_score, a_quality_tier) if audio_ok else (None, "")

                if v_cat == "Potentially manipulated" or a_cat == "Potentially manipulated":
                    assessment_category = "Potentially manipulated"
                    reasons_parts = []
                    if v_cat == "Potentially manipulated":
                        reasons_parts.append(f"sampled visual frames (mean uncalibrated score {v_score:.2f})")
                    if a_cat == "Potentially manipulated":
                        reasons_parts.append(f"extracted audio track (mean uncalibrated score {a_score:.2f})")
                    assessment_rationale = (
                        "Elevated manipulation indicators observed in: " + " and ".join(reasons_parts) + "."
                    )
                    if (v_cat == "No strong manipulation indicators detected" and a_cat == "Potentially manipulated") or (
                        a_cat == "No strong manipulation indicators detected" and v_cat == "Potentially manipulated"
                    ):
                        contradictions.append(
                            "Visual and audio tracks disagreed strongly. Real videos can be paired with cloned audio (or vice versa)."
                        )
                elif v_cat == "Inconclusive" or a_cat == "Inconclusive":
                    assessment_category = "Inconclusive"
                    assessment_rationale = (
                        "At least one modality (visual frames or audio track) returned an uncertain score."
                    )
                else:
                    assessment_category = "No strong manipulation indicators detected"
                    assessment_rationale = (
                        "Available modalities showed low uncalibrated manipulation scores. "
                        "Because visual inspection is frame-based only, this does NOT prove full video authenticity."
                    )

                if visual_ok:
                    evidence_items.append({
                        "source_agent": "video_analysis_agent",
                        "severity": "indicator" if (v_score or 0) >= MANIPULATION_HIGH_THRESHOLD else "info",
                        "category": "video_frame_visual_score",
                        "message": (
                            f"Frame-based visual mean score: {v_score:.2f} "
                            f"(max frame: {visual.get('max_manipulation_score')}, "
                            f"flagged frames: {visual.get('flagged_frames_count')}/{visual.get('frames_analyzed')})."
                        ),
                    })
                    if visual.get("flagged_frames_count", 0) > 0 and assessment_category != "Potentially manipulated":
                        contradictions.append(
                            f"{visual['flagged_frames_count']} individual frame(s) scored above "
                            f"{MANIPULATION_HIGH_THRESHOLD:.2f} even though the video mean was lower."
                        )

                if audio_ok:
                    evidence_items.append({
                        "source_agent": "audio_analysis_agent",
                        "severity": (
                            "indicator"
                            if (a_speech_suitable and (a_score or 0) >= MANIPULATION_HIGH_THRESHOLD)
                            else "info"
                        ),
                        "category": "video_audio_score",
                        "message": (
                            f"Extracted audio track mean uncalibrated spoof score: {a_score:.2f}."
                            + (
                                " [Informational only — failed speech-suitability gate]"
                                if not a_speech_suitable
                                else ""
                            )
                        ),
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

            evidence_items.append({
                "source_agent": "video_analysis_agent",
                "severity": "limitation",
                "category": "frame_based_limitation",
                "message": vid_res.get(
                    "temporal_limitation_note",
                    "Frame-based sampling only; not a full temporal deepfake model.",
                ),
            })

        # Add quality warnings, provenance notes, and contradictions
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

        recommended_action = self._build_recommended_action(media_type, assessment_category)

        confidence_note = (
            "Reported model scores are uncalibrated softmax outputs in [0.0, 1.0], "
            "NOT statistically calibrated probabilities of guilt/authenticity. "
            "Thresholds: >= 0.65 (Potentially manipulated, if quality is sufficient), "
            "<= 0.35 (No strong manipulation indicators detected), otherwise Inconclusive."
        )

        # Extract optional real heatmap if generated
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
            "primary_model_id": primary_model_id,
            "primary_model_version": primary_model_version,
            "manipulation_score": round(primary_score, 4) if primary_score is not None else None,
            "score_is_calibrated": False,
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
    def _build_recommended_action(media_type: str, category: str) -> str:
        if category == "Potentially manipulated":
            return (
                f"Treat this {media_type} with high caution. Do NOT send money, share OTPs/credentials, "
                "or act on urgent requests based on this media alone. Independently verify the source "
                "through an official phone number, trusted family member, or verified institutional portal."
            )
        if category == "Inconclusive":
            return (
                f"Automated analysis of this {media_type} was inconclusive due to uncertainty, quality "
                "limitations, or conflicting signals. Seek independent verification before trusting or "
                "forwarding the media."
            )
        if category == "Model unavailable":
            return (
                "Automated deepfake inference could not run because the required local model checkpoint "
                "is unavailable. Run backend/setup_models.py and retry, or verify the media independently."
            )
        return (
            f"No strong manipulation indicators were detected in this {media_type} by the available "
            "model(s). However, automated detectors can miss unseen generators or subtle edits — always "
            "verify high-stakes financial, legal, or recruitment requests independently."
        )
