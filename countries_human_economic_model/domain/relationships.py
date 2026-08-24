"""Declared theory graph and non-causal empirical association tools."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DeclaredRelationship:
    source: str
    target: str
    sign: str
    rationale: str
    kind: str = "declared_theoretical"

    def as_dict(self) -> dict[str, str]:
        return {
            "source": self.source,
            "target": self.target,
            "sign": self.sign,
            "rationale": self.rationale,
            "kind": self.kind,
        }


DECLARED_RELATIONSHIPS = (
    DeclaredRelationship(
        source="fx_depreciation",
        target="headline_inflation_yoy",
        sign="positive",
        rationale="Possible import-price pass-through; magnitude is country- and regime-dependent.",
    ),
    DeclaredRelationship(
        source="food_inflation_yoy",
        target="cost_of_living_pressure",
        sign="positive",
        rationale="Food prices enter the transparent pressure index by construction.",
    ),
    DeclaredRelationship(
        source="housing_cost_burden",
        target="economic_pressure",
        sign="positive",
        rationale="Housing costs reduce disposable resources by construction.",
    ),
    DeclaredRelationship(
        source="real_wage_growth",
        target="economic_pressure",
        sign="negative",
        rationale="Real-wage gains offset purchasing-power pressure by construction.",
    ),
    DeclaredRelationship(
        source="unemployment_rate",
        target="labour_vulnerability",
        sign="positive",
        rationale="Labour-market exclusion raises measured vulnerability by construction.",
    ),
    DeclaredRelationship(
        source="private_credit_to_gdp",
        target="financialization",
        sign="positive",
        rationale="Credit intensity is one descriptive financialization dimension.",
    ),
)


def pearson_correlation(*, left: Sequence[float], right: Sequence[float]) -> float | None:
    if len(left) != len(right) or len(left) < 3:
        return None
    left_mean = statistics.mean(left)
    right_mean = statistics.mean(right)
    numerator = sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right, strict=True))
    denominator = math.sqrt(
        sum((a - left_mean) ** 2 for a in left) * sum((b - right_mean) ** 2 for b in right)
    )
    return None if denominator == 0.0 else numerator / denominator


def lead_lag_correlations(
    *, left: Sequence[float], right: Sequence[float], maximum_lag: int
) -> list[dict[str, Any]]:
    if maximum_lag < 0:
        raise ValueError("maximum_lag cannot be negative")
    results: list[dict[str, Any]] = []
    for lag in range(-maximum_lag, maximum_lag + 1):
        if lag < 0:
            first, second = left[-lag:], right[:lag]
        elif lag > 0:
            first, second = left[:-lag], right[lag:]
        else:
            first, second = left, right
        correlation = pearson_correlation(left=first, right=second)
        results.append(
            {
                "lag": lag,
                "correlation": None if correlation is None else round(correlation, 6),
                "language": "historically co-moved with; this is not a causal estimate",
            }
        )
    return results
