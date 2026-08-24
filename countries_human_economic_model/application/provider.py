"""Country-provider port used by application services."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Protocol

from countries_human_economic_model.domain.entities import (
    CountryConfig,
    Observation,
    SourceHealth,
)


@dataclass(frozen=True, slots=True)
class FetchOptions:
    as_of: dt.date
    central_bank_only: bool
    offline: bool
    debug: bool
    timeout_seconds: float
    retry_count: int
    cache_dir: str
    refresh_cache: bool
    use_seed: bool
    history_start: dt.date | None


@dataclass(frozen=True, slots=True)
class FetchBundle:
    observations: tuple[Observation, ...]
    source_health: tuple[SourceHealth, ...]
    warnings: tuple[str, ...]


class FetchEvidence(Protocol):
    def __call__(self, *, options: FetchOptions) -> FetchBundle: ...


@dataclass(frozen=True, slots=True)
class CountryProvider:
    config: CountryConfig
    seed_observations: tuple[Observation, ...]
    fetch_evidence: FetchEvidence
