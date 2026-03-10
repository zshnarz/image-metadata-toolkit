"""Tests for image_metadata.comparison."""

from pathlib import Path

from PIL import Image

from image_metadata.comparison import compare_metadata


class TestCompareMetadata:
    def test_identical_images(self, tmp_path: Path):
        a = tmp_path / "a.jpg"
        b = tmp_path / "b.jpg"
        img = Image.new("RGB", (10, 10), color=(100, 100, 100))
        img.save(a, format="JPEG")
        img.save(b, format="JPEG")

        diff = compare_metadata(a, b, include_hash=True)
        assert diff["changed_count"] >= 0
        assert diff["added_count"] == 0
        assert diff["removed_count"] == 0
        assert "file_a" in diff
        assert "file_b" in diff

    def test_different_images(self, tmp_path: Path):
        a = tmp_path / "a.jpg"
        b = tmp_path / "b.png"
        Image.new("RGB", (10, 10), color=(0, 0, 0)).save(a, format="JPEG")
        Image.new("RGBA", (20, 20), color=(255, 255, 255, 128)).save(b, format="PNG")

        diff = compare_metadata(a, b, include_hash=True)
        assert diff["changed_count"] > 0  # format, size, dimensions differ

    def test_structure(self, tmp_path: Path):
        a = tmp_path / "a.jpg"
        b = tmp_path / "b.jpg"
        Image.new("RGB", (10, 10)).save(a, format="JPEG")
        Image.new("RGB", (10, 10)).save(b, format="JPEG")

        diff = compare_metadata(a, b, include_hash=False)
        assert "added" in diff
        assert "removed" in diff
        assert "changed" in diff
        assert "unchanged_count" in diff
