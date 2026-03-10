"""Optional reverse geocoding — GPS coordinates to human-readable place names.

Requires the ``reverse_geocoder`` package (``pip install reverse_geocoder``).
When the package is unavailable the functions degrade gracefully.
"""

from __future__ import annotations

from typing import Any

try:
    import reverse_geocoder as _rg

    _HAS_RG = True
except ImportError:
    _rg = None  # type: ignore[assignment]
    _HAS_RG = False


def is_available() -> bool:
    """Return ``True`` if the reverse-geocoding backend is installed."""
    return _HAS_RG


def reverse_geocode(latitude: float, longitude: float) -> dict[str, str] | None:
    """Convert a single GPS coordinate to a place-name dict.

    Returns a dict with keys ``city``, ``state``, ``country``, and
    ``country_code``, or ``None`` if the backend is unavailable.
    """
    if not _HAS_RG or _rg is None:
        return None

    results = _rg.search([(latitude, longitude)])
    if not results:
        return None

    hit = results[0]
    return {
        "city": hit.get("name", ""),
        "state": hit.get("admin1", ""),
        "country": hit.get("cc", ""),
        "country_code": hit.get("cc", ""),
    }


def add_place_names(results: list[dict[str, Any]]) -> None:
    """Enrich each result that has GPS coordinates with a ``place_name`` field.

    Operates in-place.  Does nothing when the geocoding backend is absent.
    """
    if not _HAS_RG:
        return

    coords: list[tuple[int, float, float]] = []
    for idx, item in enumerate(results):
        if item.get("error"):
            continue
        cs = item.get("camera_summary", {})
        lat = cs.get("latitude")
        lon = cs.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            coords.append((idx, lat, lon))

    if not coords:
        return

    search_input = [(lat, lon) for _, lat, lon in coords]
    hits = _rg.search(search_input)

    for (idx, _, _), hit in zip(coords, hits):
        results[idx]["place_name"] = {
            "city": hit.get("name", ""),
            "state": hit.get("admin1", ""),
            "country": hit.get("cc", ""),
        }
