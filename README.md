# Image Metadata Toolkit

A Python toolkit for extracting, auditing, comparing, and batch-renaming image metadata. Provides both a feature-rich CLI and a desktop GUI.

## Features

### Extraction
- EXIF, GPS, IPTC, and ICC profile metadata
- Camera summary (make, model, lens, ISO, aperture, focal length, exposure, GPS)
- Embedded thumbnail detection
- JSON, CSV, and GeoJSON output formats

### Analysis
- SHA-256 duplicate detection
- Perceptual hash (dHash) similar-image detection with union-find clustering
- Privacy audit — flags GPS, sensitive EXIF tags, timestamps, with risk scoring
- Metadata integrity checks — detects dimension mismatches, editing software, date anomalies
- Aggregate statistics — format distribution, camera counts, date ranges, megapixel averages

### Actions
- Metadata redaction — strip EXIF while preserving pixel content, ICC profile, and DPI
- Batch rename — template-based renaming from EXIF data with dry-run preview
- Metadata comparison — side-by-side diff between two images
- Sidecar and related-file discovery
- Reverse geocoding — GPS coordinates to place names (optional dependency)

## Requirements

- Python 3.9+
- Pillow >= 10.0

### Optional Dependencies
- `tkinterdnd2` — drag-and-drop support in the GUI
- `reverse_geocoder` — offline reverse geocoding for `--geocode`

## Installation

```bash
pip install -e .
```

With optional dependencies:
```bash
pip install -e ".[gui,geocode,dev]"
```

## CLI Usage

The CLI has three subcommands: `extract` (default), `rename`, and `compare`.

### Extract (default)

```bash
# Basic extraction (JSON to stdout)
image-metadata photo.jpg

# Recursive scan with summary and duplicate detection
image-metadata extract ./images -r --summary --detect-duplicates

# Privacy audit with integrity checks
image-metadata extract ./images -r --privacy-audit --integrity-check --summary

# Find perceptually similar images
image-metadata extract ./images -r --detect-similar --p-hash --similarity-threshold 8 --summary

# CSV export
image-metadata extract ./images -r --format csv -o metadata.csv

# JSON + CSV in one run
image-metadata extract ./images -r --format both -o metadata.json --csv-output metadata.csv

# GeoJSON map export
image-metadata extract ./images -r --geojson-output photos.geojson --summary

# Camera-only compact catalog
image-metadata extract ./images -r --camera-only --format csv -o catalog.csv

# Metadata redaction
image-metadata extract ./images -r --privacy-audit --redact-dir ./redacted -o report.json

# Reverse geocoding (requires reverse_geocoder)
image-metadata extract ./images -r --geocode --summary

# Extension filtering
image-metadata extract ./images -r --ext jpg jpeg png
```

### Rename

```bash
# Preview renames (dry run)
image-metadata rename ./photos --template "{date}_{make}_{model}_{seq}" --dry-run

# Execute renames
image-metadata rename ./photos -r --template "{year}/{month}/{day}/{seq}"

# Available placeholders: {date}, {year}, {month}, {day}, {time}, {make},
# {model}, {camera}, {iso}, {aperture}, {focal}, {width}, {height}, {seq}
```

### Compare

```bash
# Compare metadata between two images
image-metadata compare photo_original.jpg photo_edited.jpg

# Include hash comparison and save to file
image-metadata compare a.jpg b.jpg --hash -o diff.json
```

## Desktop GUI

```bash
python image_metadata_gui.py
```

The GUI supports:
- Drag-and-drop file/folder input (when `tkinterdnd2` is installed)
- All extraction options via checkboxes
- Integrity check toggle
- JSON/CSV/GeoJSON export with save dialogs

## Package Structure

```
src/image_metadata/
├── __init__.py       # Public API re-exports
├── __main__.py       # python -m image_metadata
├── cli.py            # CLI with extract/rename/compare subcommands
├── constants.py      # Extension lists, EXIF field names, IPTC tag map
├── utils.py          # Timestamp parsing, type conversion, file I/O
├── hashing.py        # SHA-256, dHash, Hamming distance
├── discovery.py      # File iteration, extension normalization, sidecar discovery
├── extraction.py     # EXIF/GPS/IPTC/ICC decoding, camera summary, pipeline
├── grouping.py       # Duplicate and similarity clustering (union-find)
├── privacy.py        # Privacy audit, integrity checks, metadata redaction
├── rendering.py      # JSON, CSV, GeoJSON renderers
├── summary.py        # Aggregate statistics builder
├── comparison.py     # Metadata diff between two images
├── rename.py         # Template-based batch renaming
└── geocoding.py      # Optional reverse geocoding
```

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run tests with coverage
pytest --cov=image_metadata --cov-report=term-missing
```

## License

MIT
