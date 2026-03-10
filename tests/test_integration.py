"""Integration tests for the full pipeline."""

import json
from pathlib import Path

from PIL import Image

from image_metadata.extraction import collect_metadata
from image_metadata.rendering import render_csv, render_geojson, render_json


class TestEndToEnd:
    def test_full_pipeline_json(self, tmp_image_dir: Path):
        output, exit_code = collect_metadata(
            inputs=[str(tmp_image_dir)],
            recursive=False,
            include_hash=True,
            camera_only=False,
            include_summary=True,
            detect_duplicates=True,
            include_perceptual_hash=True,
            detect_similar=True,
            similarity_threshold=8,
            include_related_files=False,
            include_privacy_audit=True,
            include_integrity=True,
        )
        assert exit_code == 0
        assert len(output["results"]) == 4

        # Verify JSON round-trip
        json_text = render_json(output)
        parsed = json.loads(json_text)
        assert parsed["options"]["hash"] is True
        assert "summary" in parsed

    def test_csv_output(self, tmp_image_dir: Path):
        output, _ = collect_metadata(
            inputs=[str(tmp_image_dir)],
            recursive=False,
            include_hash=False,
            camera_only=False,
            include_summary=False,
            detect_duplicates=False,
        )
        csv_text = render_csv(output["results"])
        lines = csv_text.strip().split("\n")
        assert len(lines) == 5  # header + 4 images

    def test_geojson_empty_when_no_gps(self, tmp_image_dir: Path):
        output, _ = collect_metadata(
            inputs=[str(tmp_image_dir)],
            recursive=False,
            include_hash=False,
            camera_only=False,
            include_summary=False,
            detect_duplicates=False,
        )
        geojson_text = render_geojson(output["results"])
        data = json.loads(geojson_text)
        assert data["feature_count"] == 0

    def test_redaction_round_trip(self, tmp_path: Path):
        src = tmp_path / "original.jpg"
        Image.new("RGB", (30, 30), color=(50, 100, 150)).save(src, format="JPEG")

        output, exit_code = collect_metadata(
            inputs=[str(src)],
            recursive=False,
            include_hash=True,
            camera_only=False,
            include_summary=False,
            detect_duplicates=False,
            redact_dir=str(tmp_path / "redacted"),
        )
        assert exit_code == 0
        result = output["results"][0]
        assert "redacted_output" in result

        # Verify redacted file exists and has same dimensions
        redacted_path = Path(result["redacted_output"])
        assert redacted_path.exists()
        with Image.open(redacted_path) as img:
            assert img.width == 30
            assert img.height == 30

    def test_camera_only_mode(self, tmp_image_dir: Path):
        output, _ = collect_metadata(
            inputs=[str(tmp_image_dir)],
            recursive=False,
            include_hash=False,
            camera_only=True,
            include_summary=False,
            detect_duplicates=False,
        )
        for result in output["results"]:
            assert "camera_summary" in result
            assert "exif" not in result
            assert "gps" not in result
