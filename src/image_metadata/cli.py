"""Command-line interface with ``extract``, ``rename``, and ``compare`` subcommands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .comparison import compare_metadata
from .discovery import normalize_extensions
from .extraction import collect_metadata
from .geocoding import add_place_names, is_available as geocoding_available
from .rendering import render_csv, render_geojson, render_json
from .rename import execute_renames, plan_renames
from .utils import derive_csv_path, write_text


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser with subcommands."""
    parser = argparse.ArgumentParser(
        prog="image-metadata",
        description="Extract, audit, compare, and batch-rename image metadata.",
    )
    subparsers = parser.add_subparsers(dest="command")

    # -- extract (default) ---------------------------------------------------
    extract_parser = subparsers.add_parser(
        "extract",
        help="Extract metadata from images (default when no subcommand given).",
    )
    _add_extract_args(extract_parser)

    # -- rename --------------------------------------------------------------
    rename_parser = subparsers.add_parser(
        "rename",
        help="Batch-rename images using an EXIF-driven template.",
    )
    rename_parser.add_argument(
        "inputs", nargs="+", help="Image file(s) or directory path(s)."
    )
    rename_parser.add_argument(
        "--template",
        default="{date}_{make}_{model}_{seq}",
        help='Rename template. Placeholders: {date}, {year}, {month}, {day}, '
             '{time}, {make}, {model}, {camera}, {iso}, {aperture}, {focal}, '
             '{width}, {height}, {seq}, {ext}. Default: "{date}_{make}_{model}_{seq}"',
    )
    rename_parser.add_argument(
        "-r", "--recursive", action="store_true",
        help="Recursively scan directories.",
    )
    rename_parser.add_argument(
        "--ext", nargs="+", help="Extension filter.",
    )
    rename_parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview renames without modifying files.",
    )
    rename_parser.add_argument(
        "--move", action="store_true",
        help="Allow cross-directory moves (default: rename in-place).",
    )

    # -- compare -------------------------------------------------------------
    compare_parser = subparsers.add_parser(
        "compare",
        help="Compare metadata between two images.",
    )
    compare_parser.add_argument("file_a", help="First image file.")
    compare_parser.add_argument("file_b", help="Second image file.")
    compare_parser.add_argument(
        "--hash", action="store_true", help="Include SHA-256 hash in comparison.",
    )
    compare_parser.add_argument(
        "-o", "--output", help="Write JSON diff to a file instead of stdout.",
    )

    return parser


def _add_extract_args(parser: argparse.ArgumentParser) -> None:
    """Add extraction-specific CLI arguments to *parser*."""
    parser.add_argument(
        "inputs", nargs="+",
        help="Image file path(s), directory path(s), or a mix of both.",
    )
    parser.add_argument(
        "-r", "--recursive", action="store_true",
        help="Recursively scan directories for image files.",
    )
    parser.add_argument(
        "--hash", action="store_true",
        help="Include SHA-256 hash for each image file.",
    )
    parser.add_argument(
        "--camera-only", action="store_true",
        help="Emit focused camera summary fields and omit raw EXIF/GPS payloads.",
    )
    parser.add_argument(
        "--summary", action="store_true",
        help="Include aggregate statistics across the processed image set.",
    )
    parser.add_argument(
        "--detect-duplicates", action="store_true",
        help="Group files with matching SHA-256 hashes.",
    )
    parser.add_argument(
        "--p-hash", action="store_true",
        help="Include perceptual hash (dHash) for each image.",
    )
    parser.add_argument(
        "--detect-similar", action="store_true",
        help="Group perceptually similar images using dHash hamming distance.",
    )
    parser.add_argument(
        "--similarity-threshold", type=int, default=8,
        help="Max dHash hamming distance to treat images as similar. Default: 8",
    )
    parser.add_argument(
        "--related-files", action="store_true",
        help="Discover related files and sidecars in the same folder.",
    )
    parser.add_argument(
        "--privacy-audit", action="store_true",
        help="Include a privacy-focused audit of potentially sensitive metadata.",
    )
    parser.add_argument(
        "--integrity-check", action="store_true",
        help="Cross-check metadata for internal consistency (tampering indicators).",
    )
    parser.add_argument(
        "--geocode", action="store_true",
        help="Add reverse-geocoded place names to GPS-tagged images (requires reverse_geocoder).",
    )
    parser.add_argument(
        "--redact-dir",
        help="Write metadata-stripped copies into this directory.",
    )
    parser.add_argument(
        "--geojson-output",
        help="Optional GeoJSON output path for files with GPS coordinates.",
    )
    parser.add_argument(
        "--ext", nargs="+",
        help="Optional extension filter, for example: --ext jpg png webp",
    )
    parser.add_argument(
        "--format", choices=("json", "csv", "both"), default="json",
        dest="output_format",
        help="Output format. Default: json",
    )
    parser.add_argument(
        "-o", "--output",
        help="Output path (JSON for json/both, CSV for csv-only).",
    )
    parser.add_argument(
        "--csv-output",
        help="Optional CSV output path when --format is csv or both.",
    )


