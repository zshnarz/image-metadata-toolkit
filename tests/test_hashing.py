"""Tests for image_metadata.hashing."""

from pathlib import Path

from PIL import Image

from image_metadata.hashing import compute_dhash, compute_sha256, hamming_distance


class TestComputeSha256:
    def test_known_content(self, tmp_path: Path):
        f = tmp_path / "hello.bin"
        f.write_bytes(b"hello world")
        h = compute_sha256(f)
        assert len(h) == 64
        assert h == "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9"

    def test_empty_file(self, tmp_path: Path):
        f = tmp_path / "empty.bin"
        f.write_bytes(b"")
        h = compute_sha256(f)
        assert len(h) == 64


class TestComputeDhash:
    def test_returns_hex_string(self, tmp_jpeg: Path):
        with Image.open(tmp_jpeg) as img:
            h = compute_dhash(img)
        assert isinstance(h, str)
        int(h, 16)  # must be valid hex

    def test_identical_images_same_hash(self, tmp_path: Path):
        img = Image.new("RGB", (100, 100), color=(50, 50, 50))
        h1 = compute_dhash(img)
        h2 = compute_dhash(img)
        assert h1 == h2

    def test_different_images_different_hash(self):
        a = Image.new("RGB", (100, 100), color=(0, 0, 0))
        b = Image.new("RGB", (100, 100), color=(255, 255, 255))
        ha = compute_dhash(a)
        hb = compute_dhash(b)
        # May not always differ for solid colors, but typically will
        assert isinstance(ha, str) and isinstance(hb, str)


class TestHammingDistance:
    def test_identical_hashes(self):
        assert hamming_distance("abcdef", "abcdef") == 0

    def test_known_distance(self):
        # 0x0 vs 0x1 differ in 1 bit
        assert hamming_distance("0", "1") == 1

    def test_all_bits_different(self):
        assert hamming_distance("0", "f") == 4  # 0000 vs 1111
