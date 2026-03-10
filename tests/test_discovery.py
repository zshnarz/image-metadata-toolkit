"""Tests for image_metadata.discovery."""

from pathlib import Path

import pytest
from PIL import Image

from image_metadata.discovery import (
    find_related_files,
    iter_image_paths,
    normalize_extensions,
)


class TestNormalizeExtensions:
    def test_none_returns_defaults(self):
        result = normalize_extensions(None)
        assert ".jpg" in result
        assert ".png" in result

    def test_dot_prefix_added(self):
        result = normalize_extensions(["jpg", "PNG"])
        assert ".jpg" in result
        assert ".png" in result

    def test_already_dotted(self):
        result = normalize_extensions([".webp"])
        assert ".webp" in result

    def test_empty_strings_filtered(self):
        result = normalize_extensions(["", "  ", "jpg"])
        assert ".jpg" in result
        assert len(result) == 1

    def test_empty_list_returns_defaults(self):
        result = normalize_extensions([])
        assert ".jpg" in result


class TestIterImagePaths:
    def test_single_file(self, tmp_jpeg: Path):
        paths = list(iter_image_paths([str(tmp_jpeg)], recursive=False, allowed_extensions={".jpg"}))
        assert len(paths) == 1
        assert paths[0].name == "test.jpg"

    def test_directory_non_recursive(self, tmp_image_dir: Path):
        paths = list(iter_image_paths(
            [str(tmp_image_dir)], recursive=False, allowed_extensions={".jpg", ".png"}
        ))
        assert len(paths) == 4

    def test_extension_filtering(self, tmp_image_dir: Path):
        paths = list(iter_image_paths(
            [str(tmp_image_dir)], recursive=False, allowed_extensions={".png"}
        ))
        assert len(paths) == 1
        assert paths[0].suffix.lower() == ".png"

    def test_deduplication(self, tmp_jpeg: Path):
        paths = list(iter_image_paths(
            [str(tmp_jpeg), str(tmp_jpeg)], recursive=False, allowed_extensions={".jpg"}
        ))
        assert len(paths) == 1

    def test_missing_path_raises(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            list(iter_image_paths(
                [str(tmp_path / "nonexistent")], recursive=False, allowed_extensions={".jpg"}
            ))


class TestFindRelatedFiles:
    def test_finds_sidecar(self, tmp_path: Path):
        main_file = tmp_path / "photo.jpg"
        sidecar = tmp_path / "photo.xmp"
        Image.new("RGB", (10, 10)).save(main_file, format="JPEG")
        sidecar.write_text("<xmp/>")
        related = find_related_files(main_file)
        assert len(related) == 1
        assert "photo.xmp" in related[0]

    def test_excludes_self(self, tmp_jpeg: Path):
        related = find_related_files(tmp_jpeg)
        resolved = str(tmp_jpeg.resolve())
        assert resolved not in related

    def test_returns_sorted(self, tmp_path: Path):
        main_file = tmp_path / "photo.jpg"
        Image.new("RGB", (10, 10)).save(main_file, format="JPEG")
        (tmp_path / "photo.xmp").write_text("x")
        (tmp_path / "photo.json").write_text("{}")
        related = find_related_files(main_file)
        assert related == sorted(related)
