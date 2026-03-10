#!/usr/bin/env python3
"""Extract file and embedded metadata from image files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from PIL import ExifTags, Image, ImageOps
from PIL.TiffImagePlugin import IFDRational

DEFAULT_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
    ".bmp",
    ".gif",
    ".heic",
    ".heif",
    ".avif",
}

EXIF_CAPTURE_FIELDS = (
    "DateTimeOriginal",
    "DateTimeDigitized",
    "DateTime",
    "CreateDate",
)

SENSITIVE_EXIF_TAGS = (
    "Artist",
    "Copyright",
    "ImageDescription",
    "OwnerName",
    "CameraOwnerName",
    "UserComment",
    "SerialNumber",
    "BodySerialNumber",
    "LensSerialNumber",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract metadata from one or more image files."
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        help="Image file path(s), directory path(s), or a mix of both.",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Recursively scan directories for image files.",
    )
    parser.add_argument(
        "--hash",
        action="store_true",
        help="Include SHA-256 hash for each image file.",
    )
    parser.add_argument(
        "--camera-only",
        action="store_true",
        help="Emit focused camera summary fields and omit raw EXIF/GPS payloads.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Include aggregate statistics across the processed image set.",
    )
    parser.add_argument(
        "--detect-duplicates",
        action="store_true",
        help="Group files with matching SHA-256 hashes.",
    )
    parser.add_argument(
        "--p-hash",
        action="store_true",
        help="Include perceptual hash (dHash) for each image.",
    )
    parser.add_argument(
        "--detect-similar",
        action="store_true",
        help="Group perceptually similar images using dHash hamming distance.",
    )
    parser.add_argument(
        "--similarity-threshold",
        type=int,
        default=8,
        help="Max dHash hamming distance to treat images as similar. Default: 8",
    )
    parser.add_argument(
        "--related-files",
        action="store_true",
        help="Discover related files and sidecars in the same folder.",
    )
    parser.add_argument(
        "--privacy-audit",
        action="store_true",
        help="Include a privacy-focused audit of potentially sensitive metadata.",
    )
    parser.add_argument(
        "--redact-dir",
        help="Write metadata-stripped copies into this directory (preserves pixel content).",
    )
    parser.add_argument(
        "--geojson-output",
        help="Optional GeoJSON output path for files with GPS coordinates.",
    )
    parser.add_argument(
        "--ext",
        nargs="+",
        help="Optional extension filter, for example: --ext jpg png webp",
    )
    parser.add_argument(
        "--format",
        choices=("json", "csv", "both"),
        default="json",
        dest="output_format",
        help="Output format. Default: json",
    )
    parser.add_argument(
        "-o",
        "--output",
        help=(
            "Output path. For JSON this writes JSON. For CSV-only runs this writes CSV. "
            "For --format both, this writes JSON and CSV path is auto-derived unless --csv-output is set."
        ),
    )
    parser.add_argument(
        "--csv-output",
        help="Optional CSV output path when --format is csv or both.",
    )
    return parser.parse_args()


def normalize_extensions(raw_extensions: list[str] | None) -> set[str]:
    if not raw_extensions:
        return set(DEFAULT_IMAGE_EXTENSIONS)

    normalized: set[str] = set()
    for item in raw_extensions:
        extension = item.strip().lower()
        if not extension:
            continue
        if not extension.startswith("."):
            extension = f".{extension}"
        normalized.add(extension)

    return normalized or set(DEFAULT_IMAGE_EXTENSIONS)


def iso_timestamp(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).astimezone().isoformat()


def parse_exif_datetime(value: Any) -> str | None:
    if value is None:
        return None

    if isinstance(value, bytes):
        text = value.decode(errors="ignore")
    else:
        text = str(value)
    text = text.replace("\x00", "").strip()
    if not text:
        return None

    for fmt in (
        "%Y:%m:%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y:%m:%d %H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S%z",
    ):
        try:
            return datetime.strptime(text, fmt).isoformat()
        except ValueError:
            continue

    return text


def rational_to_float(value: Any) -> float | None:
    try:
        if isinstance(value, IFDRational):
            return float(value)
        if isinstance(value, tuple) and len(value) == 2:
            numerator, denominator = value
            denominator_float = float(denominator)
            if denominator_float == 0:
                return None
            return float(numerator) / denominator_float
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def to_jsonable(value: Any) -> Any:
    if isinstance(value, IFDRational):
        as_float = rational_to_float(value)
        return as_float if as_float is not None else str(value)

    if isinstance(value, bytes):
        return {
            "type": "bytes",
            "length": len(value),
            "preview_hex": value[:24].hex(),
        }

    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_dhash(image: Image.Image, hash_size: int = 16) -> str:
    grayscale = ImageOps.grayscale(image)
    resized = grayscale.resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.tobytes())

    bits: list[int] = []
    row_width = hash_size + 1
    for row in range(hash_size):
        offset = row * row_width
        for column in range(hash_size):
            left = pixels[offset + column]
            right = pixels[offset + column + 1]
            bits.append(1 if left > right else 0)

    bit_string = "".join(str(bit) for bit in bits)
    return f"{int(bit_string, 2):0{hash_size * hash_size // 4}x}"


def hamming_distance(hash_a: str, hash_b: str) -> int:
    return (int(hash_a, 16) ^ int(hash_b, 16)).bit_count()


def dms_to_decimal(dms: Any, ref: Any) -> float | None:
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


def decode_exif(image: Image.Image) -> tuple[dict[str, Any], dict[str, Any]]:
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

    latitude = dms_to_decimal(
        gps_raw.get(2),  # GPSLatitude
        gps_raw.get(1),  # GPSLatitudeRef
    )
    longitude = dms_to_decimal(
        gps_raw.get(4),  # GPSLongitude
        gps_raw.get(3),  # GPSLongitudeRef
    )
    if latitude is not None and longitude is not None:
        gps_payload["DecimalCoordinates"] = {
            "latitude": latitude,
            "longitude": longitude,
        }

    return exif_payload, gps_payload


def first_non_empty(mapping: dict[str, Any], keys: Iterable[str]) -> Any:
    for key in keys:
        value = mapping.get(key)
        if value not in (None, ""):
            return value
    return None


def build_camera_summary(
    exif_data: dict[str, Any], gps_data: dict[str, Any], image_data: dict[str, Any]
) -> dict[str, Any]:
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


def find_related_files(path: Path) -> list[str]:
    related: list[str] = []
    stem_lower = path.stem.lower()
    name_lower = path.name.lower()

    try:
        for candidate in path.parent.iterdir():
            if not candidate.is_file():
                continue
            if candidate.resolve() == path.resolve():
                continue

            candidate_name = candidate.name.lower()
            if candidate.stem.lower() == stem_lower or candidate_name.startswith(
                f"{name_lower}."
            ):
                related.append(str(candidate.resolve()))
    except OSError:
        return []

    return sorted(related)


def build_privacy_audit(
    exif_data: dict[str, Any], camera_summary: dict[str, Any]
) -> dict[str, Any]:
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


def build_redacted_target_path(redact_dir: Path, source_path: Path) -> Path:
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


def extract_image_metadata(
    path: Path,
    include_hash: bool,
    camera_only: bool = False,
    include_perceptual_hash: bool = False,
    include_related_files: bool = False,
    include_privacy_audit: bool = False,
) -> dict[str, Any]:
    stat = path.stat()

    result: dict[str, Any] = {
        "path": str(path.resolve()),
        "filename": path.name,
        "file_size_bytes": stat.st_size,
        "created_at": iso_timestamp(stat.st_ctime),
        "modified_at": iso_timestamp(stat.st_mtime),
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
        info_data = {key: to_jsonable(val) for key, val in image.info.items()}
        perceptual_hash = compute_dhash(image) if include_perceptual_hash else None

    camera_summary = build_camera_summary(exif_data, gps_data, image_data)

    result["image"] = image_data
    result["camera_summary"] = camera_summary
    if perceptual_hash:
        result["perceptual_hash_dhash"] = perceptual_hash
    if include_related_files:
        result["related_files"] = find_related_files(path)
    if include_privacy_audit:
        result["privacy_audit"] = build_privacy_audit(exif_data, camera_summary)
    if not camera_only:
        if info_data:
            result["image_info"] = info_data
        if exif_data:
            result["exif"] = exif_data
        if gps_data:
            result["gps"] = gps_data

    return result


def iter_image_paths(
    inputs: list[str], recursive: bool, allowed_extensions: set[str]
) -> Iterable[Path]:
    seen: set[Path] = set()

    for raw_input in inputs:
        input_path = Path(raw_input).expanduser()
        if not input_path.exists():
            raise FileNotFoundError(f"Path not found: {input_path}")

        if input_path.is_file():
            resolved = input_path.resolve()
            if allowed_extensions and resolved.suffix.lower() not in allowed_extensions:
                continue
            if resolved not in seen:
                seen.add(resolved)
                yield resolved
            continue

        iterator = input_path.rglob("*") if recursive else input_path.glob("*")
        for candidate in iterator:
            if not candidate.is_file():
                continue
            if allowed_extensions and candidate.suffix.lower() not in allowed_extensions:
                continue
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            yield resolved


def mark_duplicate_groups(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hash_map: dict[str, list[int]] = {}
    for index, record in enumerate(results):
        file_hash = record.get("sha256")
        if not file_hash or record.get("error"):
            continue
        hash_map.setdefault(str(file_hash), []).append(index)

    groups: list[dict[str, Any]] = []
    group_number = 1
    for file_hash, indexes in hash_map.items():
        if len(indexes) < 2:
            continue
        group_id = f"DUP-{group_number:03d}"
        paths = []
        for index in indexes:
            results[index]["duplicate_group_id"] = group_id
            results[index]["duplicate_group_size"] = len(indexes)
            paths.append(results[index].get("path"))

        groups.append(
            {
                "group_id": group_id,
                "sha256": file_hash,
                "count": len(indexes),
                "paths": paths,
            }
        )
        group_number += 1

    return groups


def mark_similar_groups(
    results: list[dict[str, Any]], similarity_threshold: int
) -> list[dict[str, Any]]:
    indexed_hashes: list[tuple[int, str]] = []
    for index, record in enumerate(results):
        record_hash = record.get("perceptual_hash_dhash")
        if not record_hash or record.get("error"):
            continue
        indexed_hashes.append((index, str(record_hash)))

    if len(indexed_hashes) < 2:
        return []

    parent = list(range(len(indexed_hashes)))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    distances: dict[tuple[int, int], int] = {}
    for left in range(len(indexed_hashes)):
        _, left_hash = indexed_hashes[left]
        for right in range(left + 1, len(indexed_hashes)):
            _, right_hash = indexed_hashes[right]
            distance = hamming_distance(left_hash, right_hash)
            distances[(left, right)] = distance
            if distance <= similarity_threshold:
                union(left, right)

    grouped: dict[int, list[int]] = {}
    for node in range(len(indexed_hashes)):
        grouped.setdefault(find(node), []).append(node)

    similar_groups: list[dict[str, Any]] = []
    group_number = 1
    for nodes in grouped.values():
        if len(nodes) < 2:
            continue

        group_id = f"SIM-{group_number:03d}"
        real_indexes = [indexed_hashes[node][0] for node in nodes]

        min_distance: int | None = None
        max_distance: int | None = None
        for left_position in range(len(nodes)):
            for right_position in range(left_position + 1, len(nodes)):
                left = nodes[left_position]
                right = nodes[right_position]
                key = (left, right) if left < right else (right, left)
                distance = distances.get(key)
                if distance is None:
                    continue
                min_distance = distance if min_distance is None else min(min_distance, distance)
                max_distance = distance if max_distance is None else max(max_distance, distance)

        paths: list[str] = []
        for index in real_indexes:
            results[index]["similar_group_id"] = group_id
            results[index]["similar_group_size"] = len(real_indexes)
            paths.append(str(results[index].get("path", "")))

        similar_groups.append(
            {
                "group_id": group_id,
                "count": len(real_indexes),
                "paths": paths,
                "min_hamming_distance": min_distance,
                "max_hamming_distance": max_distance,
            }
        )
        group_number += 1

    return similar_groups


def counter_to_items(counter: Counter[str]) -> list[dict[str, Any]]:
    output = []
    for key, value in counter.most_common():
        output.append({"name": key, "count": value})
    return output


def build_aggregate_summary(
    results: list[dict[str, Any]],
    duplicate_groups: list[dict[str, Any]],
    similar_groups: list[dict[str, Any]],
) -> dict[str, Any]:
    successful = [item for item in results if not item.get("error")]
    failed = [item for item in results if item.get("error")]

    image_format_counter: Counter[str] = Counter()
    camera_counter: Counter[str] = Counter()
    capture_dates: list[datetime] = []
    megapixels: list[float] = []

    total_size = 0
    gps_count = 0
    privacy_risk_counter: Counter[str] = Counter()
    redacted_success_count = 0
    redacted_failure_count = 0
    files_with_related = 0
    for item in successful:
        total_size += int(item.get("file_size_bytes", 0))

        image_payload = item.get("image", {})
        image_format = image_payload.get("format") or "Unknown"
        image_format_counter[str(image_format)] += 1

        camera_payload = item.get("camera_summary", {})
        camera_label = camera_payload.get("camera_label")
        if camera_label:
            camera_counter[str(camera_label)] += 1

        if camera_payload.get("has_gps"):
            gps_count += 1

        if item.get("redacted_output"):
            redacted_success_count += 1
        if item.get("redaction_error"):
            redacted_failure_count += 1
        if item.get("related_files"):
            files_with_related += 1

        privacy_payload = item.get("privacy_audit", {})
        risk_level = privacy_payload.get("risk_level")
        if risk_level:
            privacy_risk_counter[str(risk_level)] += 1

        captured_at = camera_payload.get("captured_at")
        if isinstance(captured_at, str):
            try:
                capture_dates.append(datetime.fromisoformat(captured_at))
            except ValueError:
                pass

        megapixel_value = image_payload.get("megapixels")
        if isinstance(megapixel_value, (int, float)):
            megapixels.append(float(megapixel_value))

    summary: dict[str, Any] = {
        "total_files": len(results),
        "successful_files": len(successful),
        "failed_files": len(failed),
        "total_file_size_bytes": total_size,
        "average_file_size_bytes": (round(total_size / len(successful), 2) if successful else 0),
        "formats": counter_to_items(image_format_counter),
        "top_cameras": counter_to_items(camera_counter),
        "files_with_gps": gps_count,
        "average_megapixels": (
            round(sum(megapixels) / len(megapixels), 4) if megapixels else None
        ),
        "capture_date_range": {
            "earliest": min(capture_dates).isoformat() if capture_dates else None,
            "latest": max(capture_dates).isoformat() if capture_dates else None,
        },
        "duplicate_groups": duplicate_groups,
        "duplicate_file_count": sum(group["count"] for group in duplicate_groups),
        "similar_groups": similar_groups,
        "similar_file_count": sum(group["count"] for group in similar_groups),
        "privacy_risk_levels": counter_to_items(privacy_risk_counter),
        "files_with_related": files_with_related,
        "redaction": {
            "redacted_files": redacted_success_count,
            "redaction_failures": redacted_failure_count,
        },
    }
    return summary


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
    redact_dir: str | None = None,
    allowed_extensions: set[str] | None = None,
) -> tuple[dict[str, Any], int]:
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


def flatten_dict(payload: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in payload.items():
        normalized_key = str(key)
        dotted_key = f"{prefix}.{normalized_key}" if prefix else normalized_key

        if isinstance(value, dict):
            flat.update(flatten_dict(value, dotted_key))
        elif isinstance(value, list):
            flat[dotted_key] = json.dumps(value, ensure_ascii=True)
        else:
            flat[dotted_key] = value
    return flat


def build_csv_rows(results: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, Any]]]:
    fieldnames: list[str] = []
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []

    for result in results:
        flat_row = flatten_dict(result)
        rows.append(flat_row)
        for key in flat_row:
            if key in seen:
                continue
            seen.add(key)
            fieldnames.append(key)

    return fieldnames, rows


def render_json(output: dict[str, Any]) -> str:
    return json.dumps(output, indent=2, ensure_ascii=True) + "\n"


def render_csv(results: list[dict[str, Any]]) -> str:
    fieldnames, rows = build_csv_rows(results)
    buffer = io.StringIO()

    if not fieldnames:
        return ""

    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def render_geojson(results: list[dict[str, Any]]) -> str:
    features: list[dict[str, Any]] = []
    for item in results:
        if item.get("error"):
            continue

        camera_summary = item.get("camera_summary", {})
        latitude = camera_summary.get("latitude")
        longitude = camera_summary.get("longitude")
        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            continue

        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [longitude, latitude],
                },
                "properties": {
                    "path": item.get("path"),
                    "filename": item.get("filename"),
                    "captured_at": camera_summary.get("captured_at"),
                    "camera": camera_summary.get("camera_label"),
                },
            }
        )

    return (
        json.dumps(
            {
                "type": "FeatureCollection",
                "feature_count": len(features),
                "features": features,
            },
            indent=2,
            ensure_ascii=True,
        )
        + "\n"
    )


def write_text(path: str | Path, content: str) -> Path:
    output_path = Path(path).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8", newline="")
    return output_path


def derive_csv_path(json_path: str | None, explicit_csv_path: str | None) -> str | None:
    if explicit_csv_path:
        return explicit_csv_path
    if json_path:
        return str(Path(json_path).with_suffix(".csv"))
    return "image_metadata_export.csv"


def main() -> int:
    args = parse_args()
    if args.similarity_threshold < 0:
        raise SystemExit("--similarity-threshold must be >= 0")
    extensions = normalize_extensions(args.ext)

    output, exit_code = collect_metadata(
        inputs=args.inputs,
        recursive=args.recursive,
        include_hash=args.hash,
        camera_only=args.camera_only,
        include_summary=args.summary,
        detect_duplicates=args.detect_duplicates,
        include_perceptual_hash=args.p_hash,
        detect_similar=args.detect_similar,
        similarity_threshold=args.similarity_threshold,
        include_related_files=args.related_files,
        include_privacy_audit=args.privacy_audit,
        redact_dir=args.redact_dir,
        allowed_extensions=extensions,
    )

    if args.output_format in {"json", "both"}:
        json_content = render_json(output)
        if args.output:
            write_text(args.output, json_content)
        else:
            print(json_content, end="")

    if args.output_format in {"csv", "both"}:
        csv_content = render_csv(output["results"])
        csv_target: str | None = args.csv_output
        if args.output_format == "csv" and args.output and not csv_target:
            csv_target = args.output
        elif args.output_format == "both" and not csv_target:
            csv_target = derive_csv_path(args.output, args.csv_output)

        if csv_target:
            written_path = write_text(csv_target, csv_content)
            if args.output_format == "both" and not args.csv_output and not args.output:
                print(f"CSV written to {written_path.resolve()}", file=sys.stderr)
        else:
            print(csv_content, end="")

    if args.geojson_output:
        geojson_content = render_geojson(output["results"])
        write_text(args.geojson_output, geojson_content)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
