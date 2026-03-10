"""Shared test fixtures for the image metadata toolkit."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture()
def tmp_jpeg(tmp_path: Path) -> Path:
    """Create a minimal 10x10 JPEG in a temp directory."""
    path = tmp_path / "test.jpg"
    img = Image.new("RGB", (10, 10), color=(128, 64, 32))
    img.save(path, format="JPEG")
    return path


@pytest.fixture()
def tmp_png(tmp_path: Path) -> Path:
    """Create a minimal 10x10 PNG in a temp directory."""
    path = tmp_path / "test.png"
    img = Image.new("RGBA", (10, 10), color=(0, 128, 255, 200))
    img.save(path, format="PNG")
    return path


@pytest.fixture()
def tmp_image_dir(tmp_path: Path) -> Path:
    """Create a temp directory with several image files."""
    for i in range(3):
        p = tmp_path / f"image_{i}.jpg"
        img = Image.new("RGB", (20, 20), color=(i * 50, i * 50, i * 50))
        img.save(p, format="JPEG")
    # Also create a PNG
    png = tmp_path / "image_3.png"
    Image.new("RGB", (20, 20), color=(200, 200, 200)).save(png, format="PNG")
    return tmp_path


@pytest.fixture()
def sample_exif_data() -> dict:
    """Sample EXIF data dict for unit tests."""
    return {
        "Make": "TestCamera",
        "Model": "TC-1000",
        "DateTimeOriginal": "2025:06:15 14:30:00",
        "FocalLength": 50.0,
        "FNumber": 2.8,
        "ExposureTime": 0.004,
        "PhotographicSensitivity": 400,
        "LensModel": "TestLens 50mm f/1.4",
        "LensMake": "TestLensCo",
        "Flash": 0,
        "Orientation": 1,
        "Software": "TestFirmware 1.0",
    }


@pytest.fixture()
def sample_gps_data() -> dict:
    """Sample GPS data dict with decimal coordinates."""
    return {
        "DecimalCoordinates": {
            "latitude": 25.276987,
            "longitude": 55.296249,
        }
    }


@pytest.fixture()
def sample_gps_data_empty() -> dict:
    """GPS data dict without coordinates."""
    return {}


@pytest.fixture()
def sample_image_data() -> dict:
    """Sample image properties dict."""
    return {
        "format": "JPEG",
        "width": 4000,
        "height": 3000,
        "megapixels": 12.0,
        "mode": "RGB",
    }
