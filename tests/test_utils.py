"""Tests for image_metadata.utils."""

import json
from pathlib import Path

from PIL.TiffImagePlugin import IFDRational

from image_metadata.utils import (
    derive_csv_path,
    first_non_empty,
    flatten_dict,
    iso_timestamp,
    parse_exif_datetime,
    rational_to_float,
    to_jsonable,
    write_text,
)


class TestIsoTimestamp:
    def test_known_epoch(self):
        result = iso_timestamp(0)
        assert "1970" in result

    def test_returns_iso_string(self):
        result = iso_timestamp(1718450000)
        assert "T" in result  # ISO format separator


class TestParseExifDatetime:
    def test_none_returns_none(self):
        assert parse_exif_datetime(None) is None

    def test_empty_string_returns_none(self):
        assert parse_exif_datetime("") is None

    def test_colon_format(self):
        result = parse_exif_datetime("2025:06:15 14:30:00")
        assert result is not None
        assert "2025" in result

    def test_dash_format(self):
        result = parse_exif_datetime("2025-06-15 14:30:00")
        assert result is not None
        assert "2025" in result

    def test_iso_format(self):
        result = parse_exif_datetime("2025-06-15T14:30:00")
        assert result is not None

    def test_bytes_input(self):
        result = parse_exif_datetime(b"2025:06:15 14:30:00")
        assert result is not None
        assert "2025" in result

    def test_null_byte_stripped(self):
        result = parse_exif_datetime("2025:06:15 14:30:00\x00")
        assert result is not None

    def test_unparseable_returns_raw(self):
        result = parse_exif_datetime("not-a-date")
        assert result == "not-a-date"


class TestRationalToFloat:
    def test_ifd_rational(self):
        r = IFDRational(50, 1)
        assert rational_to_float(r) == 50.0

    def test_tuple(self):
        assert rational_to_float((100, 4)) == 25.0

    def test_zero_denominator(self):
        assert rational_to_float((1, 0)) is None

    def test_plain_float(self):
        assert rational_to_float(3.14) == 3.14

    def test_non_numeric(self):
        assert rational_to_float("abc") is None


class TestToJsonable:
    def test_ifd_rational(self):
        r = IFDRational(7, 2)
        assert to_jsonable(r) == 3.5

    def test_bytes(self):
        result = to_jsonable(b"\x01\x02\x03")
        assert result["type"] == "bytes"
        assert result["length"] == 3

    def test_nested_dict(self):
        result = to_jsonable({"a": {"b": 1}})
        assert result == {"a": {"b": 1}}

    def test_list(self):
        result = to_jsonable([1, "two"])
        assert result == [1, "two"]

    def test_primitives(self):
        assert to_jsonable(42) == 42
        assert to_jsonable("hello") == "hello"
        assert to_jsonable(None) is None

    def test_unknown_type_stringified(self):
        result = to_jsonable(object())
        assert isinstance(result, str)


class TestFirstNonEmpty:
    def test_returns_first_match(self):
        d = {"a": None, "b": "", "c": "found"}
        assert first_non_empty(d, ("a", "b", "c")) == "found"

    def test_returns_none_when_all_empty(self):
        d = {"a": None, "b": ""}
        assert first_non_empty(d, ("a", "b", "missing")) is None

    def test_missing_keys(self):
        assert first_non_empty({}, ("x", "y")) is None


class TestFlattenDict:
    def test_nested(self):
        result = flatten_dict({"a": {"b": 1, "c": 2}})
        assert result == {"a.b": 1, "a.c": 2}

    def test_list_becomes_json(self):
        result = flatten_dict({"items": [1, 2, 3]})
        assert result["items"] == json.dumps([1, 2, 3])

    def test_empty_dict(self):
        assert flatten_dict({}) == {}


class TestWriteText:
    def test_creates_file(self, tmp_path: Path):
        target = tmp_path / "sub" / "file.txt"
        result = write_text(target, "hello")
        assert result.read_text() == "hello"
        assert result == target

    def test_creates_parent_dirs(self, tmp_path: Path):
        target = tmp_path / "a" / "b" / "c.txt"
        write_text(target, "nested")
        assert target.exists()


class TestDeriveCsvPath:
    def test_explicit_path(self):
        assert derive_csv_path("out.json", "explicit.csv") == "explicit.csv"

    def test_derived_from_json(self):
        assert derive_csv_path("out.json", None) == "out.csv"

    def test_default_fallback(self):
        result = derive_csv_path(None, None)
        assert result == "image_metadata_export.csv"
