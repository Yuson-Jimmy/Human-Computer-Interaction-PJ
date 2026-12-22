"""A tiny in-memory key-value store."""


class Store:
    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    def put(self, key: str, value: str) -> None:
        if not key:
            raise ValueError("key must not be empty")
        self._values[key] = value

    def get(self, key: str) -> str | None:
        return self._values.get(key)
