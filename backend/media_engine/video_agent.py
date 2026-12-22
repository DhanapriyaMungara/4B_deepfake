# =========================================================
# SECUREX VIDEO DEEPFAKE ANALYSIS AGENT
# =========================================================
# Performs CPU-friendly FRAME-BASED video analysis plus
# audio-track anti-spoofing and basic audio-video signals:
#   1. OpenCV metadata & even timeline frame sampling
#   2. Quality & face detection on sampled frames
#   3. Real ImageAnalysisAgent inference on sampled frames
#      (and largest face crop when present)
#   4. FFmpeg audio-track extraction -> AudioAnalysisAgent
#   5. Basic audio-video consistency check (duration delta
#      and motion-vs-energy correlation)
#
# IMPORTANT: Explicitly labeled as frame-based video analysis.
# Does NOT claim full temporal deepfake modeling.
# =========================================================

import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from .audio_agent import AudioAnalysisAgent
from .config import (
    AUDIO_TARGET_SR,
    MAX_VIDEO_SECONDS,
    TMP_MEDIA_DIR,
    VIDEO_MAX_SAMPLED_FRAMES,
    VIDEO_MIN_SAMPLED_FRAMES,
)
from .file_security import get_ffmpeg_executable, safe_delete_file
from .image_agent import ImageAnalysisAgent
from .quality_agent import MediaQualityAgent


