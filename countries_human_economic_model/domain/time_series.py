"""Frequency-aware reusable time-series transformations."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

PERIODS_PER_YEAR = {"monthly": 12, "quarterly": 4, "annual": 1}


def rate_of_change(*, current: float, previous: float) -> float | None:
    return None if previous == 0.0 else 100.0 * (current / previous - 1.0)


def year_over_year(*, values: Sequence[float], frequency: str) -> list[float | None]:
    if frequency not in PERIODS_PER_YEAR:
        raise ValueError("YoY requires monthly, quarterly, or annual frequency")
    lag = PERIODS_PER_YEAR[frequency]
    return [None] * lag + [
        rate_of_change(current=values[i], previous=values[i - lag]) for i in range(lag, len(values))
    ]


def period_growth(*, values: Sequence[float]) -> list[float | None]:
    return [None] + [
        rate_of_change(current=values[i], previous=values[i - 1]) for i in range(1, len(values))
    ]


def annualized_growth(*, period_rate_percent: float, periods_per_year: int) -> float:
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    return 100.0 * ((1.0 + period_rate_percent / 100.0) ** periods_per_year - 1.0)


def rolling_mean(*, values: Sequence[float], window: int) -> list[float | None]:
    if window <= 0:
        raise ValueError("window must be positive")
    return [
        None if index + 1 < window else statistics.mean(values[index + 1 - window : index + 1])
        for index in range(len(values))
    ]


def rolling_median(*, values: Sequence[float], window: int) -> list[float | None]:
    if window <= 0:
        raise ValueError("window must be positive")
    return [
        None if index + 1 < window else statistics.median(values[index + 1 - window : index + 1])
        for index in range(len(values))
    ]


def rolling_volatility(*, values: Sequence[float], window: int) -> list[float | None]:
    if window < 2:
        raise ValueError("volatility window must be at least two")
    return [
        None if index + 1 < window else statistics.stdev(values[index + 1 - window : index + 1])
        for index in range(len(values))
    ]


def linear_trend(*, values: Sequence[float]) -> float | None:
    if len(values) < 2:
        return None
    x_mean = (len(values) - 1) / 2.0
    y_mean = statistics.mean(values)
    denominator = sum((index - x_mean) ** 2 for index in range(len(values)))
    return (
        sum((index - x_mean) * (value - y_mean) for index, value in enumerate(values)) / denominator
    )


def acceleration(*, values: Sequence[float]) -> list[float | None]:
    changes = period_growth(values=values)
    result: list[float | None] = [None, None]
    for index in range(2, len(values)):
        left, right = changes[index - 1], changes[index]
        result.append(None if left is None or right is None else right - left)
    return result[: len(values)]


def drawdown(*, values: Sequence[float]) -> list[float]:
    maximum = -math.inf
    result: list[float] = []
    for value in values:
        maximum = max(maximum, value)
        result.append(0.0 if maximum == 0.0 else 100.0 * (value / maximum - 1.0))
    return result
