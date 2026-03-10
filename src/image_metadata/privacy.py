"""Privacy auditing, metadata integrity checks, and image redaction."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from .constants import SENSITIVE_EXIF_TAGS


def build_privacy_audit(
    exif_data: dict[str, Any], camera_summary: dict[str, Any]
) -> dict[str, Any]:
    """Assess privacy risk based on GPS, sensitive EXIF tags, and timestamps.

    Returns a dict with ``risk_level`` (low / medium / high), ``risk_score``,
    human-readable ``flags``, and the offending ``sensitive_exif_tags``.
    """
    flags: list[str] = []
    sensitive_tags: dict[str, Any] = {}

    if camera_summary.get("has_gps"):
        flags.append("Contains GPS coordinates")

    for tag_name in SENSITIVE_EXIF_TAGS:
        tag_value = exif_data.get(tag_name)
        if tag_value in (None, "", []):
            continue
        sensitive_tags[tag_name] = tag_value

    if sensitive_tags:
        flags.append("Contains personally identifying EXIF tags")

    if camera_summary.get("captured_at"):
        flags.append("Contains capture timestamp")

    score = len(flags)
    if camera_summary.get("has_gps"):
        score += 2

    risk_level = "low"
    if score >= 4:
        risk_level = "high"
    elif score >= 2:
        risk_level = "medium"

    return {
        "risk_level": risk_level,
        "risk_score": score,
        "flags": flags,
        "sensitive_exif_tags": sensitive_tags,
    }


def build_integrity_report(
    exif_data: dict[str, Any],
    camera_summary: dict[str, Any],
    image_data: dict[str, Any],
    file_data: dict[str, Any],
) -> dict[str, Any]:
    """Cross-check metadata fields for internal consistency.

    Flags anomalies such as mismatched dimensions, suspicious software tags,
    or date ordering issues that may indicate tampering or re-encoding.
    """
    anomalies: list[dict[str, str]] = []

    # Check EXIF dimensions vs actual pixel dimensions
    exif_width = exif_data.get("ExifImageWidth") or exif_data.get("ImageWidth")
    exif_height = exif_data.get("ExifImageHeight") or exif_data.get("ImageLength")
    if exif_width is not None and exif_height is not None:
        try:
            ew, eh = int(exif_width), int(exif_height)
            aw, ah = image_data.get("width", 0), image_data.get("height", 0)
            if ew > 0 and eh > 0 and (ew != aw or eh != ah):
                anomalies.append({
                    "check": "dimension_mismatch",
                    "detail": f"EXIF says {ew}x{eh} but actual pixels are {aw}x{ah}",
                })
        except (TypeError, ValueError):
            pass

    # Check if capture date is after file modification date
    captured_at = camera_summary.get("captured_at")
    modified_at = file_data.get("modified_at")
    if captured_at and modified_at:
        try:
            from datetime import datetime

            cap = datetime.fromisoformat(captured_at)
            mod = datetime.fromisoformat(modified_at)
            if cap > mod:
                anomalies.append({
                    "check": "date_order",
                    "detail": "Capture date is after file modification date",
                })
        except (ValueError, TypeError):
            pass

    # Check for editing software tags without matching original camera
    software = exif_data.get("Software")
    make = camera_summary.get("make")
    editing_indicators = [
        "photoshop", "gimp", "lightroom", "capture one", "darktable",
        "affinity", "paint", "snapseed", "vsco",
    ]
    if software and isinstance(software, str):
        sw_lower = software.lower()
        for indicator in editing_indicators:
            if indicator in sw_lower:
                anomalies.append({
                    "check": "editing_software_detected",
                    "detail": f"Software tag contains '{software}'",
                })
                break

    # Check if Make/Model is present but no capture date exists
    if make and not captured_at:
        anomalies.append({
            "check": "missing_capture_date",
            "detail": "Camera make/model present but no capture timestamp found",
        })

    return {
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
        "verdict": "clean" if not anomalies else "review",
    }


def build_redacted_target_path(redact_dir: Path, source_path: Path) -> Path:
    """Generate a unique output filename inside *redact_dir* for a redacted copy."""
    target = redact_dir / source_path.name
    if not target.exists():
        return target

    suffix = source_path.suffix
    stem = source_path.stem
    for index in range(1, 10000):
        candidate = redact_dir / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError("Unable to generate a unique redacted output filename.")


def write_redacted_image(source_path: Path, redact_dir: Path) -> Path:
    """Write a metadata-stripped copy of the image, preserving pixel content,
    ICC profile, and DPI.

    Raises ``ValueError`` for animated images.
    """
    redact_dir.mkdir(parents=True, exist_ok=True)
    target_path = build_redacted_target_path(redact_dir, source_path)

    with Image.open(source_path) as image:
        if bool(getattr(image, "is_animated", False)) and int(
            getattr(image, "n_frames", 1)
        ) > 1:
            raise ValueError("Animated images are not supported for redaction.")

        format_name = image.format or source_path.suffix.replace(".", "").upper()
        save_kwargs: dict[str, Any] = {}

        icc_profile = image.info.get("icc_profile")
        if icc_profile:
            save_kwargs["icc_profile"] = icc_profile

        dpi = image.info.get("dpi")
        if isinstance(dpi, tuple) and len(dpi) == 2:
            save_kwargs["dpi"] = dpi

        if format_name == "JPEG":
            save_kwargs["quality"] = 95
            save_kwargs["optimize"] = True

        image_to_save = image.copy()
        image_to_save.save(target_path, format=format_name, **save_kwargs)

    return target_path
