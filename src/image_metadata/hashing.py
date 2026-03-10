"""Cryptographic and perceptual image hashing."""

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageOps


def compute_sha256(path: Path) -> str:
    """Return the SHA-256 hex digest of the file at *path* (read in 1 MiB chunks)."""
    digest = hashlib.sha256()
    with path.open("rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_dhash(image: Image.Image, hash_size: int = 16) -> str:
    """Compute a difference-hash (dHash) for perceptual similarity comparison.

    The image is converted to grayscale, resized to *(hash_size+1) x hash_size*,
    and each pixel is compared to its right neighbour.  The resulting bit string
    is returned as a zero-padded hexadecimal string.
    """
    grayscale = ImageOps.grayscale(image)
    resized = grayscale.resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.tobytes())

    bits: list[int] = []
    row_width = hash_size + 1
    for row in range(hash_size):
        offset = row * row_width
        for column in range(hash_size):
            left = pixels[offset + column]
            right = pixels[offset + column + 1]
            bits.append(1 if left > right else 0)

    bit_string = "".join(str(bit) for bit in bits)
    return f"{int(bit_string, 2):0{hash_size * hash_size // 4}x}"


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Return the Hamming distance (differing bits) between two hex hash strings."""
    return (int(hash_a, 16) ^ int(hash_b, 16)).bit_count()
