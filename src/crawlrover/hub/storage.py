"""The interface for footage storage, so local disk can be swapped for a cloud drive."""

from typing import Protocol


class FootageStore(Protocol):
    def save(self, name: str, content: bytes) -> None: ...

    def load(self, name: str) -> bytes: ...

    def names(self) -> list[str]: ...
