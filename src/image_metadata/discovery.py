"""File discovery, path iteration, and extension handling."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .constants import DEFAULT_IMAGE_EXTENSIONS


def normalize_extensions(raw_extensions: list[str] | None) -> set[str]:
    """Normalise a list of raw extension strings (e.g. ``["jpg", ".PNG"]``)
    into a set of lower-case dot-prefixed extensions.  Returns the defaults
    when the input is ``None`` or empty.
    """
    if not raw_extensions:
        return set(DEFAULT_IMAGE_EXTENSIONS)

    normalized: set[str] = set()
    for item in raw_extensions:
        extension = item.strip().lower()
        if not extension:
            continue
        if not extension.startswith("."):
            extension = f".{extension}"
        normalized.add(extension)

    return normalized or set(DEFAULT_IMAGE_EXTENSIONS)


def iter_image_paths(
    inputs: list[str], recursive: bool, allowed_extensions: set[str]
) -> Iterable[Path]:
    """Yield resolved ``Path`` objects for image files found in *inputs*.

    *inputs* may contain file paths, directory paths, or a mix.  Files are
    filtered by *allowed_extensions*.  Duplicate paths are suppressed.
    """
    seen: set[Path] = set()

    for raw_input in inputs:
        input_path = Path(raw_input).expanduser()
        if not input_path.exists():
            raise FileNotFoundError(f"Path not found: {input_path}")

        if input_path.is_file():
            resolved = input_path.resolve()
            if allowed_extensions and resolved.suffix.lower() not in allowed_extensions:
                continue
            if resolved not in seen:
                seen.add(resolved)
                yield resolved
            continue

        iterator = input_path.rglob("*") if recursive else input_path.glob("*")
        for candidate in iterator:
            if not candidate.is_file():
                continue
            if allowed_extensions and candidate.suffix.lower() not in allowed_extensions:
                continue
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            yield resolved


def find_related_files(path: Path) -> list[str]:
    """Return sorted absolute paths of sibling files that share the same stem
    or whose name starts with this file's full name (e.g. sidecar ``.xmp``).
    """
    related: list[str] = []
    stem_lower = path.stem.lower()
    name_lower = path.name.lower()

    try:
        for candidate in path.parent.iterdir():
            if not candidate.is_file():
                continue
            if candidate.resolve() == path.resolve():
                continue

            candidate_name = candidate.name.lower()
            if candidate.stem.lower() == stem_lower or candidate_name.startswith(
                f"{name_lower}."
            ):
                related.append(str(candidate.resolve()))
    except OSError:
        return []

    return sorted(related)
