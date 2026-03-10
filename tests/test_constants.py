"""Tests for image_metadata.constants."""

from image_metadata.constants import (
    DEFAULT_IMAGE_EXTENSIONS,
    DEFAULT_RENAME_TEMPLATE,
    EXIF_CAPTURE_FIELDS,
    IPTC_TAG_MAP,
    SENSITIVE_EXIF_TAGS,
)


def test_default_extensions_are_lowercase_and_dotted():
    for ext in DEFAULT_IMAGE_EXTENSIONS:
        assert ext.startswith("."), f"{ext} should start with a dot"
        assert ext == ext.lower(), f"{ext} should be lower-case"


def test_default_extensions_include_common_formats():
    assert ".jpg" in DEFAULT_IMAGE_EXTENSIONS
    assert ".png" in DEFAULT_IMAGE_EXTENSIONS
    assert ".webp" in DEFAULT_IMAGE_EXTENSIONS


def test_exif_capture_fields_non_empty():
    assert len(EXIF_CAPTURE_FIELDS) >= 3
    assert "DateTimeOriginal" in EXIF_CAPTURE_FIELDS


def test_sensitive_exif_tags_non_empty():
    assert len(SENSITIVE_EXIF_TAGS) >= 5
    assert "Artist" in SENSITIVE_EXIF_TAGS
    assert "SerialNumber" in SENSITIVE_EXIF_TAGS


def test_iptc_tag_map_has_core_fields():
    values = set(IPTC_TAG_MAP.values())
    assert "keywords" in values
    assert "caption" in values
    assert "copyright_notice" in values


def test_default_rename_template_has_placeholders():
    assert "{date}" in DEFAULT_RENAME_TEMPLATE
    assert "{seq}" in DEFAULT_RENAME_TEMPLATE
