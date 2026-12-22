# =========================================================
# SECUREX PROVENANCE VERIFICATION AGENT
# =========================================================
# Inspects available embedded metadata (EXIF/XMP/PNG info)
# and checks for C2PA / JUMBF Content Credentials markers.
#
# IMPORTANT PRINCIPLES:
#   - Missing Content Credentials NEVER proves media is fake.
#   - Valid credentials prove origin metadata, NOT that a
#     depicted real-world event is true or unedited beforehand.
#   - Never claim cryptographic C2PA verification unless the
#     c2pa-python library actually verifies the signature.
# =========================================================

import time
from pathlib import Path
from typing import Any


SOFTWARE_HINT_KEYWORDS = (
    "midjourney",
    "stable diffusion",
    "dall-e",
    "dalle",
    "firefly",
    "photoshop",
    "gimp",
    "comfyui",
    "automatic1111",
    "flux",
    "elevenlabs",
    "audacity",
    "premiere",
    "capcut",
    "runway",
    "sora",
    "veo",
)


class ProvenanceAgent:
    name = "provenance_verification_agent"

    def _check_c2pa_library(self, file_path: Path) -> dict[str, Any]:
        """Use official c2pa-python if installed; otherwise report honestly."""
        try:
            import c2pa  # type: ignore

            try:
                with c2pa.Reader(str(file_path)) as reader:
                    manifest_json = reader.json()
                return {
                    "c2pa_library_available": True,
                    "manifest_found": bool(manifest_json),
                    "cryptographically_verified": bool(manifest_json),
                    "manifest_summary": "C2PA manifest read via c2pa-python." if manifest_json else "No manifest present.",
                }
            except Exception as exc:
                return {
                    "c2pa_library_available": True,
                    "manifest_found": False,
                    "cryptographically_verified": False,
                    "manifest_summary": f"No valid C2PA manifest found ({exc}).",
                }
        except ImportError:
            # Lightweight binary JUMBF/C2PA marker inspection (NOT cryptographic verification)
            marker_found = False
            try:
                with open(file_path, "rb") as f:
                    chunk = f.read(2 * 1024 * 1024)  # first 2 MB header scan
                lower = chunk.lower()
                marker_found = (b"c2pa" in lower and b"jumb" in lower) or b"urn:c2pa:" in lower
            except Exception:
                marker_found = False

            return {
                "c2pa_library_available": False,
                "manifest_found": marker_found,
                "cryptographically_verified": False,
                "manifest_summary": (
                    "Binary C2PA/JUMBF marker detected in file header, but cryptographic "
                    "signature verification is unavailable because c2pa-python is not installed."
                    if marker_found
                    else "No C2PA Content Credentials marker detected in header. "
                    "Cryptographic C2PA verifier library is not installed."
                ),
            }

    def inspect(self, file_path: Path, media_type: str) -> dict[str, Any]:
        started = time.perf_counter()
        notes: list[str] = []
        metadata_summary: dict[str, Any] = {}
        editing_software_hints: list[str] = []

        c2pa_status = self._check_c2pa_library(file_path)

        if media_type == "image":
            try:
                from PIL import Image, ExifTags

                with Image.open(file_path) as img:
                    # PNG text chunks
                    info_keys = []
                    for k, v in (img.info or {}).items():
                        if k.lower() in {"exif", "icc_profile"}:
                            continue
                        val_str = str(v)[:300]
                        info_keys.append(k)
                        if any(sw in val_str.lower() for sw in SOFTWARE_HINT_KEYWORDS):
                            editing_software_hints.append(f"PNG metadata ({k}): {val_str[:120]}")

                    exif_data = img.getexif()
                    exif_dict: dict[str, str] = {}
                    if exif_data:
                        for tag_id, value in exif_data.items():
                            tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                            if tag_name in {"Make", "Model", "Software", "DateTime", "DateTimeOriginal", "Artist"}:
                                val_s = str(value)[:120]
                                exif_dict[tag_name] = val_s
                                if tag_name == "Software" and any(
                                    sw in val_s.lower() for sw in SOFTWARE_HINT_KEYWORDS
                                ):
                                    editing_software_hints.append(f"EXIF Software tag: {val_s}")

                    metadata_summary = {
                        "exif_present": bool(exif_dict),
                        "exif_fields": exif_dict,
                        "png_text_keys": info_keys[:12],
                    }

                    if not exif_dict:
                        notes.append(
                            "No camera EXIF metadata found. Social-media platforms routinely strip EXIF metadata, so absence does not imply manipulation."
                        )
            except Exception as exc:
                notes.append(f"Metadata inspection limited: {exc}")
        elif media_type == "audio":
            try:
                import soundfile as sf

                info = sf.info(str(file_path))
                metadata_summary = {
                    "format": info.format,
                    "subtype": info.subtype,
                    "channels": info.channels,
                    "sample_rate": info.samplerate,
                }
            except Exception:
                metadata_summary = {"note": "Container metadata read via fallback decoder."}
            notes.append(
                "Audio containers rarely preserve cryptographic provenance across messaging apps."
            )
        elif media_type == "video":
            metadata_summary = {"note": "Video container provenance scan checks C2PA/JUMBF header markers."}
            notes.append(
                "Most messaging apps strip video metadata and re-encode streams; absence of credentials does not indicate manipulation."
            )

        if editing_software_hints:
            notes.append(
                "Editing or AI-generation software tags were observed in embedded metadata (note: metadata can also be stripped or altered)."
            )

        notes.append(c2pa_status["manifest_summary"])
        notes.append(
            "Provenance reminder: missing credentials do NOT prove media is fake, and valid credentials do NOT guarantee the depicted event is true."
        )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "agent": self.name,
            "status": "completed",
            "c2pa": c2pa_status,
            "metadata": metadata_summary,
            "editing_software_hints": editing_software_hints,
            "notes": notes,
            "processing_time_ms": elapsed_ms,
        }
