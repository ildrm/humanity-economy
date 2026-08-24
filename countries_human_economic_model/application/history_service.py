"""Point-in-time concept-history reconstruction helpers."""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from countries_human_economic_model.domain.aggregation import estimate_concept
from countries_human_economic_model.domain.entities import ConceptDefinition, Observation


def concept_history(
    *,
    definition: ConceptDefinition,
    observations: Sequence[Observation],
    target_overrides: Mapping[str, float],
    start: dt.date,
    end: dt.date,
    random_seed: int,
    sensitivity_iterations: int,
) -> list[dict[str, Any]]:
    if start > end:
        raise ValueError("History start cannot be after end")
    release_dates = sorted(
        {
            item.parsed_release_date
            for item in observations
            if item.parsed_release_date is not None and start <= item.parsed_release_date <= end
        }
    )
    rows: list[dict[str, Any]] = []
    for as_of in release_dates:
        visible = [item for item in observations if item.visible_as_of(as_of=as_of)]
        grouped: dict[str, list[Observation]] = defaultdict(list)
        for item in visible:
            grouped[item.metric_id].append(item)
        selected = {
            metric: max(
                items,
                key=lambda item: (
                    item.effective_period_end or item.parsed_release_date or dt.date.min
                ),
            )
            for metric, items in grouped.items()
        }
        result = estimate_concept(
            definition=definition,
            observations=selected,
            histories={metric: tuple(items) for metric, items in grouped.items()},
            target_overrides=target_overrides,
            as_of=as_of,
            random_seed=random_seed,
            sensitivity_iterations=sensitivity_iterations,
        )
        rows.append({"as_of": as_of.isoformat(), **result.as_dict()})
    return rows
