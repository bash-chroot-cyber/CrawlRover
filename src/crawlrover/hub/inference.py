"""The interface every inspection model implements."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Finding:
    """A possible problem for a person to review, not a diagnosis."""

    label: str  # For example "water_stain", the first target.
    confidence: float  # 0 to 1


class Detector(Protocol):
    def detect(self, image: bytes) -> list[Finding]:
        """Return the findings in one encoded (JPEG) frame."""
        ...
