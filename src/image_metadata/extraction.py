"""Core metadata extraction, EXIF/GPS/IPTC/ICC decoding, and the collection pipeline."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image

from .constants import DEFAULT_IMAGE_EXTENSIONS, EXIF_CAPTURE_FIELDS, IPTC_TAG_MAP
from .discovery import iter_image_paths, find_related_files, normalize_extensions
from .grouping import mark_duplicate_groups, mark_similar_groups
from .hashing import compute_dhash, compute_sha256
from .privacy import build_integrity_report, build_privacy_audit, write_redacted_image
from .summary import build_aggregate_summary
from .utils import (
    first_non_empty,
    iso_timestamp,
    parse_exif_datetime,
    rational_to_float,
    to_jsonable,
)


# ---------------------------------------------------------------------------
# GPS helpers
# ---------------------------------------------------------------------------

def dms_to_decimal(dms: Any, ref: Any) -> float | None:
    """Convert EXIF degrees-minutes-seconds with a hemisphere reference to
    a signed decimal coordinate.
    """
    if not isinstance(dms, (list, tuple)) or len(dms) != 3:
        return None

    deg = rational_to_float(dms[0])
    minute = rational_to_float(dms[1])
    second = rational_to_float(dms[2])
    if deg is None or minute is None or second is None:
        return None

    decimal = deg + (minute / 60.0) + (second / 3600.0)

    ref_normalized = ref.decode(errors="ignore") if isinstance(ref, bytes) else str(ref)
    if ref_normalized.upper() in {"S", "W"}:
        decimal = -decimal

    return round(decimal, 8)


# ---------------------------------------------------------------------------
# EXIF / GPS
# ---------------------------------------------------------------------------

def decode_exif(image: Image.Image) -> tuple[dict[str, Any], dict[str, Any]]:
    """Extract the full EXIF and GPS payloads from an opened PIL ``Image``.

    Returns ``(exif_payload, gps_payload)`` as JSON-safe dicts.
    """
    exif_payload: dict[str, Any] = {}
    gps_payload: dict[str, Any] = {}

    raw_exif = image.getexif()
    if not raw_exif:
        return exif_payload, gps_payload

    for tag_id, value in raw_exif.items():
        tag_name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
        if tag_name == "GPSInfo":
            continue
        exif_payload[tag_name] = to_jsonable(value)

    exif_ifd_tag_id = int(getattr(getattr(ExifTags, "IFD", object()), "Exif", 34665))
    exif_ifd_raw = raw_exif.get_ifd(exif_ifd_tag_id)
    if exif_ifd_raw:
        for tag_id, value in exif_ifd_raw.items():
            tag_name = ExifTags.TAGS.get(tag_id, f"Exif_{tag_id}")
            exif_payload.setdefault(tag_name, to_jsonable(value))

    gps_tag_id = int(getattr(getattr(ExifTags, "IFD", object()), "GPSInfo", 34853))
    gps_raw = raw_exif.get_ifd(gps_tag_id)
    if not gps_raw:
        return exif_payload, gps_payload

    for gps_id, gps_value in gps_raw.items():
        gps_name = ExifTags.GPSTAGS.get(gps_id, f"GPS_{gps_id}")
        gps_payload[gps_name] = to_jsonable(gps_value)

    latitude = dms_to_decimal(gps_raw.get(2), gps_raw.get(1))
    longitude = dms_to_decimal(gps_raw.get(4), gps_raw.get(3))
    if latitude is not None and longitude is not None:
        gps_payload["DecimalCoordinates"] = {
            "latitude": latitude,
            "longitude": longitude,
        }

    return exif_payload, gps_payload


# ---------------------------------------------------------------------------
# IPTC
# ---------------------------------------------------------------------------

def decode_iptc(image: Image.Image) -> dict[str, Any]:
    """Extract IPTC/IIM metadata using Pillow's built-in ``IptcImagePlugin``.

    Returns a dict with human-readable field names (e.g. ``keywords``,
    ``caption``, ``copyright_notice``).
    """
    try:
        from PIL import IptcImagePlugin

        raw = IptcImagePlugin.getiptcinfo(image)
    except Exception:
        return {}

    if not raw:
        return {}

    iptc_data: dict[str, Any] = {}
    for tag_key, tag_value in raw.items():
        field_name = IPTC_TAG_MAP.get(tag_key)
        if field_name is None:
            field_name = f"iptc_{tag_key[0]}_{tag_key[1]}"

        if isinstance(tag_value, list):
            decoded = []
            for item in tag_value:
                decoded.append(item.decode(errors="replace") if isinstance(item, bytes) else str(item))
            iptc_data[field_name] = decoded
        elif isinstance(tag_value, bytes):
            iptc_data[field_name] = tag_value.decode(errors="replace")
        else:
            iptc_data[field_name] = tag_value

    return iptc_data


# ---------------------------------------------------------------------------
# ICC profile
# ---------------------------------------------------------------------------

def extract_icc_profile(image: Image.Image) -> dict[str, Any] | None:
    """Extract ICC colour-profile information from the image.

    Returns a dict with ``description``, ``color_space``, and ``size_bytes``,
    or ``None`` when no profile is embedded.
    """
    icc_bytes = image.info.get("icc_profile")
    if not icc_bytes:
        return None

    result: dict[str, Any] = {"size_bytes": len(icc_bytes)}

    try:
        from PIL import ImageCms

        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
        desc = ImageCms.getProfileDescription(profile)
        if desc:
            result["description"] = desc.strip()
        color_space = profile.profile.xcolor_space
        if color_space:
            result["color_space"] = color_space.strip()
    except Exception:
        pass

    return result


# ---------------------------------------------------------------------------
# Thumbnail info
# ---------------------------------------------------------------------------

def extract_thumbnail_info(image: Image.Image) -> dict[str, Any] | None:
    """Report whether an EXIF thumbnail is embedded and its approximate size.

    Does *not* extract the thumbnail pixels — only metadata about its presence.
    """
    try:
        raw_exif = image.getexif()
        if not raw_exif:
            return None

        # IFD1 holds the thumbnail in JPEG files
        ifd1 = raw_exif.get_ifd(1)
        if not ifd1:
            return None

        thumb_offset = ifd1.get(0x0201)  # JPEGInterchangeFormat
        thumb_length = ifd1.get(0x0202)  # JPEGInterchangeFormatLength
        if thumb_offset is None or thumb_length is None:
            return None

        info: dict[str, Any] = {
            "has_thumbnail": True,
            "thumbnail_size_bytes": int(thumb_length),
        }

        thumb_width = ifd1.get(0x0100)  # ImageWidth
        thumb_height = ifd1.get(0x0101)  # ImageLength
        if thumb_width is not None and thumb_height is not None:
            info["thumbnail_width"] = int(thumb_width)
            info["thumbnail_height"] = int(thumb_height)

        return info
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Camera summary
# ---------------------------------------------------------------------------

def build_camera_summary(
    exif_data: dict[str, Any], gps_data: dict[str, Any], image_data: dict[str, Any]
) -> dict[str, Any]:
    """Build a concise camera-oriented summary from decoded EXIF/GPS data."""
    make = first_non_empty(exif_data, ("Make",))
    model = first_non_empty(exif_data, ("Model",))
    lens_model = first_non_empty(exif_data, ("LensModel",))
    lens_make = first_non_empty(exif_data, ("LensMake",))

    camera_label = " ".join(
        part.strip()
        for part in (str(make or "").strip(), str(model or "").strip())
        if part and str(part).strip()
    )
    if not camera_label:
        camera_label = None

    captured_raw = first_non_empty(exif_data, EXIF_CAPTURE_FIELDS)
    captured_at = parse_exif_datetime(captured_raw)

    iso_value = first_non_empty(exif_data, ("PhotographicSensitivity", "ISOSpeedRatings"))
    focal_length_mm = rational_to_float(exif_data.get("FocalLength"))
    aperture = rational_to_float(exif_data.get("FNumber"))
    exposure_seconds = rational_to_float(exif_data.get("ExposureTime"))

    coordinates = gps_data.get("DecimalCoordinates", {})
    latitude = coordinates.get("latitude") if isinstance(coordinates, dict) else None
    longitude = coordinates.get("longitude") if isinstance(coordinates, dict) else None

    megapixels = image_data.get("megapixels")
    return {
        "make": make,
        "model": model,
        "camera_label": camera_label,
        "lens_model": lens_model,
        "lens_make": lens_make,
        "captured_at": captured_at,
        "iso": iso_value,
        "focal_length_mm": round(focal_length_mm, 4) if focal_length_mm is not None else None,
        "aperture_f_number": round(aperture, 4) if aperture is not None else None,
        "exposure_time_seconds": (
            round(exposure_seconds, 8) if exposure_seconds is not None else None
        ),
        "exposure_time_raw": exif_data.get("ExposureTime"),
        "flash": exif_data.get("Flash"),
        "orientation": exif_data.get("Orientation"),
        "latitude": latitude,
        "longitude": longitude,
        "has_gps": latitude is not None and longitude is not None,
        "megapixels": megapixels,
    }


# ---------------------------------------------------------------------------
# Per-image extraction
# ---------------------------------------------------------------------------

def extract_image_metadata(
    path: Path,
    include_hash: bool,
    camera_only: bool = False,
    include_perceptual_hash: bool = False,
    include_related_files: bool = False,
    include_privacy_audit: bool = False,
    include_integrity: bool = False,
) -> dict[str, Any]:
    """Extract all metadata from a single image file.

    Returns a flat dict suitable for JSON serialisation containing file info,
    image properties, camera summary, and optional EXIF/GPS/IPTC/ICC payloads.
    """
    stat = path.stat()

    file_data: dict[str, Any] = {
        "created_at": iso_timestamp(stat.st_ctime),
        "modified_at": iso_timestamp(stat.st_mtime),
    }

    result: dict[str, Any] = {
        "path": str(path.resolve()),
        "filename": path.name,
        "file_size_bytes": stat.st_size,
        **file_data,
    }

    if include_hash:
        result["sha256"] = compute_sha256(path)

    with Image.open(path) as image:
        image_data: dict[str, Any] = {
            "format": image.format,
            "mime_type": Image.MIME.get(image.format) if image.format else None,
            "width": image.width,
            "height": image.height,
            "megapixels": round((image.width * image.height) / 1_000_000, 4),
            "mode": image.mode,
            "is_animated": bool(getattr(image, "is_animated", False)),
            "frame_count": int(getattr(image, "n_frames", 1)),
        }

        exif_data, gps_data = decode_exif(image)
        iptc_data = decode_iptc(image)
        icc_data = extract_icc_profile(image)
        thumbnail_info = extract_thumbnail_info(image)
        info_data = {key: to_jsonable(val) for key, val in image.info.items()}
        perceptual_hash = compute_dhash(image) if include_perceptual_hash else None

    camera_summary = build_camera_summary(exif_data, gps_data, image_data)

    result["image"] = image_data
    result["camera_summary"] = camera_summary

    if icc_data:
        result["icc_profile"] = icc_data
    if thumbnail_info:
        result["thumbnail"] = thumbnail_info
    if perceptual_hash:
        result["perceptual_hash_dhash"] = perceptual_hash
    if include_related_files:
        result["related_files"] = find_related_files(path)
    if include_privacy_audit:
        result["privacy_audit"] = build_privacy_audit(exif_data, camera_summary)
    if include_integrity:
        result["integrity"] = build_integrity_report(
            exif_data, camera_summary, image_data, file_data
        )
    if not camera_only:
        if iptc_data:
            result["iptc"] = iptc_data
        if info_data:
            result["image_info"] = info_data
        if exif_data:
            result["exif"] = exif_data
        if gps_data:
            result["gps"] = gps_data

    return result


# ---------------------------------------------------------------------------
# Collection pipeline (orchestrator)
# ---------------------------------------------------------------------------

def collect_metadata(
    inputs: list[str],
    recursive: bool,
    include_hash: bool,
    camera_only: bool,
    include_summary: bool,
    detect_duplicates: bool,
    include_perceptual_hash: bool = False,
    detect_similar: bool = False,
    similarity_threshold: int = 8,
    include_related_files: bool = False,
    include_privacy_audit: bool = False,
    include_integrity: bool = False,
    redact_dir: str | None = None,
    allowed_extensions: set[str] | None = None,
) -> tuple[dict[str, Any], int]:
    """Run the full extraction pipeline over *inputs* and return ``(output_dict, exit_code)``."""
    extensions = allowed_extensions or set(DEFAULT_IMAGE_EXTENSIONS)
    effective_hash = include_hash or detect_duplicates
    effective_perceptual_hash = include_perceptual_hash or detect_similar

    output: dict[str, Any] = {
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "options": {
            "recursive": recursive,
            "hash": effective_hash,
            "perceptual_hash": effective_perceptual_hash,
            "camera_only": camera_only,
            "detect_duplicates": detect_duplicates,
            "detect_similar": detect_similar,
            "similarity_threshold": similarity_threshold,
            "related_files": include_related_files,
            "privacy_audit": include_privacy_audit,
            "integrity_check": include_integrity,
            "redact_dir": redact_dir,
            "extensions": sorted(extensions),
        },
        "results": [],
    }

    exit_code = 0
    valid_inputs: list[str] = []
    for raw_input in inputs:
        candidate = Path(raw_input).expanduser()
        if candidate.exists():
            valid_inputs.append(str(candidate))
            continue
        exit_code = 1
        output["results"].append(
            {
                "path": str(candidate),
                "error": f"Path not found: {candidate}",
            }
        )

    for image_path in iter_image_paths(
        valid_inputs, recursive=recursive, allowed_extensions=extensions
    ):
        try:
            metadata = extract_image_metadata(
                image_path,
                include_hash=effective_hash,
                camera_only=camera_only,
                include_perceptual_hash=effective_perceptual_hash,
                include_related_files=include_related_files,
                include_privacy_audit=include_privacy_audit,
                include_integrity=include_integrity,
            )
            if redact_dir:
                try:
                    redacted_path = write_redacted_image(image_path, Path(redact_dir).expanduser())
                    metadata["redacted_output"] = str(redacted_path.resolve())
                except Exception as redact_exc:
                    metadata["redaction_error"] = str(redact_exc)
                    exit_code = 1
            output["results"].append(metadata)
        except Exception as exc:
            exit_code = 1
            output["results"].append(
                {
                    "path": str(image_path),
                    "error": str(exc),
                }
            )

    duplicate_groups: list[dict[str, Any]] = []
    if detect_duplicates:
        duplicate_groups = mark_duplicate_groups(output["results"])

    similar_groups: list[dict[str, Any]] = []
    if detect_similar:
        similar_groups = mark_similar_groups(output["results"], similarity_threshold)

    if include_summary or detect_duplicates or detect_similar:
        output["summary"] = build_aggregate_summary(
            output["results"], duplicate_groups, similar_groups
        )

    return output, exit_code
