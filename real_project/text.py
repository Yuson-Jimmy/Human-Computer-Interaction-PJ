"""Text normalization helpers."""


def normalize_whitespace(value: str) -> str:
    """Collapse repeated whitespace and trim both ends."""
    return " ".join(value.split())
