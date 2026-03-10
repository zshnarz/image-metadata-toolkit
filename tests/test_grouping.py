"""Tests for image_metadata.grouping."""

from image_metadata.grouping import mark_duplicate_groups, mark_similar_groups


class TestMarkDuplicateGroups:
    def test_two_duplicates(self):
        results = [
            {"sha256": "aaa", "path": "/a.jpg"},
            {"sha256": "bbb", "path": "/b.jpg"},
            {"sha256": "aaa", "path": "/c.jpg"},
        ]
        groups = mark_duplicate_groups(results)
        assert len(groups) == 1
        assert groups[0]["count"] == 2
        assert groups[0]["group_id"] == "DUP-001"
        assert results[0]["duplicate_group_id"] == "DUP-001"
        assert results[2]["duplicate_group_id"] == "DUP-001"

    def test_no_duplicates(self):
        results = [
            {"sha256": "aaa", "path": "/a.jpg"},
            {"sha256": "bbb", "path": "/b.jpg"},
        ]
        groups = mark_duplicate_groups(results)
        assert len(groups) == 0

    def test_error_records_skipped(self):
        results = [
            {"sha256": "aaa", "path": "/a.jpg", "error": "bad"},
            {"sha256": "aaa", "path": "/b.jpg"},
        ]
        groups = mark_duplicate_groups(results)
        assert len(groups) == 0

    def test_group_ids_formatted(self):
        results = [
            {"sha256": "aaa", "path": "/1"},
            {"sha256": "aaa", "path": "/2"},
            {"sha256": "bbb", "path": "/3"},
            {"sha256": "bbb", "path": "/4"},
        ]
        groups = mark_duplicate_groups(results)
        assert len(groups) == 2
        assert groups[0]["group_id"] == "DUP-001"
        assert groups[1]["group_id"] == "DUP-002"


class TestMarkSimilarGroups:
    def test_similar_hashes_grouped(self):
        # Two identical hashes should be grouped
        results = [
            {"perceptual_hash_dhash": "abcd1234", "path": "/a.jpg"},
            {"perceptual_hash_dhash": "abcd1234", "path": "/b.jpg"},
        ]
        groups = mark_similar_groups(results, similarity_threshold=8)
        assert len(groups) == 1
        assert groups[0]["count"] == 2
        assert groups[0]["min_hamming_distance"] == 0

    def test_dissimilar_not_grouped(self):
        results = [
            {"perceptual_hash_dhash": "0000", "path": "/a.jpg"},
            {"perceptual_hash_dhash": "ffff", "path": "/b.jpg"},
        ]
        groups = mark_similar_groups(results, similarity_threshold=2)
        assert len(groups) == 0

    def test_fewer_than_two_returns_empty(self):
        results = [{"perceptual_hash_dhash": "abcd", "path": "/a.jpg"}]
        groups = mark_similar_groups(results, similarity_threshold=8)
        assert groups == []

    def test_error_records_skipped(self):
        results = [
            {"perceptual_hash_dhash": "abcd", "path": "/a.jpg", "error": "bad"},
            {"perceptual_hash_dhash": "abcd", "path": "/b.jpg"},
        ]
        groups = mark_similar_groups(results, similarity_threshold=8)
        assert groups == []
