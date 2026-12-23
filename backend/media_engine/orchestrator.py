# =========================================================
# SECUREX AGENTIC AI ORCHESTRATOR (PS-CYBER-02)
# =========================================================
# Controlled sequential Python orchestration workflow
# tailored for 16 GB RAM CPU-only laptops:
#   1. Selects only the worker agents required for the media type
#   2. Runs Quality -> Provenance -> Detector(s) -> Evidence/Report
#   3. Handles per-agent failures gracefully without crashing
#   4. Records exact tool execution trace & wall-clock timings
#   5. Reports honest real-time model & hardware readiness
# =========================================================

import platform
import time
from pathlib import Path
from typing import Any

from .audio_agent import AudioAnalysisAgent
from .config import (
    ALLOWED_IMAGE_MODES,
    CPU_THREADS,
    GENERAL_AI_IMAGE_STATUS_NOTE,
    GENERAL_AI_IMAGE_VALIDATED,
    IMAGE_MODE_AUTO,
    IMAGE_MODE_GENERAL_AI,
    IMAGE_MODE_PORTRAIT,
    IMAGE_PATHWAY_GENERAL_AI,
    IMAGE_PATHWAY_PORTRAIT,
    MAX_AUDIO_BYTES,
    MAX_IMAGE_BYTES,
    MAX_VIDEO_BYTES,
    MODELS_CACHE_DIR,
)
from .evidence_agent import EvidenceReportAgent
from .file_security import get_ffmpeg_executable
from .image_agent import ImageAnalysisAgent
from .provenance_agent import ProvenanceAgent
from .quality_agent import MediaQualityAgent
from .video_agent import VideoAnalysisAgent


