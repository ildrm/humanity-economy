"""Transparent macro regime classification; labels are not probabilities."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from countries_human_economic_model.domain.entities import Observation


def classify_regime(
    *, observations: Mapping[str, Observation], inflation_target: float | None
) -> dict[str, Any]:
    inflation = observations.get("headline_inflation_yoy")
    growth = observations.get("real_gdp_growth")
    unemployment = observations.get("unemployment_rate")
    if inflation is None or growth is None:
        return {
            "name": "INSUFFICIENT_EVIDENCE",
            "confidence": 0.0,
            "explanation": "Inflation and real-activity evidence are both required.",
            "dimensions": {},
        }
    target = inflation_target if inflation_target is not None else 2.0
    high_inflation = inflation.value > target + 2.0
    weak_growth = growth.value < 0.5
    contraction = growth.value < 0.0
    labour_weak = unemployment is not None and unemployment.value > 8.0
    if high_inflation and weak_growth and labour_weak:
        name = "STAGFLATION"
    elif high_inflation and growth.value >= 2.0:
        name = "INFLATIONARY_EXPANSION"
    elif contraction and inflation.value < target - 1.0:
        name = "DEFLATIONARY_RECESSION"
    elif contraction:
        name = "ORDINARY_RECESSION"
    elif weak_growth:
        name = "STAGNATION"
    else:
        name = "NORMAL_EXPANSION"
    evidence_count = 2 + int(unemployment is not None)
    return {
        "name": name,
        "confidence": round(0.55 + 0.12 * evidence_count, 4),
        "explanation": (
            f"Rule-based joint reading of inflation ({inflation.value:g}%), "
            f"growth ({growth.value:g}%)"
            + (f", and unemployment ({unemployment.value:g}%)." if unemployment else ".")
        ),
        "dimensions": {
            "inflationary_pressure": high_inflation,
            "weak_growth": weak_growth,
            "labour_slack": labour_weak if unemployment is not None else None,
        },
    }
