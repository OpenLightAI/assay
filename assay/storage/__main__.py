"""CLI entry point for `python -m assay.storage`."""

from assay.storage.cloud_store import _cli

if __name__ == "__main__":
    raise SystemExit(_cli())
