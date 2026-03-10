"""Tests for image_metadata.rendering."""

import json

from image_metadata.rendering import (
    build_csv_rows,
    render_csv,
    render_geojson,
    render_json,
)


class TestRenderJson:
    def test_valid_json(self):
        data = {"key": "value", "nested": {"a": 1}}
        result = render_json(data)
        parsed = json.loads(result)
        assert parsed["key"] == "value"
        assert parsed["nested"]["a"] == 1

    def test_trailing_newline(self):
        result = render_json({"x": 1})
        assert result.endswith("\n")

    def test_indented(self):
        result = render_json({"x": 1})
        assert "\n" in result  # multi-line = indented


class TestBuildCsvRows:
    def test_correct_fieldnames(self):
        results = [{"a": 1, "b": {"c": 2}}, {"a": 3, "d": 4}]
        fieldnames, rows = build_csv_rows(results)
        assert "a" in fieldnames
        assert "b.c" in fieldnames
        assert "d" in fieldnames
        assert len(rows) == 2

    def test_empty_results(self):
        fieldnames, rows = build_csv_rows([])
        assert fieldnames == []
        assert rows == []


class TestRenderCsv:
    def test_parseable_csv(self):
        results = [{"name": "test", "value": 42}]
        csv_text = render_csv(results)
        lines = csv_text.strip().split("\n")
        assert len(lines) == 2  # header + 1 row
        assert "name" in lines[0]
        assert "test" in lines[1]

    def test_empty_results(self):
        assert render_csv([]) == ""


class TestRenderGeojson:
    def test_valid_geojson(self):
        results = [
            {
                "path": "/test.jpg",
                "filename": "test.jpg",
                "camera_summary": {
                    "latitude": 25.0,
                    "longitude": 55.0,
                    "captured_at": "2025-01-01",
                    "camera_label": "Test",
                },
            }
        ]
        text = render_geojson(results)
        data = json.loads(text)
        assert data["type"] == "FeatureCollection"
        assert data["feature_count"] == 1
        assert data["features"][0]["geometry"]["coordinates"] == [55.0, 25.0]

    def test_skips_non_gps_items(self):
        results = [
            {"path": "/a.jpg", "camera_summary": {"latitude": None, "longitude": None}},
        ]
        data = json.loads(render_geojson(results))
        assert data["feature_count"] == 0

    def test_skips_error_items(self):
        results = [
            {"error": "bad", "camera_summary": {"latitude": 25.0, "longitude": 55.0}},
        ]
        data = json.loads(render_geojson(results))
        assert data["feature_count"] == 0
