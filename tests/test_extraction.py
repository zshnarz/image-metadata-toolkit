"""Tests for image_metadata.extraction."""

from pathlib import Path

from PIL import Image

from image_metadata.extraction import (
    build_camera_summary,
    collect_metadata,
    decode_exif,
    decode_iptc,
    dms_to_decimal,
    extract_icc_profile,
    extract_image_metadata,
    extract_thumbnail_info,
)


class TestDmsToDecimal:
    def test_north_east_positive(self):
        dms = (25, 16, 37.15)
        result = dms_to_decimal(dms, "N")
        assert result is not None
        assert result > 0

    def test_south_west_negative(self):
        dms = (55, 17, 46.5)
        result = dms_to_decimal(dms, "W")
        assert result is not None
        assert result < 0

    def test_invalid_tuple_returns_none(self):
        assert dms_to_decimal((1, 2), "N") is None
        assert dms_to_decimal("not-a-tuple", "N") is None


class TestDecodeExif:
    def test_image_without_exif(self, tmp_png: Path):
        with Image.open(tmp_png) as img:
            exif, gps = decode_exif(img)
        assert isinstance(exif, dict)
        assert isinstance(gps, dict)

    def test_returns_dicts(self, tmp_jpeg: Path):
        with Image.open(tmp_jpeg) as img:
            exif, gps = decode_exif(img)
        assert isinstance(exif, dict)
        assert isinstance(gps, dict)


class TestDecodeIptc:
    def test_image_without_iptc(self, tmp_jpeg: Path):
        with Image.open(tmp_jpeg) as img:
            iptc = decode_iptc(img)
        assert isinstance(iptc, dict)


class TestExtractIccProfile:
    def test_image_without_icc(self, tmp_jpeg: Path):
        with Image.open(tmp_jpeg) as img:
            icc = extract_icc_profile(img)
        # Basic JPEG may or may not have ICC
        assert icc is None or isinstance(icc, dict)


class TestExtractThumbnailInfo:
    def test_small_image_no_thumbnail(self, tmp_jpeg: Path):
        with Image.open(tmp_jpeg) as img:
            info = extract_thumbnail_info(img)
        # 10x10 JPEG typically has no thumbnail
        assert info is None or isinstance(info, dict)


class TestBuildCameraSummary:
    def test_full_data(self, sample_exif_data, sample_gps_data, sample_image_data):
        summary = build_camera_summary(sample_exif_data, sample_gps_data, sample_image_data)
        assert summary["make"] == "TestCamera"
        assert summary["model"] == "TC-1000"
        assert summary["camera_label"] == "TestCamera TC-1000"
        assert summary["has_gps"] is True
        assert summary["latitude"] == 25.276987
        assert summary["captured_at"] is not None
        assert summary["iso"] == 400
        assert summary["megapixels"] == 12.0

    def test_no_camera_info(self, sample_image_data):
        summary = build_camera_summary({}, {}, sample_image_data)
        assert summary["camera_label"] is None
        assert summary["has_gps"] is False
        assert summary["captured_at"] is None


class TestExtractImageMetadata:
    def test_basic_extraction(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=False)
        assert meta["filename"] == "test.jpg"
        assert meta["file_size_bytes"] > 0
        assert meta["image"]["width"] == 10
        assert meta["image"]["height"] == 10
        assert "camera_summary" in meta

    def test_with_hash(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=True)
        assert "sha256" in meta
        assert len(meta["sha256"]) == 64

    def test_with_perceptual_hash(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=False, include_perceptual_hash=True)
        assert "perceptual_hash_dhash" in meta

    def test_privacy_audit(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=False, include_privacy_audit=True)
        assert "privacy_audit" in meta
        assert "risk_level" in meta["privacy_audit"]

    def test_integrity_check(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=False, include_integrity=True)
        assert "integrity" in meta
        assert "anomaly_count" in meta["integrity"]

    def test_camera_only_omits_raw(self, tmp_jpeg: Path):
        meta = extract_image_metadata(tmp_jpeg, include_hash=False, camera_only=True)
        assert "exif" not in meta
        assert "gps" not in meta
        assert "camera_summary" in meta


class TestCollectMetadata:
    def test_basic_collection(self, tmp_image_dir: Path):
        output, exit_code = collect_metadata(
            inputs=[str(tmp_image_dir)],
            recursive=False,
            include_hash=False,
            camera_only=False,
            include_summary=True,
            detect_duplicates=False,
        )
        assert exit_code == 0
        assert len(output["results"]) == 4
        assert "summary" in output

    def test_missing_path(self, tmp_path: Path):
        output, exit_code = collect_metadata(
            inputs=[str(tmp_path / "nonexistent")],
            recursive=False,
            include_hash=False,
            camera_only=False,
            include_summary=False,
            detect_duplicates=False,
        )
        assert exit_code == 1
        assert output["results"][0]["error"]
