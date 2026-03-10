"""Tests for image_metadata.cli."""

from image_metadata.cli import build_parser


class TestBuildParser:
    def test_extract_subcommand(self):
        parser = build_parser()
        args = parser.parse_args(["extract", "photo.jpg"])
        assert args.command == "extract"
        assert args.inputs == ["photo.jpg"]

    def test_extract_all_flags(self):
        parser = build_parser()
        args = parser.parse_args([
            "extract", "dir/",
            "-r", "--hash", "--camera-only", "--summary",
            "--detect-duplicates", "--p-hash", "--detect-similar",
            "--similarity-threshold", "10",
            "--related-files", "--privacy-audit", "--integrity-check",
            "--geocode", "--redact-dir", "/tmp/redacted",
            "--format", "both", "-o", "out.json", "--csv-output", "out.csv",
            "--geojson-output", "out.geojson", "--ext", "jpg", "png",
        ])
        assert args.recursive is True
        assert args.hash is True
        assert args.camera_only is True
        assert args.summary is True
        assert args.detect_duplicates is True
        assert args.p_hash is True
        assert args.detect_similar is True
        assert args.similarity_threshold == 10
        assert args.related_files is True
        assert args.privacy_audit is True
        assert args.integrity_check is True
        assert args.geocode is True
        assert args.redact_dir == "/tmp/redacted"
        assert args.output_format == "both"
        assert args.output == "out.json"
        assert args.csv_output == "out.csv"
        assert args.ext == ["jpg", "png"]

    def test_rename_subcommand(self):
        parser = build_parser()
        args = parser.parse_args([
            "rename", "photos/", "--template", "{year}/{month}/{seq}", "--dry-run",
        ])
        assert args.command == "rename"
        assert args.template == "{year}/{month}/{seq}"
        assert args.dry_run is True

    def test_compare_subcommand(self):
        parser = build_parser()
        args = parser.parse_args(["compare", "a.jpg", "b.jpg", "--hash"])
        assert args.command == "compare"
        assert args.file_a == "a.jpg"
        assert args.file_b == "b.jpg"
        assert args.hash is True

    def test_extract_defaults(self):
        parser = build_parser()
        args = parser.parse_args(["extract", "test.jpg"])
        assert args.recursive is False
        assert args.hash is False
        assert args.output_format == "json"
        assert args.similarity_threshold == 8
