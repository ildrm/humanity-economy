"""Immutable domain values for evidence and model results."""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any


class MeasurementClass(StrEnum):
    DIRECT = "DIRECT"
    DERIVED = "DERIVED"
    LATENT = "LATENT"
    NORMATIVE_PROXY = "NORMATIVE_PROXY"
    RISK_ESTIMATE = "RISK_ESTIMATE"
    STRUCTURAL = "STRUCTURAL"


class EvidenceStatus(StrEnum):
    DIRECTLY_MEASURED = "DIRECTLY_MEASURED"
    STRONGLY_DERIVED = "STRONGLY_DERIVED"
    MODEL_ESTIMATED = "MODEL_ESTIMATED"
    PROXY_ESTIMATE = "PROXY_ESTIMATE"
    WEAK_EVIDENCE = "WEAK_EVIDENCE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNAVAILABLE = "UNAVAILABLE"


class SourceTier(StrEnum):
    NATIONAL_OFFICIAL = "NATIONAL_OFFICIAL"
    SUPRANATIONAL_OFFICIAL = "SUPRANATIONAL_OFFICIAL"
    INTERNATIONAL_OFFICIAL = "INTERNATIONAL_OFFICIAL"
    MANUAL_VERIFIED = "MANUAL_VERIFIED"
    SEED = "SEED"


class Frequency(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"
    EVENT = "event"
    IRREGULAR = "irregular"


class RevisionStatus(StrEnum):
    PRELIMINARY = "preliminary"
    REVISED = "revised"
    FINAL = "final"
    UNKNOWN = "unknown"


class ConceptDirection(StrEnum):
    HIGHER_IS_WORSE = "higher_is_worse"
    HIGHER_IS_BETTER = "higher_is_better"
    DESCRIPTIVE = "descriptive"


def _parse_date(*, value: str | None, field_name: str) -> dt.date | None:
    if value is None:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO date: {value}") from exc


def period_end_date(*, period: str | None) -> dt.date | None:
    """Return the real period end without pretending it is a release date."""
    if period is None:
        return None
    text = str(period)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return dt.date.fromisoformat(text)
    if re.fullmatch(r"\d{4}-\d{2}", text):
        year, month = (int(part) for part in text.split("-"))
        next_month = dt.date(year + (month == 12), month % 12 + 1, 1)
        return next_month - dt.timedelta(days=1)
    if re.fullmatch(r"\d{4}", text):
        return dt.date(int(text), 12, 31)
    match = re.fullmatch(r"(\d{4})-Q([1-4])", text, flags=re.IGNORECASE)
    if match:
        year, quarter = (int(part) for part in match.groups())
        month = quarter * 3
        next_month = dt.date(year + (month == 12), month % 12 + 1, 1)
        return next_month - dt.timedelta(days=1)
    return None


@dataclass(frozen=True, slots=True)
class Observation:
    metric_id: str
    value: float
    unit: str
    country: str
    currency: str | None
    period: str
    period_start: str | None
    period_end: str | None
    frequency: Frequency
    release_date: str | None
    retrieved_at: str | None
    source_name: str
    source_url: str
    source_tier: SourceTier
    source_type: str
    source_quality: float
    is_official: bool
    is_estimate: bool
    is_seasonally_adjusted: bool | None
    revision_status: RevisionStatus
    vintage: str | None
    notes: str | None = None
    manual_override: bool = False

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", self.metric_id):
            raise ValueError(f"Invalid metric_id: {self.metric_id}")
        if isinstance(self.value, bool) or not math.isfinite(float(self.value)):
            raise ValueError(f"{self.metric_id} must have a finite numeric value")
        if not self.unit.strip():
            raise ValueError("Observation unit cannot be empty")
        if not self.country.strip() or not self.source_name.strip() or not self.source_url.strip():
            raise ValueError("Observation country and source metadata cannot be empty")
        if not 0.0 <= self.source_quality <= 1.0:
            raise ValueError("source_quality must be within [0, 1]")
        start = _parse_date(value=self.period_start, field_name="period_start")
        end = _parse_date(value=self.period_end, field_name="period_end")
        release = _parse_date(value=self.release_date, field_name="release_date")
        if self.retrieved_at is not None:
            try:
                dt.datetime.fromisoformat(self.retrieved_at)
            except ValueError as exc:
                raise ValueError("retrieved_at must be an ISO datetime") from exc
        if start and end and start > end:
            raise ValueError("period_start cannot be after period_end")
        if release and end and release < end - dt.timedelta(days=370):
            raise ValueError("release_date is implausibly earlier than period_end")
        if "percent" in self.unit.lower() and abs(self.value) > 100_000:
            raise ValueError(f"Implausible percentage for {self.metric_id}")

    @property
    def effective_period_end(self) -> dt.date | None:
        return _parse_date(value=self.period_end, field_name="period_end") or period_end_date(
            period=self.period
        )

    @property
    def parsed_release_date(self) -> dt.date | None:
        return _parse_date(value=self.release_date, field_name="release_date")

    @property
    def parsed_retrieved_at(self) -> dt.datetime | None:
        return dt.datetime.fromisoformat(self.retrieved_at) if self.retrieved_at else None

    def visible_as_of(self, *, as_of: dt.date) -> bool:
        """Apply strict point-in-time visibility without inventing publication dates."""
        release = self.parsed_release_date
        if release is not None:
            return release <= as_of
        retrieved = self.parsed_retrieved_at
        if retrieved is not None:
            retrieval_date = retrieved.date()
            period_end = self.effective_period_end
            return retrieval_date <= as_of and (period_end is None or period_end <= as_of)
        return False

    def as_dict(self) -> dict[str, Any]:
        return {
            "metric_id": self.metric_id,
            "value": self.value,
            "unit": self.unit,
            "country": self.country,
            "currency": self.currency,
            "period": self.period,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "frequency": self.frequency.value,
            "release_date": self.release_date,
            "retrieved_at": self.retrieved_at,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "source_tier": self.source_tier.value,
            "source_type": self.source_type,
            "source_quality": self.source_quality,
            "is_official": self.is_official,
            "is_estimate": self.is_estimate,
            "is_seasonally_adjusted": self.is_seasonally_adjusted,
            "revision_status": self.revision_status.value,
            "vintage": self.vintage,
            "notes": self.notes,
            "manual_override": self.manual_override,
        }


@dataclass(frozen=True, slots=True)
class FeatureDefinition:
    id: str
    label: str
    unit: str
    neutral: float
    scale: float
    description: str
    preferred_frequency: Frequency
    valid_min: float | None = None
    valid_max: float | None = None


@dataclass(frozen=True, slots=True)
class ConceptInput:
    feature_id: str
    weight: float
    direction: int
    transform: str = "linear"

    def __post_init__(self) -> None:
        if self.weight <= 0.0 or not math.isfinite(self.weight):
            raise ValueError("Concept input weights must be finite and positive")
        if self.direction not in {-1, 1}:
            raise ValueError("Concept input direction must be -1 or +1")


@dataclass(frozen=True, slots=True)
class ConceptDefinition:
    id: str
    label: str
    description: str
    category: str
    measurement_class: MeasurementClass
    direction: ConceptDirection
    required_features: tuple[str, ...]
    optional_features: tuple[str, ...]
    minimum_evidence: int
    minimum_coverage: float
    normalization_method: str
    aggregation_method: str
    inputs: tuple[ConceptInput, ...]
    output_scale: str
    interpretation_thresholds: tuple[float, ...]
    uncertainty_method: str
    claim_language: str
    limitations: tuple[str, ...]
    weight_basis: str
    weight_version: str


@dataclass(frozen=True, slots=True)
class Driver:
    feature_id: str
    raw_value: float
    unit: str
    normalized_value: float
    direction: int
    base_weight: float
    effective_weight: float
    contribution: float
    source_ids: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "feature_id": self.feature_id,
            "raw_value": round(self.raw_value, 6),
            "unit": self.unit,
            "normalized_value": round(self.normalized_value, 6),
            "direction": self.direction,
            "base_weight": round(self.base_weight, 6),
            "effective_weight": round(self.effective_weight, 6),
            "contribution": round(self.contribution, 6),
            "source_ids": list(self.source_ids),
        }


