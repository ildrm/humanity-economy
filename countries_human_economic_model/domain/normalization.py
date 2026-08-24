"""Reusable normalization methods with explicit edge-case behavior."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence


def _finite(*, values: Sequence[float]) -> list[float]:
    return [float(value) for value in values if math.isfinite(float(value))]


def zscore(*, value: float, reference: Sequence[float]) -> float:
    values = _finite(values=reference)
    if len(values) < 2:
        return 0.0
    deviation = statistics.stdev(values)
    return 0.0 if deviation == 0.0 else (value - statistics.mean(values)) / deviation


def robust_zscore(*, value: float, reference: Sequence[float]) -> float:
    values = _finite(values=reference)
    if not values:
        return 0.0
    median = statistics.median(values)
    mad = statistics.median(abs(item - median) for item in values)
    return 0.0 if mad == 0.0 else (value - median) / (1.4826 * mad)


def percentile(*, value: float, reference: Sequence[float]) -> float:
    values = sorted(_finite(values=reference))
    if not values:
        return 0.5
    below = sum(item < value for item in values)
    equal = sum(item == value for item in values)
    return (below + 0.5 * equal) / len(values)


def minmax(*, value: float, reference: Sequence[float]) -> float:
    values = _finite(values=reference)
    if not values:
        return 0.5
    low, high = min(values), max(values)
    return 0.5 if high == low else (value - low) / (high - low)


def winsorized_zscore(
    *, value: float, reference: Sequence[float], lower: float = 0.05, upper: float = 0.95
) -> float:
    values = sorted(_finite(values=reference))
    if len(values) < 2:
        return 0.0
    low = values[int((len(values) - 1) * lower)]
    high = values[int((len(values) - 1) * upper)]
    bounded = [min(high, max(low, item)) for item in values]
    return zscore(value=min(high, max(low, value)), reference=bounded)


def distance_from_target(*, value: float, target: float, scale: float) -> float:
    if scale <= 0.0:
        raise ValueError("scale must be positive")
    return (value - target) / scale


def ratio_to_threshold(*, value: float, threshold: float) -> float:
    if threshold == 0.0:
        raise ValueError("threshold cannot be zero")
    return value / threshold


def bounded_signal(*, z_value: float) -> float:
    """Map an unbounded standardized value to [-1, 1]."""
    return math.tanh(z_value / 2.0)


def transform_signal(*, z_value: float, transform: str) -> float:
    bounded = bounded_signal(z_value=z_value)
    if transform == "linear":
        return bounded
    if transform == "positive_only":
        return max(0.0, bounded)
    if transform == "negative_only":
        return max(0.0, -bounded)
    if transform == "absolute":
        return abs(bounded)
    if transform == "squared":
        return math.copysign(bounded * bounded, bounded)
    if transform == "saturation":
        return math.tanh(z_value)
    raise ValueError(f"Unknown transform: {transform}")
