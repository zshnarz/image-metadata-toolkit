"""Metadata comparison / diff between two images."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .extraction import extract_image_metadata


def compare_metadata(
    path_a: str | Path,
    path_b: str | Path,
    include_hash: bool = True,
) -> dict[str, Any]:
    """Compare metadata between two images and return a structured diff.

    The result dict contains:
    - ``file_a`` / ``file_b``: the compared file paths
    - ``added``: tags present only in B
    - ``removed``: tags present only in A
    - ``changed``: tags present in both with different values
    - ``unchanged_count``: number of identical tags
    """
    meta_a = extract_image_metadata(
        Path(path_a), include_hash=include_hash, camera_only=False
    )
    meta_b = extract_image_metadata(
        Path(path_b), include_hash=include_hash, camera_only=False
    )

    flat_a = _flatten(meta_a)
    flat_b = _flatten(meta_b)

    keys_a = set(flat_a.keys())
    keys_b = set(flat_b.keys())

    # Skip path-specific keys from the diff
    skip = {"path", "filename", "created_at", "modified_at"}
    keys_a -= skip
    keys_b -= skip

    added: dict[str, Any] = {}
    removed: dict[str, Any] = {}
    changed: dict[str, dict[str, Any]] = {}
    unchanged_count = 0

    for key in sorted(keys_a | keys_b):
        in_a = key in keys_a
        in_b = key in keys_b

        if in_a and not in_b:
            removed[key] = flat_a[key]
        elif in_b and not in_a:
            added[key] = flat_b[key]
        else:
            val_a = flat_a[key]
            val_b = flat_b[key]
            if val_a != val_b:
                changed[key] = {"file_a": val_a, "file_b": val_b}
            else:
                unchanged_count += 1

    return {
        "file_a": str(Path(path_a).resolve()),
        "file_b": str(Path(path_b).resolve()),
        "added_count": len(added),
        "removed_count": len(removed),
        "changed_count": len(changed),
        "unchanged_count": unchanged_count,
        "added": added,
        "removed": removed,
        "changed": changed,
    }


def _flatten(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Recursively flatten nested dicts into dotted keys for comparison."""
    flat: dict[str, Any] = {}
    for key, value in data.items():
        dotted = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, dotted))
        else:
            flat[dotted] = value
    return flat