class MediaOrchestrator:
    def __init__(self):
        self.quality_agent = MediaQualityAgent()
        self.provenance_agent = ProvenanceAgent()
        self.image_agent = ImageAnalysisAgent()
        self.audio_agent = AudioAnalysisAgent()
        self.video_agent = VideoAnalysisAgent(
            image_agent=self.image_agent,
            audio_agent=self.audio_agent,
            quality_agent=self.quality_agent,
        )
        self.evidence_agent = EvidenceReportAgent()

    def get_model_status(self) -> dict[str, Any]:
        c2pa_installed = False
        try:
            import c2pa  # type: ignore  # noqa: F401
            c2pa_installed = True
        except ImportError:
            c2pa_installed = False

        ffmpeg_path = get_ffmpeg_executable()
        torch_info = {"installed": False, "version": None, "device": "cpu"}
        try:
            import torch
            torch_info = {
                "installed": True,
                "version": torch.__version__,
                "cuda_available": bool(torch.cuda.is_available()),
                "device": "cpu",
                "configured_threads": CPU_THREADS,
            }
        except ImportError:
            pass

        yunet_available = False
        try:
            import cv2
            yunet_available = (
                hasattr(cv2, "FaceDetectorYN")
                and (MODELS_CACHE_DIR / "face_detection_yunet_2023mar.onnx").exists()
            )
        except ImportError:
            yunet_available = False

        return {
            "hardware": {
                "platform": platform.platform(),
                "processor": platform.processor(),
                "torch": torch_info,
            },
            "tools": {
                "ffmpeg_available": ffmpeg_path is not None,
                "ffmpeg_source": "system_or_imageio_ffmpeg" if ffmpeg_path else "missing",
                "c2pa_library_available": c2pa_installed,
                "face_detector_backend": (
                    "yunet_onnx" if yunet_available else self.quality_agent._face_backend
                ),
                "models_cache_dir": str(MODELS_CACHE_DIR),
                "limits_mb": {
                    "image": MAX_IMAGE_BYTES // (1024 * 1024),
                    "audio": MAX_AUDIO_BYTES // (1024 * 1024),
                    "video": MAX_VIDEO_BYTES // (1024 * 1024),
                },
            },
            "image": {
                **self.image_agent.get_status(),
                "pathways": {
                    "portrait_manipulation": {
                        "mode": IMAGE_MODE_PORTRAIT,
                        "pathway_id": IMAGE_PATHWAY_PORTRAIT,
                        "label": "Portrait Manipulation Detection (Faces / Face Swaps)",
                        "available": self.image_agent.get_status()["primary_model"]["available"],
                        "validated_to_target": False,
                        "status": (
                            "ready_portrait_only"
                            if self.image_agent.get_status()["primary_model"]["available"]
                            else "model_unavailable"
                        ),
                        "note": (
                            "Runs only when a human portrait face is detected. Strong on Hemg-style "
                            "portraits (91.0% disjoint acc, 0.965 AUC, 15.0% FNR); NOT for logos, "
                            "artwork, or compressed video face-swap frames."
                        ),
                    },
                    "general_ai_image": {
                        "mode": IMAGE_MODE_GENERAL_AI,
                        "pathway_id": IMAGE_PATHWAY_GENERAL_AI,
                        "label": "General AI-Generated Image Detection (Logos / Artwork / Photos)",
                        "available": GENERAL_AI_IMAGE_VALIDATED,
                        "validated_to_target": GENERAL_AI_IMAGE_VALIDATED,
                        "selected_model": None,
                        "status": "validated" if GENERAL_AI_IMAGE_VALIDATED else "not_validated",
                        "note": GENERAL_AI_IMAGE_STATUS_NOTE,
                    },
                },
            },
            "audio": self.audio_agent.get_status(),
            "video": {
                "analysis_mode": "frame_based_video_analysis",
                "depends_on": ["image_analysis_agent", "audio_analysis_agent", "ffmpeg"],
                "available": self.image_agent.get_status()["primary_model"]["available"],
            },
            "optional_extensions": {
                "personal_image_web_search": {
                    "enabled": False,
                    "status": "not_configured",
                    "note": "Requires explicit user consent and Google Cloud Vision API credentials (optional future extension).",
                },
                "screenshot_ocr": {
                    "enabled": False,
                    "status": "not_implemented",
                    "note": "Screenshot OCR is kept disabled until a verified OCR pipeline is integrated.",
                },
            },
        }

    def analyze(self, file_info: dict[str, Any], media_type: str, image_mode: str = IMAGE_MODE_AUTO) -> dict[str, Any]:
        t0 = time.perf_counter()
        file_path: Path = file_info["temp_path"]
        tools_executed: list[dict[str, Any]] = []

        if media_type == "image":
            requested_mode = (image_mode or IMAGE_MODE_AUTO).strip().lower()
            if requested_mode not in ALLOWED_IMAGE_MODES:
                raise ValueError(
                    f"Unsupported image_mode '{image_mode}'. Allowed: {sorted(ALLOWED_IMAGE_MODES)}."
                )

            quality_res = self.quality_agent.assess_image(file_path)
            tools_executed.append({
                "agent": quality_res["agent"],
                "status": quality_res["status"],
                "processing_time_ms": quality_res["processing_time_ms"],
            })

            prov_res = self.provenance_agent.inspect(file_path, "image")
            tools_executed.append({
                "agent": prov_res["agent"],
                "status": prov_res["status"],
                "processing_time_ms": prov_res["processing_time_ms"],
            })

            q_metrics = quality_res.get("metrics") or {}
            faces = q_metrics.get("faces") or []
            has_portrait = bool(q_metrics.get("has_portrait_face", False))

            # Strictly separate the two image pathways:
            #   - general_ai_image      : logos, illustrations, artwork, non-portrait photos,
            #                             or explicit General AI mode
            #   - portrait_manipulation : human portrait / face-swap checks ONLY
            if requested_mode == IMAGE_MODE_GENERAL_AI:
                effective_pathway = IMAGE_PATHWAY_GENERAL_AI
                run_portrait_model = False
            elif requested_mode == IMAGE_MODE_PORTRAIT:
                effective_pathway = IMAGE_PATHWAY_PORTRAIT
                run_portrait_model = has_portrait
            else:  # auto
                if has_portrait:
                    effective_pathway = IMAGE_PATHWAY_PORTRAIT
                    run_portrait_model = True
                else:
                    effective_pathway = IMAGE_PATHWAY_GENERAL_AI
                    run_portrait_model = False

            if run_portrait_model:
                img_res = self.image_agent.analyze_image_file(file_path, faces=faces)
                img_res["image_pathway"] = effective_pathway
                img_res["requested_image_mode"] = requested_mode
                img_res["portrait_model_skipped"] = False
                tools_executed.append({
                    "agent": img_res["agent"],
                    "status": img_res["status"],
                    "processing_time_ms": img_res["processing_time_ms"],
                })
            elif effective_pathway == IMAGE_PATHWAY_GENERAL_AI:
                img_res = {
                    "agent": "general_ai_image_router",
                    "status": "not_validated",
                    "image_pathway": IMAGE_PATHWAY_GENERAL_AI,
                    "requested_image_mode": requested_mode,
                    "portrait_model_skipped": True,
                    "model_id": None,
                    "model_version": None,
                    "task_scope": "general_ai_generated_image_detection",
                    "raw_manipulation_score": None,
                    "raw_authentic_score": None,
                    "score_is_calibrated": False,
                    "error": GENERAL_AI_IMAGE_STATUS_NOTE,
                    "processing_time_ms": 0,
                }
                tools_executed.append({
                    "agent": "general_ai_image_router",
                    "status": "not_validated",
                    "processing_time_ms": 0,
                })
            else:
                # Explicit portrait mode, but no clear human face was found
                img_res = {
                    "agent": self.image_agent.name,
                    "status": "skipped_no_face",
                    "image_pathway": IMAGE_PATHWAY_PORTRAIT,
                    "requested_image_mode": requested_mode,
                    "portrait_model_skipped": True,
                    "model_id": None,
                    "model_version": None,
                    "task_scope": "portrait_manipulation_and_face_swap_classification",
                    "raw_manipulation_score": None,
                    "raw_authentic_score": None,
                    "score_is_calibrated": False,
                    "error": "No clear human portrait face was detected, so the portrait manipulation detector was skipped.",
                    "processing_time_ms": 0,
                }
                tools_executed.append({
                    "agent": self.image_agent.name,
                    "status": "skipped_no_face",
                    "processing_time_ms": 0,
                })

            total_ms = int((time.perf_counter() - t0) * 1000)
            return self.evidence_agent.build_report(
                media_type="image",
                file_info=file_info,
                quality_result=quality_res,
                provenance_result=prov_res,
                primary_outputs={"image_analysis": img_res},
                tools_executed=tools_executed,
                total_elapsed_ms=total_ms,
            )

        if media_type == "audio":
            prov_res = self.provenance_agent.inspect(file_path, "audio")
            tools_executed.append({
                "agent": prov_res["agent"],
                "status": prov_res["status"],
                "processing_time_ms": prov_res["processing_time_ms"],
            })

            try:
                waveform, sr, orig_sr = self.audio_agent.load_waveform_16k_mono(file_path)
                quality_res = self.quality_agent.assess_audio(waveform, sr, orig_sr)
                tools_executed.append({
                    "agent": quality_res["agent"],
                    "status": quality_res["status"],
                    "processing_time_ms": quality_res["processing_time_ms"],
                })

                aud_res = self.audio_agent.analyze_waveform(waveform, sr)
                tools_executed.append({
                    "agent": aud_res["agent"],
                    "status": aud_res["status"],
                    "processing_time_ms": aud_res["processing_time_ms"],
                })
            except Exception as exc:
                quality_res = {
                    "agent": self.quality_agent.name,
                    "status": "error",
                    "metrics": {},
                    "warnings": [f"Audio decoding failed: {exc}"],
                    "quality_tier": "low",
                    "processing_time_ms": 0,
                }
                aud_res = {
                    "agent": self.audio_agent.name,
                    "status": "error",
                    "error": f"Audio decoding failed: {exc}",
                    "raw_manipulation_score": None,
                    "raw_authentic_score": None,
                    "score_is_calibrated": False,
                    "processing_time_ms": 0,
                }
                tools_executed.append({
                    "agent": self.audio_agent.name,
                    "status": "error",
                    "processing_time_ms": 0,
                })

            total_ms = int((time.perf_counter() - t0) * 1000)
            return self.evidence_agent.build_report(
                media_type="audio",
                file_info=file_info,
                quality_result=quality_res,
                provenance_result=prov_res,
                primary_outputs={"audio_analysis": aud_res},
                tools_executed=tools_executed,
                total_elapsed_ms=total_ms,
            )

        if media_type == "video":
            prov_res = self.provenance_agent.inspect(file_path, "video")
            tools_executed.append({
                "agent": prov_res["agent"],
                "status": prov_res["status"],
                "processing_time_ms": prov_res["processing_time_ms"],
            })

            vid_res = self.video_agent.analyze_video(file_path)
            quality_res = vid_res.get("quality_assessment") or {
                "agent": self.quality_agent.name,
                "status": "error",
                "metrics": {},
                "warnings": [vid_res.get("error", "Video processing error.")],
                "quality_tier": "low",
                "processing_time_ms": 0,
            }
            tools_executed.append({
                "agent": self.quality_agent.name,
                "status": quality_res.get("status", "completed"),
                "processing_time_ms": quality_res.get("processing_time_ms", 0),
            })
            tools_executed.append({
                "agent": self.video_agent.name,
                "status": vid_res.get("status", "error"),
                "processing_time_ms": vid_res.get("processing_time_ms", 0),
            })

            total_ms = int((time.perf_counter() - t0) * 1000)
            return self.evidence_agent.build_report(
                media_type="video",
                file_info=file_info,
                quality_result=quality_res,
                provenance_result=prov_res,
                primary_outputs={"video_analysis": vid_res},
                tools_executed=tools_executed,
                total_elapsed_ms=total_ms,
            )

        raise ValueError(f"Unsupported media type: {media_type}")


# Shared singleton orchestrator so models are loaded at most once in RAM
media_orchestrator = MediaOrchestrator()
