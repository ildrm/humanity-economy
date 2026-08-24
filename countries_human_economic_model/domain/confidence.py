"""Evidence confidence and data-quality policies, separate from economic scores."""

from __future__ import annotations

import datetime as dt
import math
import statistics
from collections.abc import Mapping, Sequence

from countries_human_economic_model.domain.entities import (
    Frequency,
    MeasurementClass,
    Observation,
    SourceTier,
)

SOURCE_FACTORS = {
    SourceTier.NATIONAL_OFFICIAL: 1.00,
    SourceTier.SUPRANATIONAL_OFFICIAL: 0.96,
    SourceTier.INTERNATIONAL_OFFICIAL: 0.90,
    SourceTier.MANUAL_VERIFIED: 0.98,
    SourceTier.SEED: 0.68,
}

HALF_LIFE_DAYS = {
    Frequency.DAILY: 14,
    Frequency.WEEKLY: 45,
    Frequency.MONTHLY: 120,
    Frequency.QUARTERLY: 270,
    Frequency.ANNUAL: 730,
    Frequency.EVENT: 365,
    Frequency.IRREGULAR: 365,
}

METHOD_FACTORS = {
    MeasurementClass.DIRECT: 0.98,
    MeasurementClass.DERIVED: 0.90,
    MeasurementClass.LATENT: 0.82,
    MeasurementClass.NORMATIVE_PROXY: 0.70,
    MeasurementClass.RISK_ESTIMATE: 0.78,
    MeasurementClass.STRUCTURAL: 0.84,
}


def clamp01(*, value: float) -> float:
    return min(1.0, max(0.0, value))


def freshness_factor(*, observation: Observation, as_of: dt.date) -> float:
    reference = observation.parsed_release_date or observation.effective_period_end
    if reference is None:
        return 0.55
    age_days = max(0, (as_of - reference).days)
    half_life = HALF_LIFE_DAYS[observation.frequency]
    return 0.5 ** (age_days / half_life)


def observation_confidence(*, observation: Observation, as_of: dt.date) -> float:
    source = SOURCE_FACTORS[observation.source_tier]
    freshness = freshness_factor(observation=observation, as_of=as_of)
    estimate = 0.82 if observation.is_estimate else 1.0
    unknown_release = 0.82 if observation.release_date is None else 1.0
    return clamp01(
        value=observation.source_quality * source * freshness * estimate * unknown_release
    )


def concordance_factor(*, directed_signals: Sequence[float]) -> float:
    values = [float(value) for value in directed_signals if math.isfinite(float(value))]
    if len(values) < 2:
        return 0.75
    dispersion = statistics.pstdev(values)
    return clamp01(value=1.0 - min(0.45, dispersion * 0.35))


def concept_confidence(
    *,
    observations: Mapping[str, Observation],
    weights: Mapping[str, float],
    coverage: float,
    directed_signals: Sequence[float],
    measurement_class: MeasurementClass,
    historical_depth: int,
    as_of: dt.date,
) -> float:
    available_weight = sum(weights.get(metric, 0.0) for metric in observations)
    if available_weight <= 0.0:
        return 0.0
    evidence = (
        sum(
            weights.get(metric, 0.0) * observation_confidence(observation=observation, as_of=as_of)
            for metric, observation in observations.items()
        )
        / available_weight
    )
    depth = min(1.0, 0.65 + 0.035 * historical_depth)
    agreement = concordance_factor(directed_signals=directed_signals)
    method = METHOD_FACTORS[measurement_class]
    return clamp01(
        value=(0.40 * evidence + 0.25 * coverage + 0.15 * agreement + 0.10 * depth + 0.10 * method)
        * method
    )


def data_quality(
    *,
    observations: Mapping[str, Observation],
    feature_universe: Sequence[str],
    historical_depth: int,
    as_of: dt.date,
) -> dict[str, float | str]:
    if not feature_universe:
        return {"score": 0.0, "status": "UNAVAILABLE"}
    observed = [item for metric, item in observations.items() if metric in feature_universe]
    coverage = len(observed) / len(set(feature_universe))
    authority = (
        statistics.mean(SOURCE_FACTORS[item.source_tier] for item in observed) if observed else 0.0
    )
    freshness = (
        statistics.mean(freshness_factor(observation=item, as_of=as_of) for item in observed)
        if observed
        else 0.0
    )
    frequency = (
        statistics.mean(
            1.0 if item.frequency is not Frequency.IRREGULAR else 0.6 for item in observed
        )
        if observed
        else 0.0
    )
    revision = (
        statistics.mean(
            0.75 if item.revision_status.value == "unknown" else 1.0 for item in observed
        )
        if observed
        else 0.0
    )
    depth = min(1.0, historical_depth / 10.0)
    score = 100.0 * (
        0.30 * coverage
        + 0.22 * authority
        + 0.20 * freshness
        + 0.10 * frequency
        + 0.08 * revision
        + 0.10 * depth
    )
    status = "HIGH" if score >= 75.0 else "MODERATE" if score >= 50.0 else "LIMITED"
    return {
        "score": round(score, 2),
        "status": status,
        "coverage": round(coverage, 4),
        "source_authority": round(authority, 4),
        "freshness": round(freshness, 4),
        "frequency_suitability": round(frequency, 4),
        "revision_quality": round(revision, 4),
        "historical_depth": historical_depth,
    }
