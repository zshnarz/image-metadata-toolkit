#!/usr/bin/env python3
"""Backward-compatible shim — delegates to the image_metadata package.

This file exists for users who run ``python image_metadata_tool.py`` directly.
All logic now lives in ``src/image_metadata/``.
"""

from image_metadata import (
    collect_metadata,
    normalize_extensions,
    render_csv,
    render_geojson,
    render_json,
    write_text,
)
from image_metadata.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
