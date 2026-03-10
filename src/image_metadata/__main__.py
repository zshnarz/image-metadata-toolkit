"""Allow running the package as ``python -m image_metadata``."""

from .cli import main

raise SystemExit(main())
