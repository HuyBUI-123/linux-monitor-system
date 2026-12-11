"""Small shared helpers."""

from typing import Optional


def read_int(path: str) -> Optional[int]:
    """Read a single integer from a sysfs file.

    Returns None on any failure (missing file, permission denied, garbage
    content) so callers can degrade gracefully instead of crashing.
    """
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None