@dataclass(frozen=True, slots=True)
class SensitivityInterval:
    median: float
    p05: float
    p25: float
    p75: float
    p95: float

    def as_dict(self) -> dict[str, float]:
        return {
            name: round(getattr(self, name), 2) for name in ("median", "p05", "p25", "p75", "p95")
        }


@dataclass(frozen=True, slots=True)
class ConceptResult:
    id: str
    label: str
    value: float | None
    unit: str | None
    score: float | None
    raw_score: float | None
    measurement_class: MeasurementClass
    evidence_status: EvidenceStatus
    confidence: float
    coverage: float
    sensitivity_interval: SensitivityInterval | None
    robustness: str
    category: str
    direction: ConceptDirection
    interpretation: str
    drivers: tuple[Driver, ...]
    method: str
    source_ids: tuple[str, ...]
    limitations: tuple[str, ...]
    warnings: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "value": None if self.value is None else round(self.value, 6),
            "unit": self.unit,
            "score": None if self.score is None else round(self.score, 2),
            "raw_score": None if self.raw_score is None else round(self.raw_score, 6),
            "measurement_class": self.measurement_class.value,
            "evidence_status": self.evidence_status.value,
            "confidence": round(self.confidence, 4),
            "coverage": round(self.coverage, 4),
            "sensitivity_interval": (
                self.sensitivity_interval.as_dict() if self.sensitivity_interval else None
            ),
            "robustness": self.robustness,
            "category": self.category,
            "direction": self.direction.value,
            "interpretation": self.interpretation,
            "drivers": [driver.as_dict() for driver in self.drivers],
            "components": [driver.feature_id for driver in self.drivers],
            "method": self.method,
            "sources": list(self.source_ids),
            "limitations": list(self.limitations),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class CountryConfig:
    key: str
    iso2: str
    iso3: str
    name: str
    currency: str
    central_bank: str
    monetary_framework: str
    inflation_target: float | None
    inflation_target_note: str
    euro_area: bool
    aliases: tuple[str, ...] = ()
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class SourceHealth:
    source_id: str
    success: bool
    cache_used: bool
    fallback_used: bool
    last_success: str | None
    http_status: int | None
    parser_warning: str | None
    staleness_days: int | None
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "success": self.success,
            "cache_used": self.cache_used,
            "fallback_used": self.fallback_used,
            "last_success": self.last_success,
            "http_status": self.http_status,
            "parser_warning": self.parser_warning,
            "staleness_days": self.staleness_days,
            "error": self.error,
        }