def _run_extract(args: argparse.Namespace) -> int:
    """Execute the ``extract`` subcommand."""
    if args.similarity_threshold < 0:
        print("--similarity-threshold must be >= 0", file=sys.stderr)
        return 1

    extensions = normalize_extensions(args.ext)

    output, exit_code = collect_metadata(
        inputs=args.inputs,
        recursive=args.recursive,
        include_hash=args.hash,
        camera_only=args.camera_only,
        include_summary=args.summary,
        detect_duplicates=args.detect_duplicates,
        include_perceptual_hash=args.p_hash,
        detect_similar=args.detect_similar,
        similarity_threshold=args.similarity_threshold,
        include_related_files=args.related_files,
        include_privacy_audit=args.privacy_audit,
        include_integrity=args.integrity_check,
        redact_dir=args.redact_dir,
        allowed_extensions=extensions,
    )

    # Optional reverse geocoding
    if args.geocode:
        if geocoding_available():
            add_place_names(output["results"])
        else:
            print(
                "Warning: reverse_geocoder not installed. "
                "Run 'pip install reverse_geocoder' to enable --geocode.",
                file=sys.stderr,
            )

    if args.output_format in {"json", "both"}:
        json_content = render_json(output)
        if args.output:
            write_text(args.output, json_content)
        else:
            print(json_content, end="")

    if args.output_format in {"csv", "both"}:
        csv_content = render_csv(output["results"])
        csv_target: str | None = args.csv_output
        if args.output_format == "csv" and args.output and not csv_target:
            csv_target = args.output
        elif args.output_format == "both" and not csv_target:
            csv_target = derive_csv_path(args.output, args.csv_output)

        if csv_target:
            written_path = write_text(csv_target, csv_content)
            if args.output_format == "both" and not args.csv_output and not args.output:
                print(f"CSV written to {written_path.resolve()}", file=sys.stderr)
        else:
            print(csv_content, end="")

    if args.geojson_output:
        geojson_content = render_geojson(output["results"])
        write_text(args.geojson_output, geojson_content)

    return exit_code


def _run_rename(args: argparse.Namespace) -> int:
    """Execute the ``rename`` subcommand."""
    extensions = normalize_extensions(args.ext)

    operations = plan_renames(
        inputs=args.inputs,
        template=args.template,
        recursive=args.recursive,
        allowed_extensions=extensions,
    )

    if not operations:
        print("No images found to rename.", file=sys.stderr)
        return 1

    if args.dry_run:
        print(json.dumps(operations, indent=2))
        return 0

    completed = execute_renames(operations, move=args.move)
    print(f"Renamed {len(completed)} / {len(operations)} file(s).")
    return 0 if len(completed) == len(operations) else 1


def _run_compare(args: argparse.Namespace) -> int:
    """Execute the ``compare`` subcommand."""
    try:
        diff = compare_metadata(args.file_a, args.file_b, include_hash=args.hash)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    json_output = json.dumps(diff, indent=2, ensure_ascii=True) + "\n"
    if args.output:
        write_text(args.output, json_output)
    else:
        print(json_output, end="")
    return 0


def main() -> int:
    """CLI entry point.

    Supports both ``image-metadata extract photo.jpg`` and bare
    ``image-metadata photo.jpg`` (implicit extract).
    """
    # First, check if argv[1] looks like a known subcommand.
    known_commands = {"extract", "rename", "compare"}
    raw_args = sys.argv[1:]

    if not raw_args or raw_args[0] not in known_commands:
        # Treat bare invocation as implicit "extract"
        extract_parser = argparse.ArgumentParser(
            prog="image-metadata",
            description="Extract metadata from image files.",
        )
        _add_extract_args(extract_parser)
        args = extract_parser.parse_args(raw_args)
        args.command = "extract"
    else:
        parser = build_parser()
        args = parser.parse_args(raw_args)

    if args.command == "extract":
        return _run_extract(args)
    elif args.command == "rename":
        return _run_rename(args)
    elif args.command == "compare":
        return _run_compare(args)
    else:
        build_parser().print_help()
        return 1
