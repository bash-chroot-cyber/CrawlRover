"""Detection metrics from the project's evaluation plan."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class DetectionMetrics:
    precision: float
    recall: float
    f1: float


def score(actual: Sequence[bool], predicted: Sequence[bool]) -> DetectionMetrics:
    """Compare predictions with human labels. A ratio with no cases counts as 0."""
    pairs = list(zip(actual, predicted, strict=True))
    true_pos = sum(a and p for a, p in pairs)
    false_pos = sum(p and not a for a, p in pairs)
    false_neg = sum(a and not p for a, p in pairs)

    def ratio(top: int, bottom: int) -> float:
        return top / bottom if bottom else 0.0

    return DetectionMetrics(
        precision=ratio(true_pos, true_pos + false_pos),
        recall=ratio(true_pos, true_pos + false_neg),
        f1=ratio(2 * true_pos, 2 * true_pos + false_pos + false_neg),
    )
