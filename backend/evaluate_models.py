# =========================================================
# SECUREX ROBUSTNESS & ACCURACY EVALUATION SCRIPT
# =========================================================
# Evaluates the actual loaded SecureX media detectors on
# a labeled folder structure without fabricating metrics:
#
#   --dataset-dir <path>/
#       real/   (genuine images or WAV/MP3 audio)
#       fake/   (manipulated/synthetic images or audio)
#
# Evaluates baseline (original) AND real-world degradations:
#   - Images: original, jpeg_q40, resized_160, blurred, center_crop_75
#   - Audio : original, gaussian_noise_20db, low_volume, resampled_8khz
#
# Computes: Accuracy, Precision, Recall, F1, ROC-AUC,
#           Confusion Matrix, FPR, FNR, EER (audio),
#           Avg processing time (ms), Peak RAM (MB).
# =========================================================

import argparse
import io
import json
import time
import tracemalloc
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from media_engine.audio_agent import AudioAnalysisAgent
from media_engine.image_agent import ImageAnalysisAgent


def compute_eer(y_true: list[int], y_scores: list[float]) -> float | None:
    if len(set(y_true)) < 2:
        return None
    fpr, tpr, _ = roc_curve(y_true, y_scores)
    fnr = 1.0 - tpr
    idx = int(np.nanargmin(np.abs(fnr - fpr)))
    return round(float(0.5 * (fpr[idx] + fnr[idx])), 4)


def compute_metrics(y_true: list[int], y_scores: list[float], threshold: float = 0.5) -> dict:
    y_pred = [1 if s >= threshold else 0 for s in y_scores]
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    fnr = fn / (fn + tp) if (fn + tp) else 0.0
    roc = None
    if len(set(y_true)) >= 2:
        roc = round(float(roc_auc_score(y_true, y_scores)), 4)

    return {
        "sample_count": len(y_true),
        "threshold": threshold,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": roc,
        "fpr": round(float(fpr), 4),
        "fnr": round(float(fnr), 4),
        "eer": compute_eer(y_true, y_scores),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def apply_image_transform(img: Image.Image, condition: str) -> Image.Image:
    rgb = img.convert("RGB")
    if condition == "original":
        return rgb
    if condition == "jpeg_q40":
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=40)
        buf.seek(0)
        return Image.open(buf).convert("RGB")
    if condition == "resized_160":
        return rgb.resize((160, 160), Image.BILINEAR)
    if condition == "blurred":
        return rgb.filter(ImageFilter.GaussianBlur(radius=1.5))
    if condition == "center_crop_75":
        w, h = rgb.size
        dx, dy = int(w * 0.125), int(h * 0.125)
        return rgb.crop((dx, dy, w - dx, h - dy))
    return rgb


def apply_audio_transform(wav: np.ndarray, sr: int, condition: str) -> np.ndarray:
    x = wav.astype(np.float32)
    if condition == "original":
        return x
    if condition == "gaussian_noise_20db":
        rng = np.random.default_rng(42)
        sig_power = float(np.mean(x ** 2)) + 1e-12
        noise_power = sig_power / (10 ** (20.0 / 10.0))
        noise = rng.normal(0.0, np.sqrt(noise_power), size=x.shape).astype(np.float32)
        return np.clip(x + noise, -1.0, 1.0)
    if condition == "low_volume":
        return x * 0.25
    if condition == "resampled_8khz":
        import librosa
        down = librosa.resample(x, orig_sr=sr, target_sr=8000)
        return librosa.resample(down, orig_sr=8000, target_sr=sr)
    return x


def eval_images(dataset_dir: Path, save_db: bool, dataset_name: str, threshold: float) -> list[dict]:
    agent = ImageAnalysisAgent()
    exts = {".jpg", ".jpeg", ".png"}
    samples: list[tuple[Path, int]] = []
    for label_name, y in [("real", 0), ("fake", 1)]:
        sub = dataset_dir / label_name
        if not sub.exists():
            continue
        for p in sorted(sub.rglob("*")):
            if p.suffix.lower() in exts:
                samples.append((p, y))

    if not samples:
        raise SystemExit(f"No JPG/PNG files found under {dataset_dir}/real and {dataset_dir}/fake")

    conditions = ["original", "jpeg_q40", "resized_160", "blurred", "center_crop_75"]
    results = []

    for cond in conditions:
        y_true, y_scores, times = [], [], []
        tracemalloc.start()
        for path, y in samples:
            with Image.open(path) as img:
                t_img = apply_image_transform(img, cond)
            t0 = time.perf_counter()
            res = agent.analyze_pil_image(t_img, compute_saliency=False, run_secondary=False)
            times.append((time.perf_counter() - t0) * 1000)
            if res["status"] != "completed":
                raise SystemExit(f"Model unavailable/error: {res.get('error')}")
            y_true.append(y)
            y_scores.append(float(res["raw_manipulation_score"]))
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        m = compute_metrics(y_true, y_scores, threshold=threshold)
        m["condition"] = cond
        m["model_id"] = res.get("model_id")
        m["model_version"] = res.get("model_version")
        m["media_type"] = "image"
        m["dataset_name"] = dataset_name
        m["avg_processing_ms"] = int(round(np.mean(times)))
        m["peak_ram_mb"] = round(peak_bytes / (1024 * 1024), 2)
        results.append(m)
        print(f"[{cond:15}] acc={m['accuracy']:.3f} prec={m['precision']:.3f} rec={m['recall']:.3f} f1={m['f1_score']:.3f} fpr={m['fpr']:.3f} auc={m['roc_auc']} avg={m['avg_processing_ms']}ms")

    if save_db:
        _save_results_to_db(results)
    return results


