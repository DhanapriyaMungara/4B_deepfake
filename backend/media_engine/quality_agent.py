# =========================================================
# SECUREX MEDIA QUALITY ASSESSMENT AGENT
# =========================================================
# Measures objective quality characteristics that affect
# deepfake detector reliability:
#   - Image: resolution, sharpness (Laplacian variance),
#     brightness, contrast, JPEG blockiness estimate, faces
#   - Audio: duration, sample rate, clipping ratio,
#     silence ratio, RMS energy, estimated SNR proxy
#   - Video: resolution, FPS, duration, frame count,
#     sampled frame blur / brightness statistics
# =========================================================

import time
from pathlib import Path
from typing import Any

import numpy as np


class MediaQualityAgent:
    name = "media_quality_agent"

    def __init__(self):
        self._face_cascade = None

    def _get_face_cascade(self):
        if self._face_cascade is None:
            try:
                import cv2

                cascade_path = (
                    Path(cv2.data.haarcascades)
                    / "haarcascade_frontalface_default.xml"
                )
                if cascade_path.exists():
                    self._face_cascade = cv2.CascadeClassifier(str(cascade_path))
            except Exception:
                self._face_cascade = None
        return self._face_cascade

    def detect_faces(self, rgb_image: np.ndarray) -> list[dict[str, int]]:
        """Detect frontal faces using OpenCV Haar Cascade. Returns [{x,y,w,h}]."""
        cascade = self._get_face_cascade()
        if cascade is None:
            return []
        try:
            import cv2

            gray = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
            h, w = gray.shape[:2]
            min_size = max(40, min(h, w) // 10)
            faces = cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_size, min_size),
            )
            results = []
            for x, y, fw, fh in faces:
                results.append(
                    {"x": int(x), "y": int(y), "w": int(fw), "h": int(fh)}
                )
            # Sort largest first
            results.sort(key=lambda b: b["w"] * b["h"], reverse=True)
            return results[:5]
        except Exception:
            return []

    @staticmethod
    def _jpeg_blockiness_estimate(gray: np.ndarray) -> float:
        """
        Simple 8x8 DCT boundary discontinuity ratio as a proxy for JPEG
        re-compression artifacts. Higher values indicate stronger blocking.
        """
        h, w = gray.shape
        if h < 32 or w < 32:
            return 0.0
        g = gray.astype(np.float32)
        diff_h = np.abs(g[:, 1:] - g[:, :-1])
        diff_v = np.abs(g[1:, :] - g[:-1, :])
        boundary_h = diff_h[:, 7::8].mean() if diff_h.shape[1] >= 8 else 0.0
        boundary_v = diff_v[7::8, :].mean() if diff_v.shape[0] >= 8 else 0.0
        mean_h = diff_h.mean() + 1e-6
        mean_v = diff_v.mean() + 1e-6
        ratio = 0.5 * ((boundary_h / mean_h) + (boundary_v / mean_v))
        return round(float(ratio), 3)

    def assess_image(self, image_path: Path) -> dict[str, Any]:
        started = time.perf_counter()
        warnings: list[str] = []
        metrics: dict[str, Any] = {}
        faces: list[dict[str, int]] = []

        try:
            import cv2
            from PIL import Image, ImageOps

            with Image.open(image_path) as img:
                img = ImageOps.exif_transpose(img).convert("RGB")
                rgb = np.array(img)
                width, height = img.size
                img_format = img.format or image_path.suffix.lstrip(".").upper()

            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            brightness = float(gray.mean())
            contrast = float(gray.std())
            blockiness = self._jpeg_blockiness_estimate(gray)
            faces = self.detect_faces(rgb)

            metrics = {
                "width": width,
                "height": height,
                "format": img_format,
                "sharpness_laplacian_var": round(laplacian_var, 2),
                "brightness_mean": round(brightness, 2),
                "contrast_std": round(contrast, 2),
                "jpeg_blockiness_ratio": blockiness,
                "face_count": len(faces),
                "faces": faces,
            }

            if min(width, height) < 224:
                warnings.append(
                    f"Low image resolution ({width}x{height}px). Detectors perform less reliably below 224px."
                )
            if laplacian_var < 60:
                warnings.append(
                    "Image appears blurry or heavily smoothed, which can obscure manipulation artifacts."
                )
            if brightness < 35:
                warnings.append("Image is very dark; visual inspection cues may be reduced.")
            elif brightness > 225:
                warnings.append("Image is overexposed/very bright; fine texture details may be lost.")
            if contrast < 20:
                warnings.append("Image has very low contrast, which lowers detector reliability.")
            if blockiness > 1.25:
                warnings.append(
                    "Strong 8x8 blockiness detected (likely heavy JPEG compression or re-saving)."
                )
            if len(faces) == 0:
                warnings.append(
                    "No clear frontal face detected. Full-image analysis will run, which is less specialized for face-swap manipulations."
                )

            status = "completed"
        except Exception as exc:
            status = "error"
            warnings.append(f"Image quality assessment failed: {exc}")

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": self.name,
            "status": status,
            "metrics": metrics,
            "warnings": warnings,
            "quality_tier": self._quality_tier(warnings),
            "processing_time_ms": elapsed_ms,
        }

    def assess_audio(self, samples: np.ndarray, sample_rate: int, original_sr: int | None = None) -> dict[str, Any]:
        started = time.perf_counter()
        warnings: list[str] = []

        if samples is None or len(samples) == 0:
            return {
                "agent": self.name,
                "status": "error",
                "metrics": {},
                "warnings": ["No readable audio samples found."],
                "quality_tier": "low",
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }

        x = samples.astype(np.float32)
        duration_sec = float(len(x) / sample_rate)
        rms = float(np.sqrt(np.mean(x ** 2)) + 1e-12)
        peak = float(np.max(np.abs(x)))
        clipping_ratio = float(np.mean(np.abs(x) >= 0.99))

        # Frame-based energy proxy for silence ratio & rough SNR estimate
        frame_len = max(1, int(0.025 * sample_rate))
        n_frames = len(x) // frame_len
        if n_frames >= 4:
            frames = x[: n_frames * frame_len].reshape(n_frames, frame_len)
            frame_rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
            silence_ratio = float(np.mean(frame_rms < 0.008))
            noise_floor = float(np.percentile(frame_rms, 10))
            signal_level = float(np.percentile(frame_rms, 90))
            snr_proxy_db = round(
                float(20.0 * np.log10((signal_level + 1e-9) / (noise_floor + 1e-9))), 2
            )
        else:
            silence_ratio = 0.0
            snr_proxy_db = 0.0

        metrics = {
            "duration_seconds": round(duration_sec, 2),
            "original_sample_rate": original_sr or sample_rate,
            "analyzed_sample_rate": sample_rate,
            "rms_energy": round(rms, 4),
            "peak_amplitude": round(peak, 4),
            "clipping_ratio": round(clipping_ratio, 4),
            "silence_ratio": round(silence_ratio, 4),
            "estimated_snr_proxy_db": snr_proxy_db,
        }

        if duration_sec < 1.5:
            warnings.append(
                f"Audio is very short ({duration_sec:.2f}s). Anti-spoofing models are less reliable under 1.5 seconds."
            )
        if (original_sr or sample_rate) < 12000:
            warnings.append(
                f"Low original sample rate ({original_sr} Hz). Telephone/narrowband compression removes high-frequency spoofing cues."
            )
        if clipping_ratio > 0.01:
            warnings.append(
                f"Audio clipping detected ({clipping_ratio * 100:.1f}% of samples near peak)."
            )
        if silence_ratio > 0.65:
            warnings.append(
                "Majority of audio appears silent or very quiet; speech evidence may be insufficient."
            )
        if rms < 0.005:
            warnings.append("Audio recording volume is extremely low.")
        if n_frames >= 4 and snr_proxy_db < 10.0:
            warnings.append(
                f"Low estimated signal-to-noise ratio ({snr_proxy_db:.1f} dB). Background noise or steady hum may reduce accuracy."
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": self.name,
            "status": "completed",
            "metrics": metrics,
            "warnings": warnings,
            "quality_tier": self._quality_tier(warnings),
            "processing_time_ms": elapsed_ms,
        }

    def assess_video(self, video_meta: dict[str, Any], frame_sharpness: list[float]) -> dict[str, Any]:
        started = time.perf_counter()
        warnings: list[str] = []

        width = int(video_meta.get("width", 0))
        height = int(video_meta.get("height", 0))
        fps = float(video_meta.get("fps", 0.0))
        duration = float(video_meta.get("duration_seconds", 0.0))
        avg_sharpness = float(np.mean(frame_sharpness)) if frame_sharpness else 0.0

        metrics = {
            **video_meta,
            "avg_frame_sharpness_laplacian": round(avg_sharpness, 2),
        }

        if min(width, height) < 360:
            warnings.append(
                f"Low video resolution ({width}x{height}px). Heavy compression or downscaling reduces frame-level evidence."
            )
        if duration < 1.0:
            warnings.append(
                f"Very short video ({duration:.2f}s). Few independent frames available for analysis."
            )
        if fps and fps < 12:
            warnings.append(f"Low frame rate ({fps:.1f} FPS).")
        if frame_sharpness and avg_sharpness < 55:
            warnings.append(
                "Sampled video frames appear blurry or motion-smeared, which degrades visual detection reliability."
            )
        if not video_meta.get("has_audio", False):
            warnings.append("No audio track detected; audio anti-spoofing could not be performed.")

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": self.name,
            "status": "completed",
            "metrics": metrics,
            "warnings": warnings,
            "quality_tier": self._quality_tier(warnings),
            "processing_time_ms": elapsed_ms,
        }

    @staticmethod
    def _quality_tier(warnings: list[str]) -> str:
        if len(warnings) == 0:
            return "good"
        if len(warnings) <= 2:
            return "moderate"
        return "low"
