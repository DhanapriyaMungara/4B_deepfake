# =========================================================
# SECUREX AUDIO DEEPFAKE & ANTI-SPOOFING AGENT
# =========================================================
# Uses real pretrained Hugging Face Wav2Vec2 model:
#   mo-thecreator/Deepfake-audio-detection (Apache 2.0)
#
# Key integrity guarantees:
#   - Reads id2label dynamically from model config.json
#     (note: on this checkpoint, 0='fake', 1='real')
#   - Standardizes input to 16 kHz mono float32 waveform
#   - Uses FFmpeg fallback to decode MP3 reliably on Windows
#   - Evaluates sliding 4-second windows on longer audio
#   - Explicitly disclaims: anti-spoofing does NOT prove
#     who the speaker is (no identity claims!).
# =========================================================

import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from .config import (
    AUDIO_CHUNK_SECONDS,
    AUDIO_MAX_CHUNKS,
    AUDIO_TARGET_SR,
    CPU_THREADS,
    MAX_AUDIO_SECONDS,
    MODELS_CACHE_DIR,
    MODEL_REGISTRY,
    TMP_MEDIA_DIR,
)
from .file_security import get_ffmpeg_executable, safe_delete_file


class AudioAnalysisAgent:
    name = "audio_analysis_agent"

    def __init__(self):
        self._lock = threading.Lock()
        self._bundle: dict[str, Any] | None = None
        self._load_error: str | None = None

    def _is_cached_locally(self, model_id: str) -> bool:
        safe_folder = "models--" + model_id.replace("/", "--")
        for base in [
            MODELS_CACHE_DIR,
            Path.home() / ".cache" / "huggingface" / "hub",
        ]:
            target = base / safe_folder
            if target.exists() and any(target.rglob("*.safetensors")):
                return True
            if target.exists() and any(target.rglob("pytorch_model.bin")):
                return True
        return False

    def _resolve_label_indices(self, id2label: dict, entry: dict) -> tuple[int | None, int | None]:
        manip_idx = None
        auth_idx = None
        for k, v in id2label.items():
            idx = int(k)
            lbl = str(v).strip().lower()
            if lbl in entry["manipulation_labels"]:
                manip_idx = idx
            elif lbl in entry["authentic_labels"]:
                auth_idx = idx
        return manip_idx, auth_idx

    def _load_model(self) -> dict[str, Any] | None:
        if self._bundle is not None:
            return self._bundle

        entry = MODEL_REGISTRY["audio_antispoof"]
        model_id = entry["model_id"]

        if not self._is_cached_locally(model_id):
            self._load_error = (
                f"Model weights for '{model_id}' are not downloaded locally. "
                "Run 'python setup_models.py' inside backend/ to download them."
            )
            return None

        with self._lock:
            if self._bundle is not None:
                return self._bundle
            try:
                import torch
                from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

                torch.set_num_threads(CPU_THREADS)

                extractor = AutoFeatureExtractor.from_pretrained(
                    model_id,
                    cache_dir=str(MODELS_CACHE_DIR),
                    local_files_only=True,
                )
                model = AutoModelForAudioClassification.from_pretrained(
                    model_id,
                    cache_dir=str(MODELS_CACHE_DIR),
                    local_files_only=True,
                )
                model.eval()
                model.to("cpu")

                id2label = getattr(model.config, "id2label", {}) or {}
                manip_idx, auth_idx = self._resolve_label_indices(id2label, entry)
                if manip_idx is None:
                    raise RuntimeError(
                        f"Could not map spoof/fake label from id2label={id2label}"
                    )

                self._bundle = {
                    "model": model,
                    "extractor": extractor,
                    "id2label": id2label,
                    "manipulation_idx": manip_idx,
                    "authentic_idx": auth_idx,
                    "entry": entry,
                }
                self._load_error = None
                return self._bundle
            except Exception as exc:
                self._load_error = f"Failed to load '{model_id}': {exc}"
                return None

    def get_status(self) -> dict[str, Any]:
        entry = MODEL_REGISTRY["audio_antispoof"]
        cached = self._is_cached_locally(entry["model_id"])
        return {
            "primary_model": {
                "model_id": entry["model_id"],
                "version": entry["version"],
                "task_scope": entry["task_scope"],
                "license": entry["license"],
                "approx_size_mb": entry["approx_size_mb"],
                "cached_locally": cached,
                "loaded": self._bundle is not None,
                "available": cached,
                "error": self._load_error,
                "limitations": entry["limitations"],
            }
        }

    def load_waveform_16k_mono(self, audio_path: Path) -> tuple[np.ndarray, int, int]:
        """
        Load audio file into 16 kHz mono float32 numpy array.
        Returns (waveform_16k, target_sr, original_sr).
        """
        import librosa
        import soundfile as sf

        original_sr = AUDIO_TARGET_SR
        tmp_wav = None
        source_path = audio_path

        # Try soundfile directly first (fastest & cleanest for WAV)
        try:
            info = sf.info(str(audio_path))
            original_sr = int(info.samplerate)
            data, sr = sf.read(str(audio_path), dtype="float32", always_2d=True)
            mono = data.mean(axis=1)
        except Exception:
            # Fallback to FFmpeg conversion to 16 kHz mono WAV (great for MP3/M4A/etc.)
            ffmpeg = get_ffmpeg_executable()
            if ffmpeg:
                tmp_wav = TMP_MEDIA_DIR / f"conv_{uuid.uuid4().hex}.wav"
                cmd = [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(audio_path),
                    "-ac",
                    "1",
                    "-ar",
                    str(AUDIO_TARGET_SR),
                    "-t",
                    str(MAX_AUDIO_SECONDS),
                    str(tmp_wav),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
                if proc.returncode != 0 or not tmp_wav.exists():
                    safe_delete_file(tmp_wav)
                    raise RuntimeError("Audio decoding failed with FFmpeg.")
                source_path = tmp_wav
            try:
                mono, sr = librosa.load(str(source_path), sr=AUDIO_TARGET_SR, mono=True, duration=MAX_AUDIO_SECONDS)
                original_sr = int(sr)
            finally:
                if tmp_wav:
                    safe_delete_file(tmp_wav)
        else:
            max_samples_orig = int(MAX_AUDIO_SECONDS * sr)
            if len(mono) > max_samples_orig:
                mono = mono[:max_samples_orig]
            if sr != AUDIO_TARGET_SR:
                mono = librosa.resample(mono, orig_sr=sr, target_sr=AUDIO_TARGET_SR)

        mono = np.asarray(mono, dtype=np.float32)
        if np.max(np.abs(mono)) > 0:
            mono = mono / max(1.0, float(np.max(np.abs(mono))))
        return mono, AUDIO_TARGET_SR, original_sr

    def _split_chunks(self, waveform: np.ndarray, sr: int) -> list[tuple[float, float, np.ndarray]]:
        chunk_len = int(AUDIO_CHUNK_SECONDS * sr)
        if len(waveform) <= chunk_len:
            return [(0.0, round(len(waveform) / sr, 2), waveform)]

        # Evenly spaced windows covering the recording up to AUDIO_MAX_CHUNKS
        max_start = len(waveform) - chunk_len
        n_chunks = min(AUDIO_MAX_CHUNKS, max(2, int(np.ceil(len(waveform) / chunk_len))))
        starts = np.linspace(0, max_start, num=n_chunks, dtype=int)
        chunks = []
        for s in starts:
            seg = waveform[s : s + chunk_len]
            chunks.append((round(s / sr, 2), round((s + len(seg)) / sr, 2), seg))
        return chunks

    def analyze_waveform(self, waveform: np.ndarray, sr: int = AUDIO_TARGET_SR) -> dict[str, Any]:
        started = time.perf_counter()
        bundle = self._load_model()
        if bundle is None:
            entry = MODEL_REGISTRY["audio_antispoof"]
            return {
                "agent": self.name,
                "status": "unavailable",
                "model_id": entry["model_id"],
                "model_version": entry["version"],
                "task_scope": entry["task_scope"],
                "error": self._load_error or "Audio model unavailable.",
                "raw_manipulation_score": None,
                "raw_authentic_score": None,
                "score_is_calibrated": False,
                "speaker_identity_disclaimer": (
                    "Voice anti-spoofing does NOT verify speaker identity."
                ),
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }

        try:
            import torch

            extractor = bundle["extractor"]
            model = bundle["model"]
            manip_idx = bundle["manipulation_idx"]
            auth_idx = bundle["authentic_idx"]
            id2label = bundle["id2label"]

            chunks = self._split_chunks(waveform, sr)
            chunk_results = []
            manip_scores = []

            for start_s, end_s, seg in chunks:
                if len(seg) < int(0.25 * sr):
                    continue
                inputs = extractor(
                    seg,
                    sampling_rate=sr,
                    return_tensors="pt",
                    padding=True,
                )
                with torch.no_grad():
                    logits = model(**inputs).logits
                    probs = torch.softmax(logits, dim=-1)[0].cpu().numpy().tolist()

                m_score = float(probs[manip_idx])
                a_score = float(probs[auth_idx]) if auth_idx is not None else float(1.0 - m_score)
                pred_idx = int(np.argmax(probs))
                pred_label = str(id2label.get(pred_idx, id2label.get(str(pred_idx), pred_idx)))

                manip_scores.append(m_score)
                chunk_results.append({
                    "start_sec": start_s,
                    "end_sec": end_s,
                    "predicted_label": pred_label,
                    "raw_manipulation_score": round(m_score, 4),
                    "raw_authentic_score": round(a_score, 4),
                })

            if not manip_scores:
                raise RuntimeError("Audio recording was too short for model inference (<0.25s).")

            mean_manip = float(np.mean(manip_scores))
            max_manip = float(np.max(manip_scores))
            min_manip = float(np.min(manip_scores))
            # Overall reported score uses mean across analyzed windows (documented!)
            overall_manip = mean_manip
            overall_auth = 1.0 - overall_manip
            pred_label = (
                str(id2label.get(manip_idx, "fake"))
                if overall_manip >= 0.5
                else str(id2label.get(auth_idx, "real"))
            )

            entry = bundle["entry"]
            return {
                "agent": self.name,
                "status": "completed",
                "model_id": entry["model_id"],
                "model_version": entry["version"],
                "task_scope": entry["task_scope"],
                "license": entry["license"],
                "limitations": entry["limitations"],
                "predicted_label": pred_label,
                "raw_manipulation_score": round(overall_manip, 4),
                "raw_authentic_score": round(overall_auth, 4),
                "score_is_calibrated": False,
                "window_aggregation": "mean_over_windows",
                "window_stats": {
                    "windows_analyzed": len(chunk_results),
                    "mean_score": round(mean_manip, 4),
                    "max_score": round(max_manip, 4),
                    "min_score": round(min_manip, 4),
                    "score_spread": round(max_manip - min_manip, 4),
                },
                "window_results": chunk_results,
                "speaker_identity_disclaimer": (
                    "Voice anti-spoofing detects synthetic/manipulated speech artifacts only. "
                    "It does NOT prove or verify the identity of the speaker."
                ),
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }
        except Exception as exc:
            entry = bundle["entry"]
            return {
                "agent": self.name,
                "status": "error",
                "model_id": entry["model_id"],
                "model_version": entry["version"],
                "task_scope": entry["task_scope"],
                "error": f"Audio inference failed: {exc}",
                "raw_manipulation_score": None,
                "raw_authentic_score": None,
                "score_is_calibrated": False,
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }
