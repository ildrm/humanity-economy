from __future__ import annotations

import datetime as dt

from countries_human_economic_model.domain.entities import (
    Frequency,
    Observation,
    RevisionStatus,
    SourceTier,
)


def observation(
    *,
    metric_id: str,
    value: float,
    release_date: str | None = "2026-08-20",
    source_tier: SourceTier = SourceTier.NATIONAL_OFFICIAL,
    source_type: str = "national_central_bank",
    source_quality: float = 1.0,
    period: str = "2026-07",
    retrieved_at: str | None = "2026-08-20T10:00:00+00:00",
    manual_override: bool = False,
) -> Observation:
    return Observation(
        metric_id=metric_id,
        value=value,
        unit="percent",
        country="xx",
        currency="XXX",
        period=period,
        period_start=None,
        period_end=None,
        frequency=Frequency.MONTHLY,
        release_date=release_date,
        retrieved_at=retrieved_at,
        source_name="Official test source",
        source_url="https://example.org/official",
        source_tier=source_tier,
        source_type=source_type,
        source_quality=source_quality,
        is_official=True,
        is_estimate=False,
        is_seasonally_adjusted=None,
        revision_status=RevisionStatus.FINAL,
        vintage=None,
        manual_override=manual_override,
    )


AS_OF = dt.date(2026, 8, 25)
