"""Shared constants for the image metadata toolkit."""

from __future__ import annotations

DEFAULT_IMAGE_EXTENSIONS: set[str] = {
    ".jpg",
    ".jpeg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
    ".bmp",
    ".gif",
    ".heic",
    ".heif",
    ".avif",
}

EXIF_CAPTURE_FIELDS: tuple[str, ...] = (
    "DateTimeOriginal",
    "DateTimeDigitized",
    "DateTime",
    "CreateDate",
)

SENSITIVE_EXIF_TAGS: tuple[str, ...] = (
    "Artist",
    "Copyright",
    "ImageDescription",
    "OwnerName",
    "CameraOwnerName",
    "UserComment",
    "SerialNumber",
    "BodySerialNumber",
    "LensSerialNumber",
)

IPTC_TAG_MAP: dict[tuple[int, int], str] = {
    (2, 5): "object_name",
    (2, 25): "keywords",
    (2, 40): "special_instructions",
    (2, 55): "date_created",
    (2, 60): "time_created",
    (2, 80): "by_line",
    (2, 85): "by_line_title",
    (2, 90): "city",
    (2, 92): "sub_location",
    (2, 95): "province_state",
    (2, 100): "country_code",
    (2, 101): "country",
    (2, 105): "headline",
    (2, 110): "credit",
    (2, 115): "source",
    (2, 116): "copyright_notice",
    (2, 120): "caption",
}

DEFAULT_RENAME_TEMPLATE: str = "{date}_{make}_{model}_{seq}"
