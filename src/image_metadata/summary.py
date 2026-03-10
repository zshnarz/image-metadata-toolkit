"""Aggregate statistics across a set of processed images."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any


def counter_to_items(counter: Counter[str]) -> list[dict[str, Any]]:
    """Convert a :class:`Counter` to a sorted list of ``{"name": ..., "count": ...}`` dicts."""
    output = []
    for key, value in counter.most_common():
        output.append({"name": key, "count": value})
    return output


def build_aggregate_summary(
    results: list[dict[str, Any]],
    duplicate_groups: list[dict[str, Any]],
    similar_groups: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute aggregate statistics across all processed image results."""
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
