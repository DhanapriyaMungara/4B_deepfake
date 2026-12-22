# =========================================================
# SECUREX MEDIA FILE SECURITY & VALIDATION
# =========================================================
# Strict extension + magic-byte validation, SHA-256 hashing,
# randomized temporary filenames, and guaranteed cleanup.
# =========================================================

import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Tuple

from .config import (
    TMP_MEDIA_DIR,
    MAX_IMAGE_BYTES,
    MAX_AUDIO_BYTES,
    MAX_VIDEO_BYTES,
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_AUDIO_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
)


def sanitize_display_filename(filename: str) -> str:
    """Strip path components and unsafe characters for display/storage metadata."""
    name = Path(filename or "upload").name
    name = re.sub(r"[^\w.\- ()]", "_", name)
    return name[:200] or "upload"


def detect_magic_mime(header: bytes) -> str | None:
    """Inspect leading file magic bytes to verify actual file type."""
    if len(header) < 12:
        return None

    # Images
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"

    # Audio
    if header.startswith(b"RIFF") and header[8:12] == b"WAVE":
        return "audio/wav"
    if header.startswith(b"ID3") or (header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        return "audio/mpeg"

    # Video
    if header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand in (b"qt  ",):
            return "video/quicktime"
        return "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"  # Matroska / WebM container
    if header.startswith(b"RIFF") and header[8:12] == b"AVI ":
        return "video/x-msvideo"

    return None


def get_validation_rules(media_type: str) -> Tuple[set[str], int, set[str]]:
    if media_type == "image":
        return ALLOWED_IMAGE_EXTENSIONS, MAX_IMAGE_BYTES, {"image/jpeg", "image/png"}
    if media_type == "audio":
        return ALLOWED_AUDIO_EXTENSIONS, MAX_AUDIO_BYTES, {"audio/wav", "audio/mpeg"}
    if media_type == "video":
        return ALLOWED_VIDEO_EXTENSIONS, MAX_VIDEO_BYTES, {
            "video/mp4",
            "video/quicktime",
            "video/webm",
            "video/x-msvideo",
        }
    raise ValueError(f"Unsupported media type: {media_type}")


def save_validated_temp_file(
    raw_bytes: bytes,
    original_filename: str,
    media_type: str,
) -> dict:
    """
    Validate file size, extension, and actual magic bytes, then save
    under a randomized UUID filename in the isolated temp directory.

    Raises ValueError with a safe user-facing message on validation failure.
    """
    allowed_exts, max_bytes, allowed_mimes = get_validation_rules(media_type)
    display_name = sanitize_display_filename(original_filename)
    ext = Path(display_name).suffix.lower()

    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    if len(raw_bytes) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ValueError(f"File exceeds the maximum allowed size of {max_mb} MB.")

    if ext not in allowed_exts:
        raise ValueError(
            f"Unsupported file extension '{ext or 'none'}'. "
            f"Allowed for {media_type}: {', '.join(sorted(allowed_exts))}."
        )

    detected_mime = detect_magic_mime(raw_bytes[:32])
    if detected_mime is None or detected_mime not in allowed_mimes:
        raise ValueError(
            f"File content does not match a valid {media_type} format "
            f"(detected: {detected_mime or 'unknown'})."
        )

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    random_name = f"{media_type}_{uuid.uuid4().hex}{ext}"
    temp_path = (TMP_MEDIA_DIR / random_name).resolve()

    # Prevent path traversal even though name is generated internally
    if TMP_MEDIA_DIR.resolve() not in temp_path.parents:
        raise ValueError("Invalid temporary storage path.")

    temp_path.write_bytes(raw_bytes)

    return {
        "temp_path": temp_path,
        "display_filename": display_name,
        "extension": ext,
        "mime_type": detected_mime,
        "file_size_bytes": len(raw_bytes),
        "sha256": sha256_hash,
    }


def safe_delete_file(path: Path | str | None) -> bool:
    """Safely delete a temporary media file without raising errors."""
    if not path:
        return True
    try:
        p = Path(path).resolve()
        if p.exists() and TMP_MEDIA_DIR.resolve() in p.parents:
            os.remove(p)
        return not p.exists()
    except Exception:
        return False


def get_ffmpeg_executable() -> str | None:
    """Return system ffmpeg or bundled imageio-ffmpeg binary path if available."""
    import shutil

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    return None
