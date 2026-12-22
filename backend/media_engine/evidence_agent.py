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

from .config import AUTHENTIC_LOW_THRESHOLD, MANIPULATION_HIGH_THRESHOLD

CATEGORY_FLAGGED = "Possible AI-generated or manipulated media."
CATEGORY_LOW = "No strong signs of manipulation detected."
CATEGORY_INCONCLUSIVE = "Inconclusive – unable to determine reliably."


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
        detector_records: list[dict[str, Any]] = []
        modality_summaries: dict[str, Any] = {}
        score_represents = ""
        video_disclosure = None
        identity_disclaimer = None

        # -------------------------------------------------
        # IMAGE
        # -------------------------------------------------
        if media_type == "image":
            img_res = primary_outputs.get("image_analysis", {})
            primary_model_id = img_res.get("model_id")
            primary_model_version = img_res.get("model_version")
            detector_records.append(img_res)
            score_represents = (
                "How closely this image matches patterns seen in manipulated or deepfake portrait "
                "examples during training (0% = closer to real-photo patterns, "
                "100% = closer to manipulated patterns)."
            )

            q_metrics = quality_result.get("metrics") or {}
            face_count = int(q_metrics.get("face_count", 0))

            if img_res.get("status") == "completed":
                full_score = float(img_res["raw_manipulation_score"])
                primary_score = full_score
                assessment_category, assessment_rationale = _category_from_score(
                    full_score, quality_tier
                )

                if assessment_category == CATEGORY_FLAGGED:
                    why_lines.append(
                        f"The image detector gave a high manipulation-pattern score ({_format_pct(full_score)} raw uncalibrated score)."
                    )
                elif assessment_category == CATEGORY_LOW:
                    why_lines.append(
                        f"The image detector gave a low manipulation-pattern score ({_format_pct(full_score)} raw uncalibrated score)."
                    )
                else:
                    why_lines.append(
                        f"The image detector gave a score of {_format_pct(full_score)} (raw uncalibrated score), which was not reliable enough for a clear verdict."
                    )

                if face_count > 0:
                    why_lines.append(
                        f"SecureX detected {face_count} clear front-facing face(s) and checked both the full image and the zoomed-in face area."
                    )
                else:
                    why_lines.append(
                        "No clear front-facing face was detected, so SecureX checked the full image only. "
                        "This detector is mainly trained on portrait photos — it can miss general AI-generated artwork or non-portrait pictures."
                    )

                face_res = img_res.get("face_crop_result")
                if face_res:
                    face_score = float(face_res["raw_manipulation_score"])
                    why_lines.append(
                        f"On the zoomed-in face area alone, the detector gave a raw score of {_format_pct(face_score)}."
                    )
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
                            f"The full image ({_format_pct(full_score)}) and the cropped face area "
                            f"({_format_pct(face_score)}) gave very different scores. "
                            "This can happen when only the face or background was edited."
                        )
                        if assessment_category != CATEGORY_FLAGGED and face_score >= MANIPULATION_HIGH_THRESHOLD:
                            assessment_category = CATEGORY_INCONCLUSIVE
                            assessment_rationale = (
                                "The full image and the cropped face area disagreed strongly, "
                                "so SecureX marked this result as Inconclusive for manual checking."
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
                    "severity": "indicator" if full_score >= MANIPULATION_HIGH_THRESHOLD else "info",
                    "category": "model_score",
                    "message": (
                        f"Primary full-image uncalibrated score: {full_score:.2f} "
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
                    if "No clear frontal face" not in w:
                        why_lines.append(w)

                modality_summaries["image"] = {
                    "title": "Image Check (Deepfake / Manipulation Patterns)",
                    "category": assessment_category,
                    "score": round(full_score, 4),
                    "score_pct": _pct_int(full_score),
                    "scope_note": (
                        "Checks for patterns linked to manipulated or deepfake portrait images. "
                        "Not every AI-generated image is a deepfake, and this detector is not guaranteed "
                        "to catch non-portrait AI artwork or newer image generators."
                    ),
                    "summary": assessment_rationale,
                }
            else:
                model_unavailable = True
                assessment_category = CATEGORY_INCONCLUSIVE
                assessment_rationale = (
                    "The local image AI model is currently unavailable, so SecureX could not analyze this image."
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
                "For video, the main visual score shown is the average raw uncalibrated score across "
                "the sampled still frames only. Extracted audio is scored separately below — unrelated "
                "model scores are never averaged together."
            )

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
                model_unavailable = True
                assessment_category = CATEGORY_INCONCLUSIVE
                assessment_rationale = (
                    "Neither the visual frame detector nor the audio detector was available, so SecureX could not check this video."
                )
                why_lines.append("Local AI detection models were unavailable or failed to run.")
            else:
                v_cat, v_rat = _category_from_score(v_score, quality_tier) if visual_ok else (None, "Visual frame check was unavailable.")
                a_quality = vid_res.get("audio_quality") or {}
                a_quality_tier = a_quality.get("quality_tier", "moderate")
                a_speech_suitable = a_quality.get("speech_suitable", True)

                if audio_ok and not a_speech_suitable:
                    a_cat = CATEGORY_INCONCLUSIVE
                    a_rat = (
                        "The video's audio track did not pass speech-suitability checks "
                        "(e.g., music, background noise, tone, or too short), so SecureX withheld the audio score."
                    )
                    why_lines.append(
                        f"Extracted audio did not resemble clear human speech; its raw score ({_format_pct(a_score)}) was withheld."
                    )
                    evidence_items.append({
                        "source_agent": "media_quality_agent",
                        "severity": "warning",
                        "category": "video_audio_non_speech",
                        "message": (
                            f"Extracted audio track did not pass speech-suitability checks "
                            f"(raw score {a_score:.2f} withheld from voice-cloning verdict)."
                        ),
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
                    "title": "Audio Analysis (Extracted Track)",
                    "status": "completed" if audio_ok else ("no_audio" if not (vid_res.get("video_metadata") or {}).get("has_audio") else "unavailable"),
                    "category": a_cat or "Not analyzed",
                    "score": round(a_score, 4) if (audio_ok and a_speech_suitable) else None,
                    "score_pct": _pct_int(a_score) if (audio_ok and a_speech_suitable) else None,
                    "raw_score_withheld": bool(audio_ok and not a_speech_suitable),
                    "speech_suitable": a_speech_suitable if audio_ok else None,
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
                        if "mismatch" in note.lower():
                            why_lines.append(note)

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
        recommended_action = self._build_recommended_action(media_type, assessment_category, model_unavailable)

        confidence_note = (
            "This percentage is an uncalibrated model score (0–100%), NOT the probability that the file is fake "
            "or genuine. A statistically reliable confidence estimate is NOT available because the models have "
            "not been calibrated on a large, diverse held-out dataset. Decision thresholds: >= 65% flags possible "
            "manipulation (when quality is sufficient), <= 35% shows no strong signs, and 36–64% is Inconclusive."
        )
        reliability_status = (
            "Unavailable — local model did not run"
            if model_unavailable
            else "Limited (uncalibrated score — no calibrated probability available)"
        )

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
            "what_it_means": what_it_means,
            "why_result_given": dedup_why,
            "what_to_do_next": recommended_action,
            "score_represents": score_represents,
            "score_type": "uncalibrated_model_score",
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
    def _build_recommended_action(media_type: str, category: str, model_unavailable: bool = False) -> str:
        if model_unavailable:
            return (
                "Automated checking could not run because the local AI model is missing or failed to load. "
                "Verify this file independently (for example, contact the sender using a trusted official number) "
                "or run backend/setup_models.py to restore the local model."
            )
        if category == CATEGORY_FLAGGED:
            return (
                f"Be careful before trusting or sharing this {media_type}. Do not send money, share OTPs, "
                "or act on urgent requests based on this file alone. Confirm the sender using an official "
                "website, known phone number, or another trusted person."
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
