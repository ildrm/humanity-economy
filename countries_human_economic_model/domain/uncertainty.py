"""Deterministic score-sensitivity and robustness analysis."""

from __future__ import annotations

import random
from collections.abc import Sequence

from countries_human_economic_model.domain.entities import SensitivityInterval


def _quantile(*, values: Sequence[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("Cannot calculate a quantile from no values")
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def score_from_components(*, signals: Sequence[float], weights: Sequence[float]) -> float:
    total = sum(weights)
    if total <= 0.0:
        raise ValueError("At least one positive weight is required")
    raw = sum(signal * weight for signal, weight in zip(signals, weights, strict=True)) / total
    return min(100.0, max(0.0, 50.0 + 50.0 * raw))


def sensitivity_analysis(
    *,
    signals: Sequence[float],
    weights: Sequence[float],
    confidences: Sequence[float],
    seed: int,
    iterations: int,
) -> SensitivityInterval:
    if not signals or len(signals) != len(weights) or len(signals) != len(confidences):
        raise ValueError("Sensitivity inputs must be non-empty and equal length")
    if iterations < 50:
        raise ValueError("At least 50 sensitivity iterations are required")
    generator = random.Random(seed)
    draws: list[float] = []
    for _ in range(iterations):
        varied_weights = [max(0.001, weight * generator.uniform(0.82, 1.18)) for weight in weights]
        varied_signals = [
            min(1.0, max(-1.0, signal + generator.gauss(0.0, 0.16 * (1.05 - confidence))))
            for signal, confidence in zip(signals, confidences, strict=True)
        ]
        draws.append(score_from_components(signals=varied_signals, weights=varied_weights))
    return SensitivityInterval(
        median=_quantile(values=draws, probability=0.50),
        p05=_quantile(values=draws, probability=0.05),
        p25=_quantile(values=draws, probability=0.25),
        p75=_quantile(values=draws, probability=0.75),
        p95=_quantile(values=draws, probability=0.95),
    )


def robustness_label(
    *, signals: Sequence[float], weights: Sequence[float], interval: SensitivityInterval
) -> str:
    baseline = score_from_components(signals=signals, weights=weights)
    equal = score_from_components(signals=signals, weights=[1.0] * len(signals))
    exclusions = [
        score_from_components(
            signals=[value for index, value in enumerate(signals) if index != excluded],
            weights=[value for index, value in enumerate(weights) if index != excluded],
        )
        for excluded in range(len(signals))
        if len(signals) > 1
    ]
    spread = max([baseline, equal, interval.p95, *exclusions]) - min(
        [baseline, equal, interval.p05, *exclusions]
    )
    return "HIGH" if spread <= 12.0 else "MODERATE" if spread <= 24.0 else "LOW"
