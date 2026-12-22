# =========================================================
# SECUREX IMAGE DEEPFAKE ANALYSIS AGENT
# =========================================================
# Uses real pretrained Hugging Face Vision Transformer model:
#   Primary : prithivMLmods/Deep-Fake-Detector-v2-Model
#   Optional: Organika/sdxl-detector (if downloaded/enabled)
#
# Key integrity guarantees:
#   - Reads id2label dynamically from model config.json
#   - Dual-pass on image + largest detected face crop when a
#     frontal face is present (helps catch face manipulations)
#   - Generates a genuine PyTorch gradient saliency overlay
#     heatmap (input-gradient magnitude from the actual model)
#     — NEVER a fabricated heatmap!
#   - Reports unavailable cleanly if weights are not cached.
# =========================================================

import base64
import io
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

from .config import (
    CPU_THREADS,
    ENABLE_SDXL_MODEL,
    MODELS_CACHE_DIR,
    MODEL_REGISTRY,
)


class ImageAnalysisAgent:
    name = "image_analysis_agent"

    def __init__(self):
        self._lock = threading.Lock()
        self._models: dict[str, dict[str, Any]] = {}
        self._load_errors: dict[str, str] = {}

    def _is_cached_locally(self, model_id: str) -> bool:
        """Check if model weights exist in local Hugging Face cache."""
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

    def _resolve_label_indices(self, id2label: dict, registry_entry: dict) -> tuple[int | None, int | None]:
        manip_idx = None
        auth_idx = None
        manip_names = registry_entry["manipulation_labels"]
        auth_names = registry_entry["authentic_labels"]
        for k, v in id2label.items():
            idx = int(k)
            lbl = str(v).strip().lower()
            if lbl in manip_names:
                manip_idx = idx
            elif lbl in auth_names:
                auth_idx = idx
        return manip_idx, auth_idx

    def _load_model(self, registry_key: str) -> dict[str, Any] | None:
        if registry_key in self._models:
            return self._models[registry_key]

        entry = MODEL_REGISTRY[registry_key]
        model_id = entry["model_id"]

        if not self._is_cached_locally(model_id):
            self._load_errors[registry_key] = (
                f"Model weights for '{model_id}' are not downloaded locally. "
                "Run 'python setup_models.py' inside backend/ to download them."
            )
            return None

        with self._lock:
            if registry_key in self._models:
                return self._models[registry_key]
            try:
                import torch
                from transformers import AutoImageProcessor, AutoModelForImageClassification

                torch.set_num_threads(CPU_THREADS)

                processor = AutoImageProcessor.from_pretrained(
                    model_id,
                    cache_dir=str(MODELS_CACHE_DIR),
                    local_files_only=True,
                )
                model = AutoModelForImageClassification.from_pretrained(
                    model_id,
                    cache_dir=str(MODELS_CACHE_DIR),
                    local_files_only=True,
                )
                model.eval()
                model.to("cpu")

                upstream_id2label = getattr(model.config, "id2label", {}) or {}
                id2label = entry.get("id2label_override") or upstream_id2label
                manip_idx, auth_idx = self._resolve_label_indices(id2label, entry)
                if manip_idx is None:
                    raise RuntimeError(
                        f"Could not map manipulation label from id2label={id2label}"
                    )

                bundle = {
                    "model": model,
                    "processor": processor,
                    "id2label": id2label,
                    "upstream_id2label": upstream_id2label,
                    "id2label_override_applied": bool(entry.get("id2label_override")),
                    "manipulation_idx": manip_idx,
                    "authentic_idx": auth_idx,
                    "entry": entry,
                }
                self._models[registry_key] = bundle
                self._load_errors.pop(registry_key, None)
                return bundle
            except Exception as exc:
                self._load_errors[registry_key] = f"Failed to load '{model_id}': {exc}"
                return None

    def get_status(self) -> dict[str, Any]:
        primary = MODEL_REGISTRY["image_deepfake"]
        primary_cached = self._is_cached_locally(primary["model_id"])
        secondary = MODEL_REGISTRY["image_ai_generated"]
        secondary_cached = self._is_cached_locally(secondary["model_id"])
        return {
            "primary_model": {
                "model_id": primary["model_id"],
                "version": primary["version"],
                "task_scope": primary["task_scope"],
                "license": primary["license"],
                "approx_size_mb": primary["approx_size_mb"],
                "cached_locally": primary_cached,
                "loaded": "image_deepfake" in self._models,
                "available": primary_cached,
                "error": self._load_errors.get("image_deepfake"),
                "limitations": primary["limitations"],
            },
            "secondary_ai_gen_model": {
                "model_id": secondary["model_id"],
                "version": secondary["version"],
                "task_scope": secondary["task_scope"],
                "enabled": ENABLE_SDXL_MODEL,
                "cached_locally": secondary_cached,
                "loaded": "image_ai_generated" in self._models,
                "available": ENABLE_SDXL_MODEL and secondary_cached,
            },
        }

    def _predict_pil(self, bundle: dict[str, Any], pil_image, compute_saliency: bool = False) -> dict[str, Any]:
        import torch

        processor = bundle["processor"]
        model = bundle["model"]
        manip_idx = bundle["manipulation_idx"]
        auth_idx = bundle["authentic_idx"]
        id2label = bundle["id2label"]

        inputs = processor(images=pil_image, return_tensors="pt")
        pixel_values = inputs["pixel_values"]

        saliency_b64 = None
        if compute_saliency:
            try:
                pv_grad = pixel_values.clone().detach().requires_grad_(True)
                model.zero_grad(set_to_none=True)
                out = model(pixel_values=pv_grad)
                logits = out.logits
                probs = torch.softmax(logits, dim=-1)[0].detach()
                target_logit = logits[0, manip_idx]
                target_logit.backward()
                grad = pv_grad.grad[0].detach().abs().mean(dim=0).cpu().numpy()
                saliency_b64 = self._render_saliency_overlay(pil_image, grad)
                model.zero_grad(set_to_none=True)
            except Exception:
                with torch.no_grad():
                    logits = model(pixel_values=pixel_values).logits
                    probs = torch.softmax(logits, dim=-1)[0]
                saliency_b64 = None
        else:
            with torch.no_grad():
                logits = model(pixel_values=pixel_values).logits
                probs = torch.softmax(logits, dim=-1)[0]

        probs_list = probs.cpu().numpy().tolist()
        manip_score = float(probs_list[manip_idx])
        auth_score = (
            float(probs_list[auth_idx]) if auth_idx is not None else float(1.0 - manip_score)
        )
        pred_idx = int(np.argmax(probs_list))
        pred_label = str(id2label.get(pred_idx, id2label.get(str(pred_idx), pred_idx)))

        return {
            "predicted_label": pred_label,
            "raw_manipulation_score": round(manip_score, 4),
            "raw_authentic_score": round(auth_score, 4),
            "score_is_calibrated": False,
            "class_scores": {
                str(id2label.get(i, id2label.get(str(i), i))): round(float(p), 4)
                for i, p in enumerate(probs_list)
            },
            "saliency_heatmap_base64": saliency_b64,
        }

    @staticmethod
    def _render_saliency_overlay(pil_image, grad_map: np.ndarray) -> str | None:
        """
        Blend genuine input-gradient saliency map onto the resized input image
        as a PNG base64 data URI. Clearly labeled in UI as model gradient
        attribution (not pixel-perfect forgery segmentation).
        """
        try:
            import cv2

            # Normalize smoothly
            g = np.maximum(grad_map, 0)
            p99 = float(np.percentile(g, 99))
            if p99 <= 1e-12:
                return None
            g_norm = np.clip(g / p99, 0.0, 1.0)
            g_norm = cv2.GaussianBlur(g_norm.astype(np.float32), (9, 9), 0)

            base_rgb = np.array(pil_image.convert("RGB").resize((224, 224)))
            heat_u8 = np.uint8(255 * g_norm)
            heatmap_bgr = cv2.applyColorMap(heat_u8, cv2.COLORMAP_INFERNO)
            heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)
            blended = cv2.addWeighted(base_rgb, 0.58, heatmap_rgb, 0.42, 0)

            from PIL import Image

            buf = io.BytesIO()
            Image.fromarray(blended).save(buf, format="PNG")
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            return None

    def analyze_pil_image(
        self,
        pil_image,
        faces: list[dict[str, int]] | None = None,
        compute_saliency: bool = True,
        run_secondary: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        bundle = self._load_model("image_deepfake")
        if bundle is None:
            entry = MODEL_REGISTRY["image_deepfake"]
            return {
                "agent": self.name,
                "status": "unavailable",
                "model_id": entry["model_id"],
                "model_version": entry["version"],
                "task_scope": entry["task_scope"],
                "error": self._load_errors.get("image_deepfake", "Model unavailable."),
                "raw_manipulation_score": None,
                "raw_authentic_score": None,
                "score_is_calibrated": False,
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }

        try:
            rgb_image = pil_image.convert("RGB")
            full_res = self._predict_pil(bundle, rgb_image, compute_saliency=compute_saliency)

            face_res = None
            face_crop_box = None
            if faces:
                box = faces[0]
                w, h = rgb_image.size
                pad_x = int(box["w"] * 0.25)
                pad_y = int(box["h"] * 0.25)
                x1 = max(0, box["x"] - pad_x)
                y1 = max(0, box["y"] - pad_y)
                x2 = min(w, box["x"] + box["w"] + pad_x)
                y2 = min(h, box["y"] + box["h"] + pad_y)
                if (x2 - x1) >= 60 and (y2 - y1) >= 60:
                    face_crop_box = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
                    crop = rgb_image.crop((x1, y1, x2, y2))
                    face_res = self._predict_pil(bundle, crop, compute_saliency=False)

            secondary_res = None
            if run_secondary and ENABLE_SDXL_MODEL:
                sec_bundle = self._load_model("image_ai_generated")
                if sec_bundle is not None:
                    sec_pred = self._predict_pil(sec_bundle, rgb_image, compute_saliency=False)
                    secondary_res = {
                        "model_id": sec_bundle["entry"]["model_id"],
                        "version": sec_bundle["entry"]["version"],
                        "task_scope": sec_bundle["entry"]["task_scope"],
                        **sec_pred,
                    }

            entry = bundle["entry"]
            return {
                "agent": self.name,
                "status": "completed",
                "model_id": entry["model_id"],
                "model_version": entry["version"],
                "task_scope": entry["task_scope"],
                "license": entry["license"],
                "limitations": entry["limitations"],
                "predicted_label": full_res["predicted_label"],
                "raw_manipulation_score": full_res["raw_manipulation_score"],
                "raw_authentic_score": full_res["raw_authentic_score"],
                "score_is_calibrated": False,
                "full_image_result": full_res,
                "face_crop_result": face_res,
                "face_crop_box": face_crop_box,
                "secondary_ai_generated_result": secondary_res,
                "saliency_heatmap_base64": full_res.get("saliency_heatmap_base64"),
                "saliency_method": (
                    "PyTorch input-gradient saliency magnitude (highlights regions influencing model logit; not exact forgery segmentation)"
                    if full_res.get("saliency_heatmap_base64")
                    else None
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
                "error": f"Image inference failed: {exc}",
                "raw_manipulation_score": None,
                "raw_authentic_score": None,
                "score_is_calibrated": False,
                "processing_time_ms": int((time.perf_counter() - started) * 1000),
            }

    def analyze_image_file(self, image_path: Path, faces: list[dict[str, int]] | None = None) -> dict[str, Any]:
        from PIL import Image, ImageOps

        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            return self.analyze_pil_image(
                img,
                faces=faces,
                compute_saliency=True,
                run_secondary=ENABLE_SDXL_MODEL,
            )