class VideoAnalysisAgent:
    name = "video_analysis_agent"

    def __init__(
        self,
        image_agent: ImageAnalysisAgent,
        audio_agent: AudioAnalysisAgent,
        quality_agent: MediaQualityAgent,
    ):
        self.image_agent = image_agent
        self.audio_agent = audio_agent
        self.quality_agent = quality_agent

    def extract_audio_track(self, video_path: Path) -> Path | None:
        """Extract audio stream to a temporary 16 kHz mono WAV via FFmpeg if present."""
        ffmpeg = get_ffmpeg_executable()
        if not ffmpeg:
            return None
        out_wav = TMP_MEDIA_DIR / f"vid_audio_{uuid.uuid4().hex}.wav"
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(AUDIO_TARGET_SR),
            "-t",
            str(MAX_VIDEO_SECONDS),
            str(out_wav),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
            if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 1000:
                return out_wav
        except Exception:
            pass
        safe_delete_file(out_wav)
        return None

    def _compute_av_consistency(
        self,
        video_duration: float,
        frame_motion_scores: list[tuple[float, float]],
        waveform: np.ndarray | None,
        sr: int,
    ) -> dict[str, Any]:
        """
        Basic audio-video consistency check (heuristic, NOT lip-sync neural model):
          - Audio vs video duration delta
          - Correlation between visual frame-change magnitude and audio RMS energy
        """
        if waveform is None or len(waveform) == 0:
            return {"status": "no_audio_track", "notes": ["No audio track available for consistency check."]}

        audio_duration = len(waveform) / float(sr)
        duration_delta = abs(video_duration - audio_duration)
        notes = []
        if duration_delta > 1.5:
            notes.append(
                f"Noticeable duration mismatch between video ({video_duration:.1f}s) and audio ({audio_duration:.1f}s) streams."
            )

        corr = None
        if len(frame_motion_scores) >= 4:
            ts = np.array([t for t, _ in frame_motion_scores])
            motion = np.array([m for _, m in frame_motion_scores])
            win = max(1, int(0.4 * sr))
            energies = []
            for t in ts:
                center = int(t * sr)
                s = max(0, center - win // 2)
                e = min(len(waveform), s + win)
                seg = waveform[s:e]
                energies.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
            energies_arr = np.array(energies)
            if np.std(motion) > 1e-6 and np.std(energies_arr) > 1e-6:
                corr = round(float(np.corrcoef(motion, energies_arr)[0, 1]), 3)

        return {
            "status": "completed",
            "method": "basic_stream_duration_and_motion_energy_heuristic",
            "video_duration_sec": round(video_duration, 2),
            "audio_duration_sec": round(audio_duration, 2),
            "duration_delta_sec": round(duration_delta, 2),
            "motion_energy_correlation": corr,
            "notes": notes
            + [
                "Note: This is a lightweight stream-level heuristic, not a trained neural lip-sync verifier."
            ],
        }

    def analyze_video(self, video_path: Path) -> dict[str, Any]:
        started = time.perf_counter()
        import cv2
        from PIL import Image

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return {
                "agent": self.name,
                "status": "error",
                "error": "Could not decode video file using OpenCV.",
                "analysis_mode": "frame_based_video_analysis",
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }

        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

            duration = (frame_count / fps) if (fps > 0 and frame_count > 0) else 0.0
            if duration > MAX_VIDEO_SECONDS:
                return {
                    "agent": self.name,
                    "status": "error",
                    "error": (
                        f"Video duration ({duration:.1f}s) exceeds the maximum allowed "
                        f"limit of {MAX_VIDEO_SECONDS} seconds."
                    ),
                    "analysis_mode": "frame_based_video_analysis",
                    "processing_time_ms": int((time.perf_counter() - started) * 1000),
                }

            # Choose evenly spaced frame indices
            if frame_count > 0:
                target_n = max(
                    VIDEO_MIN_SAMPLED_FRAMES,
                    min(VIDEO_MAX_SAMPLED_FRAMES, int(round(max(duration, 1.0) * 1.2))),
                )
                target_n = min(target_n, frame_count)
                indices = np.unique(np.linspace(0, frame_count - 1, num=target_n, dtype=int)).tolist()
            else:
                indices = list(range(VIDEO_MAX_SAMPLED_FRAMES))

            sampled_frames: list[dict[str, Any]] = []
            frame_sharpness: list[float] = []
            frame_motion_scores: list[tuple[float, float]] = []
            prev_gray = None
            faces_detected_frames = 0
            visual_scores: list[float] = []
            face_scores: list[float] = []
            model_id = None
            model_version = None
            visual_status = "unavailable"
            visual_error = None
            preview_heatmap = None

            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, frame_bgr = cap.read()
                if not ok or frame_bgr is None:
                    continue

                ts_sec = round((idx / fps) if fps > 0 else float(len(sampled_frames)), 2)
                gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                frame_sharpness.append(sharpness)

                if prev_gray is not None and prev_gray.shape == gray.shape:
                    diff = float(np.mean(np.abs(gray.astype(np.float32) - prev_gray.astype(np.float32))))
                    frame_motion_scores.append((ts_sec, diff))
                prev_gray = gray

                rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                faces = self.quality_agent.detect_faces(rgb)
                if faces:
                    faces_detected_frames += 1

                pil_img = Image.fromarray(rgb)
                # Compute saliency heatmap only on the middle/highest-scoring frame to stay fast on CPU
                compute_sal = len(sampled_frames) == len(indices) // 2
                res = self.image_agent.analyze_pil_image(
                    pil_img,
                    faces=faces,
                    compute_saliency=compute_sal,
                    run_secondary=False,
                )

                model_id = res.get("model_id") or model_id
                model_version = res.get("model_version") or model_version

                if res["status"] == "completed":
                    visual_status = "completed"
                    v_score = float(res["raw_manipulation_score"])
                    visual_scores.append(v_score)
                    f_score = None
                    if res.get("face_crop_result"):
                        f_score = float(res["face_crop_result"]["raw_manipulation_score"])
                        face_scores.append(f_score)
                    if res.get("saliency_heatmap_base64") and preview_heatmap is None:
                        preview_heatmap = res["saliency_heatmap_base64"]

                    sampled_frames.append({
                        "frame_index": int(idx),
                        "timestamp_sec": ts_sec,
                        "face_count": len(faces),
                        "sharpness": round(sharpness, 1),
                        "raw_manipulation_score": round(v_score, 4),
                        "face_crop_score": round(f_score, 4) if f_score is not None else None,
                        "predicted_label": res.get("predicted_label"),
                    })
                else:
                    visual_error = res.get("error")
                    if res["status"] == "unavailable":
                        visual_status = "unavailable"
                        break
        finally:
            cap.release()

        # Audio track extraction & analysis
        extracted_wav = self.extract_audio_track(video_path)
        audio_result = None
        audio_quality = None
        waveform = None
        if extracted_wav is not None:
            try:
                waveform, sr, orig_sr = self.audio_agent.load_waveform_16k_mono(extracted_wav)
                audio_quality = self.quality_agent.assess_audio(waveform, sr, orig_sr)
                audio_result = self.audio_agent.analyze_waveform(waveform, sr)
            except Exception as exc:
                audio_result = {
                    "agent": self.audio_agent.name,
                    "status": "error",
                    "error": f"Extracted audio analysis failed: {exc}",
                }
            finally:
                safe_delete_file(extracted_wav)

        video_meta = {
            "width": width,
            "height": height,
            "fps": round(fps, 2),
            "total_frames": frame_count,
            "sampled_frames_count": len(indices),
            "frames_analyzed": len(sampled_frames),
            "faces_detected_frames": faces_detected_frames,
            "duration_seconds": round(duration, 2),
            "has_audio": extracted_wav is not None,
            "ffmpeg_available": get_ffmpeg_executable() is not None,
        }
        quality_result = self.quality_agent.assess_video(video_meta, frame_sharpness)
        av_consistency = self._compute_av_consistency(
            duration, frame_motion_scores, waveform, AUDIO_TARGET_SR
        )

        visual_summary = None
        if visual_scores:
            mean_v = float(np.mean(visual_scores))
            max_v = float(np.max(visual_scores))
            p75_v = float(np.percentile(visual_scores, 75))
            flagged = sum(1 for s in visual_scores if s >= 0.65)
            visual_summary = {
                "status": "completed",
                "model_id": model_id,
                "model_version": model_version,
                "frames_analyzed": len(visual_scores),
                "mean_manipulation_score": round(mean_v, 4),
                "p75_manipulation_score": round(p75_v, 4),
                "max_manipulation_score": round(max_v, 4),
                "flagged_frames_count": flagged,
                "flagged_frames_ratio": round(flagged / len(visual_scores), 3),
                "face_crop_mean_score": round(float(np.mean(face_scores)), 4) if face_scores else None,
                "aggregation_method": "frame_mean_with_peak_reporting",
                "score_is_calibrated": False,
                "frame_results": sampled_frames,
            }
        else:
            visual_summary = {
                "status": visual_status,
                "model_id": model_id,
                "model_version": model_version,
                "error": visual_error or "No frames could be scored by the visual model.",
                "score_is_calibrated": False,
            }

        return {
            "agent": self.name,
            "status": "completed" if (visual_scores or (audio_result and audio_result.get("status") == "completed")) else "unavailable",
            "analysis_mode": "frame_based_video_analysis",
            "temporal_limitation_note": (
                "This module performs frame-based visual sampling plus optional audio "
                "anti-spoofing. It does NOT perform full temporal deepfake modeling. "
                "A low score on sampled frames does not prove the entire video is authentic."
            ),
            "video_metadata": video_meta,
            "quality_assessment": quality_result,
            "visual_analysis": visual_summary,
            "audio_analysis": audio_result,
            "audio_quality": audio_quality,
            "audio_video_consistency": av_consistency,
            "saliency_heatmap_base64": preview_heatmap,
            "processing_time_ms": int((time.perf_counter() - started) * 1000),
        }
