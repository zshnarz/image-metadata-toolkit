"""Output renderers: JSON, CSV, and GeoJSON."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from .utils import flatten_dict


def render_json(output: dict[str, Any]) -> str:
    """Serialise *output* as a pretty-printed JSON string with a trailing newline."""
    return json.dumps(output, indent=2, ensure_ascii=True) + "\n"


def build_csv_rows(
    results: list[dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]]]:
    """Flatten each result dict and return ``(fieldnames, rows)``."""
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


def render_csv(results: list[dict[str, Any]]) -> str:
    """Render *results* as a CSV string with a header row."""
    fieldnames, rows = build_csv_rows(results)
    buffer = io.StringIO()

    if not fieldnames:
        return ""

    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def render_geojson(results: list[dict[str, Any]]) -> str:
    """Build a GeoJSON ``FeatureCollection`` from results that contain GPS data."""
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
