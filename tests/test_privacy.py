"""Tests for image_metadata.privacy."""

from pathlib import Path

from PIL import Image

from image_metadata.privacy import (
    build_integrity_report,
    build_privacy_audit,
    build_redacted_target_path,
    write_redacted_image,
)


class TestBuildPrivacyAudit:
    def test_gps_raises_score(self, sample_exif_data, sample_gps_data, sample_image_data):
        from image_metadata.extraction import build_camera_summary

        summary = build_camera_summary(sample_exif_data, sample_gps_data, sample_image_data)
        audit = build_privacy_audit(sample_exif_data, summary)
        assert audit["risk_level"] in ("medium", "high")
        assert "Contains GPS coordinates" in audit["flags"]

    def test_no_gps_lower_score(self, sample_image_data):
        from image_metadata.extraction import build_camera_summary

        summary = build_camera_summary({}, {}, sample_image_data)
        audit = build_privacy_audit({}, summary)
        assert audit["risk_level"] == "low"
        assert audit["risk_score"] == 0

    def test_sensitive_tags_flagged(self, sample_image_data):
        from image_metadata.extraction import build_camera_summary

        exif = {"Artist": "John Doe", "SerialNumber": "12345"}
        summary = build_camera_summary(exif, {}, sample_image_data)
        audit = build_privacy_audit(exif, summary)
        assert "Contains personally identifying EXIF tags" in audit["flags"]
        assert "Artist" in audit["sensitive_exif_tags"]


class TestBuildIntegrityReport:
    def test_clean_report(self):
        report = build_integrity_report(
            exif_data={},
            camera_summary={"make": None, "captured_at": None, "has_gps": False},
            image_data={"width": 100, "height": 100},
            file_data={"modified_at": "2025-01-01T00:00:00"},
        )
        assert report["verdict"] == "clean"
        assert report["anomaly_count"] == 0

    def test_dimension_mismatch_flagged(self):
        report = build_integrity_report(
            exif_data={"ExifImageWidth": 200, "ExifImageHeight": 200},
            camera_summary={"make": None, "captured_at": None},
            image_data={"width": 100, "height": 100},
            file_data={},
        )
        assert report["verdict"] == "review"
        anomaly_checks = [a["check"] for a in report["anomalies"]]
        assert "dimension_mismatch" in anomaly_checks

    def test_editing_software_flagged(self):
        report = build_integrity_report(
            exif_data={"Software": "Adobe Photoshop CC 2025"},
            camera_summary={"make": "Canon", "captured_at": "2025-01-01T00:00:00"},
            image_data={"width": 100, "height": 100},
            file_data={},
        )
        anomaly_checks = [a["check"] for a in report["anomalies"]]
        assert "editing_software_detected" in anomaly_checks


class TestBuildRedactedTargetPath:
    def test_unique_name_no_collision(self, tmp_path: Path):
        source = tmp_path / "photo.jpg"
        source.touch()
        target = build_redacted_target_path(tmp_path / "out", source)
        assert target.name == "photo.jpg"

    def test_increments_on_collision(self, tmp_path: Path):
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        (out_dir / "photo.jpg").touch()
        source = tmp_path / "photo.jpg"
        source.touch()
        target = build_redacted_target_path(out_dir, source)
        assert target.name == "photo_1.jpg"


class TestWriteRedactedImage:
    def test_output_has_same_dimensions(self, tmp_path: Path):
        src = tmp_path / "src.jpg"
        Image.new("RGB", (50, 50), color=(100, 100, 100)).save(src, format="JPEG")

        out_dir = tmp_path / "redacted"
        result = write_redacted_image(src, out_dir)
        assert result.exists()

        with Image.open(result) as img:
            assert img.width == 50
            assert img.height == 50

    def test_creates_output_dir(self, tmp_path: Path):
        src = tmp_path / "src.jpg"
        Image.new("RGB", (10, 10)).save(src, format="JPEG")

        out_dir = tmp_path / "nested" / "redacted"
        result = write_redacted_image(src, out_dir)
        assert out_dir.exists()
        assert result.exists()
