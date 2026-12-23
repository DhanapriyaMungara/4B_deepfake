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


from .config import (
    IMAGE_BLUR_LAPLACIAN_THRESHOLD,
    PORTRAIT_FACE_MIN_AREA_RATIO,
    PORTRAIT_FACE_MIN_DIM_PX,
)


class MediaQualityAgent:
    name = "media_quality_agent"

    def __init__(self):
        self._face_cascade = None
        self._yunet_detector = None
        self._yunet_input_size = None
        self._face_backend = "unavailable"

    def _get_yunet_detector(self):
        """
        Load OpenCV 5.x-compatible YuNet ONNX face detector (~227 KB, MIT).
        OpenCV 5.1.0 removed cv2.CascadeClassifier and Haar XML files.
        """
        if self._yunet_detector is not None:
            return self._yunet_detector
        try:
            import cv2
            from .config import MODELS_CACHE_DIR

            if not hasattr(cv2, "FaceDetectorYN"):
                return None
            model_path = MODELS_CACHE_DIR / "face_detection_yunet_2023mar.onnx"
            if not model_path.exists():
                return None
            self._yunet_detector = cv2.FaceDetectorYN.create(
                str(model_path), "", (320, 320), score_threshold=0.6, nms_threshold=0.3
            )
            self._yunet_input_size = (320, 320)
            self._face_backend = "yunet_onnx"
            return self._yunet_detector
        except Exception:
            self._yunet_detector = None
            return None

    def _get_face_cascade(self):
        """Fallback for OpenCV 4.x environments where CascadeClassifier exists."""
        if self._face_cascade is not None:
            return self._face_cascade
        try:
            import cv2

            if not hasattr(cv2, "CascadeClassifier"):
                return None
            cascade_path = (
                Path(cv2.data.haarcascades)
                / "haarcascade_frontalface_default.xml"
            )
            if cascade_path.exists():
                cc = cv2.CascadeClassifier(str(cascade_path))
                if not cc.empty():
                    self._face_cascade = cc
                    self._face_backend = "haar_cascade"
        except Exception:
            self._face_cascade = None
        return self._face_cascade

    def detect_faces(self, rgb_image: np.ndarray) -> list[dict[str, int]]:
        """
        Detect faces using OpenCV YuNet ONNX (primary, OpenCV 5.x compatible)
        with Haar Cascade fallback on OpenCV 4.x. Returns [{x,y,w,h}].
        """
        try:
            import cv2

            h, w = rgb_image.shape[:2]
            yunet = self._get_yunet_detector()
            if yunet is not None:
                if self._yunet_input_size != (w, h):
                    yunet.setInputSize((w, h))
                    self._yunet_input_size = (w, h)
                bgr = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2BGR)
                _, dets = yunet.detect(bgr)
                results = []
                if dets is not None:
                    for d in dets:
                        fx, fy, fw, fh = int(d[0]), int(d[1]), int(d[2]), int(d[3])
                        if fw >= 20 and fh >= 20:
                            x1 = max(0, fx)
                            y1 = max(0, fy)
                            rw = min(w - x1, fw)
                            rh = min(h - y1, fh)
                            if rw >= 20 and rh >= 20:
                                results.append({"x": x1, "y": y1, "w": rw, "h": rh})
                results.sort(key=lambda b: b["w"] * b["h"], reverse=True)
                return results[:5]

            cascade = self._get_face_cascade()
            if cascade is None:
                self._face_backend = "unavailable"
                return []
            gray = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)
            min_size = max(40, min(h, w) // 10)
            faces = cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_size, min_size),
            )
            results = [
                {"x": int(x), "y": int(y), "w": int(fw), "h": int(fh)}
                for x, y, fw, fh in faces
            ]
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

    @staticmethod
    def has_portrait_face(faces: list[dict[str, int]], width: int, height: int) -> bool:
        """
        Determine whether detected face(s) represent a human portrait suitable for
        the portrait-manipulation ViT detector (vs. logos, artwork, landscapes, or
        tiny incidental background faces).
        """
        if not faces or width <= 0 or height <= 0:
            return False
        img_area = float(width * height)
        for f in faces:
            fw = int(f.get("w", 0))
            fh = int(f.get("h", 0))
            if max(fw, fh) >= PORTRAIT_FACE_MIN_DIM_PX and (fw * fh) / img_area >= PORTRAIT_FACE_MIN_AREA_RATIO:
                return True
        return False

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

            has_portrait = self.has_portrait_face(faces, width, height)
            is_blurry = laplacian_var < IMAGE_BLUR_LAPLACIAN_THRESHOLD

            metrics = {
                "width": width,
                "height": height,
                "format": img_format,
                "sharpness_laplacian_var": round(laplacian_var, 2),
                "is_blurry": is_blurry,
                "brightness_mean": round(brightness, 2),
                "contrast_std": round(contrast, 2),
                "jpeg_blockiness_ratio": blockiness,
                "face_count": len(faces),
                "has_portrait_face": has_portrait,
                "faces": faces,
            }

            if min(width, height) < 224:
                warnings.append(
                    f"Low image resolution ({width}x{height}px). Detectors perform less reliably below 224px."
                )
            if is_blurry:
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
            if not has_portrait:
                warnings.append(
                    "No clear human portrait face detected. Portrait-manipulation analysis is not appropriate for non-portrait artwork, logos, illustrations, or scenes."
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

        # -------------------------------------------------
        # SPEECH-SUITABILITY CHECKS
        # -------------------------------------------------
        # Anti-spoofing models (Wav2Vec2) are trained on human
        # speech. Pure tones, DTMF beeps, steady noise, or
        # near-silent clips are out-of-distribution and often
        # trigger extreme uncalibrated 'fake' scores (e.g. 1.0).
        # -------------------------------------------------
        speech_reasons: list[str] = []
        rms_mod_cv = 0.0
        zcr_std = 0.0
        spec_flatness_mean = 0.0
        spec_centroid_mean = 0.0
        top_bin_energy_ratio = 0.0
        spec_bw_mean = 0.0
        active_speech_band_ratio = 0.0

        try:
            import librosa

            # Frame-level amplitude modulation (human speech alternates
            # syllables/pauses; pure tones & steady noise have flat envelopes)
            if n_frames >= 8:
                rms_mean = float(np.mean(frame_rms)) + 1e-9
                rms_mod_cv = float(np.std(frame_rms) / rms_mean)
            else:
                rms_mod_cv = 0.0

            zcr = librosa.feature.zero_crossing_rate(y=x, frame_length=512, hop_length=256)[0]
            zcr_std = float(np.std(zcr)) if len(zcr) else 0.0

            stft_mag = np.abs(librosa.stft(x, n_fft=1024, hop_length=256))
            power = stft_mag ** 2
            total_power = float(np.sum(power)) + 1e-12

            # Concentration in top 3 frequency bins catches sine/harmonic test tones
            mean_bin_power = np.mean(power, axis=1)
            top3_ratio = float(np.sum(np.sort(mean_bin_power)[-3:]) / (np.sum(mean_bin_power) + 1e-12))
            top_bin_energy_ratio = top3_ratio

            # Fraction of energy inside typical speech core band (100 Hz - 4000 Hz)
            freqs = librosa.fft_frequencies(sr=sample_rate, n_fft=1024)
            speech_mask = (freqs >= 100.0) & (freqs <= 4000.0)
            active_speech_band_ratio = float(np.sum(power[speech_mask, :]) / total_power)

            flatness = librosa.feature.spectral_flatness(S=stft_mag)[0]
            spec_flatness_mean = float(np.mean(flatness)) if len(flatness) else 0.0
            spec_centroid_mean = float(
                np.mean(librosa.feature.spectral_centroid(S=stft_mag, sr=sample_rate))
            )
            spec_bw_mean = float(
                np.mean(librosa.feature.spectral_bandwidth(S=stft_mag, sr=sample_rate))
            )

            # Evaluate out-of-distribution / non-speech indicators
            if top_bin_energy_ratio > 0.72:
                speech_reasons.append(
                    f"Audio energy is heavily concentrated in a few narrow frequencies "
                    f"(top-3 bin ratio {top_bin_energy_ratio:.2f}), consistent with a synthetic tone, beep, or hum rather than natural speech."
                )
            if spec_flatness_mean > 0.45:
                speech_reasons.append(
                    f"High spectral flatness ({spec_flatness_mean:.2f}), consistent with broadband noise or static rather than human speech."
                )
            if n_frames >= 12 and rms_mod_cv < 0.20 and zcr_std < 0.02:
                speech_reasons.append(
                    f"Audio envelope and zero-crossing rate are abnormally steady "
                    f"(RMS CV {rms_mod_cv:.2f}, ZCR std {zcr_std:.3f}), lacking typical syllable/pause variation of speech."
                )
            if active_speech_band_ratio < 0.35:
                speech_reasons.append(
                    f"Most energy lies outside the primary speech band 100–4000 Hz "
                    f"(in-band ratio {active_speech_band_ratio:.2f})."
                )
            if spec_bw_mean < 450.0 and top_bin_energy_ratio > 0.45:
                speech_reasons.append(
                    f"Very narrow spectral bandwidth ({spec_bw_mean:.0f} Hz) inconsistent with wideband human speech."
                )
        except Exception as exc:
            warnings.append(f"Extended speech-suitability analysis skipped: {exc}")

        # Hard suitability gates from core audio quality metrics
        if duration_sec < 1.0:
            speech_reasons.append(
                f"Recording is too short ({duration_sec:.2f}s < 1.0s) for reliable speech anti-spoofing."
            )
        if silence_ratio > 0.85 or rms < 0.003:
            speech_reasons.append(
                "Recording is mostly silent or too quiet to contain analyzable speech."
            )

        speech_suitable = len(speech_reasons) == 0

        metrics = {
            "duration_seconds": round(duration_sec, 2),
            "original_sample_rate": original_sr or sample_rate,
            "analyzed_sample_rate": sample_rate,
            "rms_energy": round(rms, 4),
            "peak_amplitude": round(peak, 4),
            "clipping_ratio": round(clipping_ratio, 4),
            "silence_ratio": round(silence_ratio, 4),
            "estimated_snr_proxy_db": snr_proxy_db,
            "rms_modulation_cv": round(rms_mod_cv, 3),
            "zcr_std": round(zcr_std, 4),
            "spectral_flatness_mean": round(spec_flatness_mean, 4),
            "spectral_centroid_hz": round(spec_centroid_mean, 1),
            "spectral_bandwidth_hz": round(spec_bw_mean, 1),
            "top3_bin_energy_ratio": round(top_bin_energy_ratio, 4),
            "speech_band_energy_ratio": round(active_speech_band_ratio, 4),
            "speech_suitable": speech_suitable,
            "speech_suitability_reasons": speech_reasons,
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
        for reason in speech_reasons:
            warnings.append(f"Speech-suitability gate: {reason}")

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        tier = "low" if not speech_suitable else self._quality_tier(warnings)
        return {
            "agent": self.name,
            "status": "completed",
            "metrics": metrics,
            "warnings": warnings,
            "quality_tier": tier,
            "speech_suitable": speech_suitable,
            "speech_suitability_reasons": speech_reasons,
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
