# Image Metadata Toolkit

This project now includes:

- `image_metadata_tool.py`: CLI extractor for image metadata.
- `image_metadata_gui.py`: desktop app with drag-and-drop support.

The tool extracts file metadata, image properties, EXIF/GPS payloads, and a camera-focused summary (make/model/lens/capture date/exposure details/GPS coordinates).

## Requirements

- Python 3.9+
- Pillow (`pip install pillow`)
- Optional for drag-and-drop desktop support: `tkinterdnd2` (`pip install tkinterdnd2`)

## CLI Features

- JSON output (default)
- CSV output (`--format csv`)
- JSON + CSV in one run (`--format both`)
- GeoJSON export for mapped photos (`--geojson-output`)
- Camera-only mode (`--camera-only`) for compact catalog exports
- Aggregate summary (`--summary`) with formats, top cameras, GPS counts, megapixel average, date range
- Duplicate detection (`--detect-duplicates`) based on SHA-256
- Similar-image detection (`--detect-similar`) using perceptual dHash + hamming distance threshold
- Sidecar and related-file discovery (`--related-files`)
- Privacy audit (`--privacy-audit`) for sensitive metadata tags and GPS signals
- Metadata redaction export (`--redact-dir`) to generate stripped copies
- Extension filtering (`--ext jpg png webp`)

## CLI Usage

Extract metadata from one file (JSON to stdout):

```bash
python image_metadata_tool.py .\photo.jpg
```

Recursive folder scan with summary + duplicate detection:

```bash
python image_metadata_tool.py .\images --recursive --summary --detect-duplicates
```

Find perceptually similar images:

```bash
python image_metadata_tool.py .\images --recursive --detect-similar --similarity-threshold 8 --p-hash --summary
```

CSV-only export:

```bash
python image_metadata_tool.py .\images --recursive --format csv --output .\metadata.csv
```

JSON + CSV export in one command:

```bash
python image_metadata_tool.py .\images --recursive --format both --output .\metadata.json --csv-output .\metadata.csv
```

Privacy audit + sidecar discovery:

```bash
python image_metadata_tool.py .\images --recursive --privacy-audit --related-files --summary
```

Create metadata-stripped copies while exporting report:

```bash
python image_metadata_tool.py .\images --recursive --privacy-audit --redact-dir .\redacted --output .\report.json
```

Export GPS-containing images to GeoJSON:

```bash
python image_metadata_tool.py .\images --recursive --geojson-output .\photos.geojson --summary
```

Compact camera catalog export:

```bash
python image_metadata_tool.py .\images --recursive --camera-only --format csv --output .\camera_catalog.csv
```

Limit scanning to specific types:

```bash
python image_metadata_tool.py .\images --recursive --ext jpg jpeg png
```

## Desktop App

Launch:

```bash
python image_metadata_gui.py
```

In the GUI you can:

- Drag and drop image files/folders (when `tkinterdnd2` is installed)
- Add/remove paths manually
- Toggle summary/hash/perceptual hash/duplicates/similar/related/privacy options
- Configure similarity threshold and optional redaction directory
- Export JSON, CSV, and optional GeoJSON
