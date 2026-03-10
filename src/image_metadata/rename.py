"""Batch rename images using metadata-driven templates."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from .constants import DEFAULT_RENAME_TEMPLATE
from .extraction import extract_image_metadata


def parse_template(template: str) -> list[str]:
    """Return the list of ``{placeholder}`` names found in *template*."""
    return re.findall(r"\{(\w+)\}", template)


def _safe_filename_part(value: Any) -> str:
    """Sanitise a metadata value for use in a filename."""
    text = str(value).strip()
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text)
    text = text.replace(" ", "_")
    return text[:64]


_FIELD_MAP: dict[str, list[str]] = {
    "date": ["captured_at"],
    "year": ["captured_at"],
    "month": ["captured_at"],
    "day": ["captured_at"],
    "time": ["captured_at"],
    "make": ["make"],
    "model": ["model"],
    "camera": ["camera_label"],
    "iso": ["iso"],
    "aperture": ["aperture_f_number"],
    "focal": ["focal_length_mm"],
    "width": [],
    "height": [],
}


def _resolve_field(
    field: str,
    camera_summary: dict[str, Any],
    image_data: dict[str, Any],
    seq: int,
) -> str:
    """Resolve a single template placeholder to a string value."""
    if field == "seq":
        return f"{seq:04d}"
    if field == "ext":
        return ""  # handled separately

    captured_at = camera_summary.get("captured_at") or ""

    if field == "date":
        return _safe_filename_part(captured_at[:10].replace(":", "-") if captured_at else "nodate")
    if field == "year":
        return captured_at[:4] if len(captured_at) >= 4 else "0000"
    if field == "month":
        return captured_at[5:7] if len(captured_at) >= 7 else "00"
    if field == "day":
        return captured_at[8:10] if len(captured_at) >= 10 else "00"
    if field == "time":
        raw = captured_at[11:19] if len(captured_at) >= 19 else "000000"
        return raw.replace(":", "")
    if field in ("width", "height"):
        return str(image_data.get(field, 0))

    cs_value = camera_summary.get(field)
    if cs_value is not None:
        return _safe_filename_part(cs_value)

    for candidate_key in _FIELD_MAP.get(field, []):
        val = camera_summary.get(candidate_key)
        if val is not None:
            return _safe_filename_part(val)

    return "unknown"


def build_filename(
    template: str,
    camera_summary: dict[str, Any],
    image_data: dict[str, Any],
    seq: int,
    original_ext: str,
) -> str:
    """Expand *template* placeholders and append the original file extension."""
    placeholders = parse_template(template)
    result = template
    for ph in placeholders:
        value = _resolve_field(ph, camera_summary, image_data, seq)
        result = result.replace(f"{{{ph}}}", value)

    if not result.lower().endswith(original_ext.lower()):
        result = f"{result}{original_ext}"
    return result


def plan_renames(
    inputs: list[str],
    template: str = DEFAULT_RENAME_TEMPLATE,
    recursive: bool = True,
    allowed_extensions: set[str] | None = None,
) -> list[dict[str, str]]:
    """Compute rename operations without modifying the filesystem.

    Returns a list of ``{"source": ..., "destination": ...}`` dicts.
    Collisions are resolved by appending ``_N`` before the extension.
    """
    from .discovery import iter_image_paths, normalize_extensions

    extensions = allowed_extensions or normalize_extensions(None)
    operations: list[dict[str, str]] = []
    seen_targets: dict[str, int] = {}
    seq = 1

    for image_path in iter_image_paths(inputs, recursive=recursive, allowed_extensions=extensions):
        try:
            meta = extract_image_metadata(image_path, include_hash=False, camera_only=True)
        except Exception:
            seq += 1
            continue

        camera_summary = meta.get("camera_summary", {})
        image_data = meta.get("image", {})
        new_name = build_filename(template, camera_summary, image_data, seq, image_path.suffix)

        target = image_path.parent / new_name
        target_str = str(target).lower()

        # Handle collisions
        if target_str in seen_targets:
            seen_targets[target_str] += 1
            stem = target.stem
            ext = target.suffix
            new_name = f"{stem}_{seen_targets[target_str]}{ext}"
            target = image_path.parent / new_name
        else:
            seen_targets[target_str] = 0

        operations.append({"source": str(image_path), "destination": str(target)})
        seq += 1

    return operations


def execute_renames(
    operations: list[dict[str, str]], move: bool = False
) -> list[dict[str, str]]:
    """Execute planned rename operations.

    When *move* is ``False`` (default), files are renamed in-place.
    When *move* is ``True``, files may be moved across directories.

    Returns the list of successfully completed operations.
    """
    completed: list[dict[str, str]] = []
    for op in operations:
        src = Path(op["source"])
        dst = Path(op["destination"])
        if src == dst:
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if move:
                shutil.move(str(src), str(dst))
            else:
                src.rename(dst)
            completed.append(op)
        except OSError:
            continue
    return completed
