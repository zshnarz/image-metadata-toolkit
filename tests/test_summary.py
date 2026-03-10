"""Tests for image_metadata.summary."""

from collections import Counter

from image_metadata.summary import build_aggregate_summary, counter_to_items


class TestCounterToItems:
    def test_sorted_by_count(self):
        c = Counter({"jpeg": 10, "png": 3, "webp": 7})
        items = counter_to_items(c)
        assert items[0] == {"name": "jpeg", "count": 10}
        assert items[1] == {"name": "webp", "count": 7}
        assert items[2] == {"name": "png", "count": 3}

    def test_empty_counter(self):
        assert counter_to_items(Counter()) == []


class TestBuildAggregateSummary:
    def test_correct_totals(self):
        results = [
            {
                "file_size_bytes": 1000,
                "image": {"format": "JPEG", "megapixels": 12.0},
                "camera_summary": {
                    "camera_label": "Canon EOS",
                    "has_gps": True,
                    "captured_at": "2025-01-01T00:00:00",
                },
            },
            {
                "file_size_bytes": 2000,
                "image": {"format": "PNG", "megapixels": 8.0},
                "camera_summary": {
                    "camera_label": "Canon EOS",
                    "has_gps": False,
                    "captured_at": None,
                },
            },
        ]
        summary = build_aggregate_summary(results, [], [])
        assert summary["total_files"] == 2
        assert summary["successful_files"] == 2
        assert summary["failed_files"] == 0
        assert summary["total_file_size_bytes"] == 3000
        assert summary["files_with_gps"] == 1
        assert summary["average_megapixels"] == 10.0

    def test_failed_files_counted(self):
        results = [
            {"error": "bad file", "file_size_bytes": 0},
            {
                "file_size_bytes": 500,
                "image": {"format": "JPEG", "megapixels": 1.0},
                "camera_summary": {"has_gps": False, "captured_at": None},
            },
        ]
        summary = build_aggregate_summary(results, [], [])
        assert summary["total_files"] == 2
        assert summary["failed_files"] == 1
        assert summary["successful_files"] == 1

    def test_duplicate_and_similar_counts(self):
        dup_groups = [{"count": 3}, {"count": 2}]
        sim_groups = [{"count": 4}]
        summary = build_aggregate_summary([], dup_groups, sim_groups)
        assert summary["duplicate_file_count"] == 5
        assert summary["similar_file_count"] == 4

    def test_empty_results(self):
        summary = build_aggregate_summary([], [], [])
        assert summary["total_files"] == 0
        assert summary["average_file_size_bytes"] == 0
        assert summary["average_megapixels"] is None
