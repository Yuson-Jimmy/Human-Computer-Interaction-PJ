"""Identifier normalization."""


def normalize_identifier(value: str) -> str:
    normalized = value.strip().casefold()
    if not normalized:
        raise ValueError("identifier must not be blank")
    return normalized