def eval_audio(dataset_dir: Path, save_db: bool, dataset_name: str, threshold: float) -> list[dict]:
    agent = AudioAnalysisAgent()
    exts = {".wav", ".mp3"}
    samples: list[tuple[Path, int]] = []
    for label_name, y in [("real", 0), ("fake", 1)]:
        sub = dataset_dir / label_name
        if not sub.exists():
            continue
        for p in sorted(sub.rglob("*")):
            if p.suffix.lower() in exts:
                samples.append((p, y))

    if not samples:
        raise SystemExit(f"No WAV/MP3 files found under {dataset_dir}/real and {dataset_dir}/fake")

    conditions = ["original", "gaussian_noise_20db", "low_volume", "resampled_8khz"]
    results = []

    for cond in conditions:
        y_true, y_scores, times = [], [], []
        tracemalloc.start()
        for path, y in samples:
            wav, sr, _ = agent.load_waveform_16k_mono(path)
            t_wav = apply_audio_transform(wav, sr, cond)
            t0 = time.perf_counter()
            res = agent.analyze_waveform(t_wav, sr)
            times.append((time.perf_counter() - t0) * 1000)
            if res["status"] != "completed":
                raise SystemExit(f"Model unavailable/error: {res.get('error')}")
            y_true.append(y)
            y_scores.append(float(res["raw_manipulation_score"]))
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        m = compute_metrics(y_true, y_scores, threshold=threshold)
        m["condition"] = cond
        m["model_id"] = res.get("model_id")
        m["model_version"] = res.get("model_version")
        m["media_type"] = "audio"
        m["dataset_name"] = dataset_name
        m["avg_processing_ms"] = int(round(np.mean(times)))
        m["peak_ram_mb"] = round(peak_bytes / (1024 * 1024), 2)
        results.append(m)
        print(f"[{cond:20}] acc={m['accuracy']:.3f} prec={m['precision']:.3f} rec={m['recall']:.3f} f1={m['f1_score']:.3f} eer={m['eer']} avg={m['avg_processing_ms']}ms")

    if save_db:
        _save_results_to_db(results)
    return results


def _save_results_to_db(results: list[dict]) -> None:
    from database import SessionLocal
    from models import ModelEvaluation

    db = SessionLocal()
    try:
        for r in results:
            db.add(
                ModelEvaluation(
                    model_id=r["model_id"] or "unknown",
                    model_version=r.get("model_version"),
                    media_type=r["media_type"],
                    dataset_name=r["dataset_name"],
                    condition_name=r["condition"],
                    sample_count=r["sample_count"],
                    accuracy=str(r["accuracy"]),
                    precision_score=str(r["precision"]),
                    recall_score=str(r["recall"]),
                    f1_score=str(r["f1_score"]),
                    roc_auc=str(r["roc_auc"]) if r["roc_auc"] is not None else None,
                    fpr=str(r["fpr"]),
                    fnr=str(r["fnr"]),
                    eer=str(r["eer"]) if r["eer"] is not None else None,
                    avg_processing_ms=r["avg_processing_ms"],
                    peak_ram_mb=str(r["peak_ram_mb"]),
                    confusion_matrix_json=json.dumps(r["confusion_matrix"]),
                    notes=f"Evaluated at threshold={r['threshold']} on uncalibrated softmax scores.",
                )
            )
        db.commit()
        print(f"\nSaved {len(results)} evaluation rows to PostgreSQL model_evaluations.")
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="SecureX Quality-Aware Robustness Evaluation")
    parser.add_argument("--mode", choices=["image", "audio"], required=True)
    parser.add_argument("--dataset-dir", required=True, help="Folder containing real/ and fake/ subfolders")
    parser.add_argument("--dataset-name", default="custom_eval_set")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--save-db", action="store_true")
    parser.add_argument("--out-json", default="")
    args = parser.parse_args()

    d = Path(args.dataset_dir)
    if args.mode == "image":
        results = eval_images(d, args.save_db, args.dataset_name, args.threshold)
    else:
        results = eval_audio(d, args.save_db, args.dataset_name, args.threshold)

    if args.out_json:
        Path(args.out_json).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Wrote JSON metrics -> {args.out_json}")


if __name__ == "__main__":
    main()
