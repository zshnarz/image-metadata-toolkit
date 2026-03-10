"""Pure utility functions with no domain coupling."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from PIL.TiffImagePlugin import IFDRational


def iso_timestamp(timestamp: float) -> str:
    """Convert a POSIX timestamp to a local-timezone ISO 8601 string."""
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).astimezone().isoformat()


def parse_exif_datetime(value: Any) -> str | None:
    """Parse an EXIF datetime value into an ISO 8601 string.

    Tries several common EXIF date formats.  Returns the raw text when no
    format matches, or ``None`` when the input is empty.
    """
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
    """Convert a PIL ``IFDRational``, a ``(num, den)`` tuple, or a scalar to float."""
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
    """Recursively convert PIL / EXIF types into JSON-serialisable primitives."""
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


def first_non_empty(mapping: dict[str, Any], keys: Iterable[str]) -> Any:
    """Return the first non-``None``, non-empty value from *mapping* for the given *keys*."""
    for key in keys:
        value = mapping.get(key)
        if value not in (None, ""):
            return value
    return None


def flatten_dict(payload: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Flatten a nested dict into dot-separated keys; lists become JSON strings."""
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


def write_text(path: str | Path, content: str) -> Path:
    """Write *content* to *path*, creating parent directories as needed."""
    output_path = Path(path).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8", newline="")
    return output_path


def derive_csv_path(json_path: str | None, explicit_csv_path: str | None) -> str | None:
    """Derive a CSV output path from a JSON path when none is explicitly given."""
    if explicit_csv_path:
        return explicit_csv_path
    if json_path:
        return str(Path(json_path).with_suffix(".csv"))
    return "image_metadata_export.csv"
