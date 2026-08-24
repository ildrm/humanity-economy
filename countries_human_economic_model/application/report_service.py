"""One-country evidence merge, feature construction, and report use case."""

from __future__ import annotations

import datetime as dt
import math
import statistics
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from countries_human_economic_model.application.history_service import concept_history
from countries_human_economic_model.application.provider import CountryProvider, FetchOptions
from countries_human_economic_model.domain.aggregation import estimate_concept
from countries_human_economic_model.domain.concepts import CONCEPTS, METHODOLOGY_VERSION
from countries_human_economic_model.domain.confidence import (
    SOURCE_FACTORS,
    data_quality,
    freshness_factor,
    observation_confidence,
)
from countries_human_economic_model.domain.entities import (
    CountryConfig,
    Frequency,
    Observation,
    RevisionStatus,
    SourceHealth,
    SourceTier,
)
from countries_human_economic_model.domain.features import FEATURES, canonical_feature_id
from countries_human_economic_model.domain.normalization import percentile, robust_zscore
from countries_human_economic_model.domain.regimes import classify_regime
from countries_human_economic_model.domain.relationships import DECLARED_RELATIONSHIPS

MODEL_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"


def _manual_observation(
    *, config: CountryConfig, metric_id: str, raw: Any, as_of: dt.date, retrieved_at: str
) -> Observation:
    canonical = canonical_feature_id(value=metric_id)
    if canonical not in FEATURES:
        raise ValueError(f"Unknown manual metric: {metric_id}")
    if isinstance(raw, bool):
        raise ValueError(f"Manual metric {metric_id} cannot be Boolean")
    if isinstance(raw, (int, float)):
        value = float(raw)
        payload: Mapping[str, Any] = {}
    elif isinstance(raw, dict) and "value" in raw:
        value = float(raw["value"])
        payload = raw
    else:
        raise ValueError(f"Manual metric {metric_id} must be a number or object with value")
    if not math.isfinite(value):
        raise ValueError(f"Manual metric {metric_id} must be finite")
    feature = FEATURES[canonical]
    if feature.valid_min is not None and value < feature.valid_min:
        raise ValueError(f"Manual metric {metric_id} is below its valid minimum")
    if feature.valid_max is not None and value > feature.valid_max:
        raise ValueError(f"Manual metric {metric_id} exceeds its valid maximum")
    quality = float(payload.get("base_confidence", 0.96))
    if not 0.0 <= quality <= 1.0:
        raise ValueError(f"base_confidence for {metric_id} must be within [0, 1]")
    try:
        frequency = Frequency(
            str(payload.get("frequency", FEATURES[canonical].preferred_frequency.value))
        )
    except ValueError as exc:
        raise ValueError(f"Invalid frequency for {metric_id}") from exc
    source_type = str(payload.get("source_type", "manual_verified"))
    period = str(payload.get("period", as_of.isoformat()))
    unit = str(payload.get("unit", feature.unit))
    if unit != feature.unit and not (feature.unit == "percent" and unit.startswith("percent")):
        raise ValueError(
            f"Unit {unit!r} is incompatible with {metric_id}; expected {feature.unit!r}"
        )
    return Observation(
        metric_id=canonical,
        value=value,
        unit=unit,
        country=config.key,
        currency=config.currency,
        period=period,
        period_start=payload.get("period_start"),
        period_end=payload.get("period_end"),
        frequency=frequency,
        release_date=payload.get("release_date"),
        retrieved_at=retrieved_at,
        source_name=str(payload.get("source", "Manually verified input")),
        source_url=str(payload.get("source_url", "manual://verified-input")),
        source_tier=SourceTier.MANUAL_VERIFIED,
        source_type=source_type,
        source_quality=quality,
        is_official=bool(payload.get("is_official", True)),
        is_estimate=bool(payload.get("is_estimate", False)),
        is_seasonally_adjusted=payload.get("is_seasonally_adjusted"),
        revision_status=RevisionStatus(str(payload.get("revision_status", "unknown"))),
        vintage=payload.get("vintage"),
        notes=payload.get("notes"),
        manual_override=True,
    )


def manual_observations(
    *, config: CountryConfig, payload: Mapping[str, Any], as_of: dt.date, retrieved_at: str
) -> tuple[Observation, ...]:
    return tuple(
        _manual_observation(
            config=config,
            metric_id=metric,
            raw=raw,
            as_of=as_of,
            retrieved_at=retrieved_at,
        )
        for metric, raw in payload.items()
    )


def _is_central_bank_evidence(*, observation: Observation) -> bool:
    source_type = observation.source_type.lower()
    return "central_bank" in source_type or "monetary_authority" in source_type


def _selection_score(*, observation: Observation, as_of: dt.date) -> tuple[float, int, float]:
    authority = SOURCE_FACTORS[observation.source_tier]
    quality = (
        observation.source_quality
        * authority
        * freshness_factor(observation=observation, as_of=as_of)
    )
    if observation.manual_override:
        quality += 0.08
    date = observation.parsed_release_date or observation.effective_period_end
    ordinal = date.toordinal() if date else 0
    frequency_bonus = {
        Frequency.DAILY: 0.05,
        Frequency.WEEKLY: 0.04,
        Frequency.MONTHLY: 0.03,
        Frequency.QUARTERLY: 0.02,
        Frequency.ANNUAL: 0.01,
        Frequency.EVENT: 0.04,
        Frequency.IRREGULAR: 0.0,
    }[observation.frequency]
    return quality, ordinal, frequency_bonus


def merge_evidence(
    *,
    candidates: Sequence[Observation],
    as_of: dt.date,
    central_bank_only: bool,
) -> tuple[dict[str, Observation], dict[str, tuple[Observation, ...]], list[str]]:
    grouped: dict[str, list[Observation]] = defaultdict(list)
    warnings: list[str] = []
    excluded_future = 0
    excluded_non_central = 0
    for observation in candidates:
        if central_bank_only and not _is_central_bank_evidence(observation=observation):
            excluded_non_central += 1
            continue
        if not observation.visible_as_of(as_of=as_of):
            excluded_future += 1
            continue
        grouped[observation.metric_id].append(observation)
    selected: dict[str, Observation] = {}
    histories: dict[str, tuple[Observation, ...]] = {}
    for metric, observations in grouped.items():
        ordered = sorted(
            observations,
            key=lambda item: (
                item.effective_period_end or item.parsed_release_date or dt.date.min,
                item.parsed_release_date or dt.date.min,
            ),
        )
        histories[metric] = tuple(ordered)
        selected[metric] = max(
            observations,
            key=lambda item: _selection_score(observation=item, as_of=as_of),
        )
    if excluded_future:
        warnings.append(
            f"Excluded {excluded_future} observation(s) not provably visible as of {as_of.isoformat()}."
        )
    if excluded_non_central:
        warnings.append(
            f"Central-bank-only mode excluded {excluded_non_central} non-central-bank observation(s)."
        )
    return selected, histories, warnings


def _weaker_tier(*, left: SourceTier, right: SourceTier) -> SourceTier:
    return left if SOURCE_FACTORS[left] <= SOURCE_FACTORS[right] else right


def add_derived_features(
    *,
    selected: dict[str, Observation],
    histories: dict[str, tuple[Observation, ...]],
) -> None:
    policy = selected.get("policy_rate")
    inflation = selected.get("headline_inflation_yoy")
    if policy is not None and inflation is not None:
        release_dates = [item.parsed_release_date for item in (policy, inflation)]
        release = (
            max(date for date in release_dates if date is not None) if all(release_dates) else None
        )
        retrieved_values = [item.parsed_retrieved_at for item in (policy, inflation)]
        retrieved = (
            max(value for value in retrieved_values if value is not None)
            if all(retrieved_values)
            else None
        )
        observation = Observation(
            metric_id="real_policy_rate",
            value=policy.value - inflation.value,
            unit="percentage_points",
            country=policy.country,
            currency=policy.currency,
            period=f"{policy.period} / {inflation.period}",
            period_start=None,
            period_end=None,
            frequency=max(
                (policy.frequency, inflation.frequency),
                key=lambda item: {
                    Frequency.DAILY: 0,
                    Frequency.WEEKLY: 1,
                    Frequency.MONTHLY: 2,
                    Frequency.QUARTERLY: 3,
                    Frequency.ANNUAL: 4,
                    Frequency.EVENT: 5,
                    Frequency.IRREGULAR: 5,
                }[item],
            ),
            release_date=release.isoformat() if release else None,
            retrieved_at=retrieved.isoformat() if retrieved else None,
            source_name="Derived from policy rate minus headline inflation",
            source_url=policy.source_url,
            source_tier=_weaker_tier(left=policy.source_tier, right=inflation.source_tier),
            source_type="transparent_derived_feature",
            source_quality=min(policy.source_quality, inflation.source_quality),
            is_official=False,
            is_estimate=False,
            is_seasonally_adjusted=None,
            revision_status=RevisionStatus.UNKNOWN,
            vintage=None,
            notes=f"Inputs: {policy.source_url}; {inflation.source_url}.",
        )
        selected["real_policy_rate"] = observation
        histories["real_policy_rate"] = (observation,)
    growth_history = histories.get("real_gdp_growth", ())
    if len(growth_history) >= 5:
        volatility = statistics.stdev(item.value for item in growth_history[-8:])
        base = growth_history[-1]
        observation = Observation(
            metric_id="macro_volatility",
            value=volatility,
            unit="standard_deviation",
            country=base.country,
            currency=base.currency,
            period=f"{growth_history[-min(8, len(growth_history))].period}–{base.period}",
            period_start=None,
            period_end=base.period_end,
            frequency=base.frequency,
            release_date=base.release_date,
            retrieved_at=base.retrieved_at,
            source_name="Derived real-GDP growth volatility",
            source_url=base.source_url,
            source_tier=base.source_tier,
            source_type="transparent_derived_feature",
            source_quality=base.source_quality,
            is_official=False,
            is_estimate=False,
            is_seasonally_adjusted=None,
            revision_status=base.revision_status,
            vintage=base.vintage,
            notes="Sample standard deviation of up to eight real-GDP growth observations.",
        )
        selected["macro_volatility"] = observation
        histories["macro_volatility"] = (observation,)


def _feature_payload(
    *, selected: Mapping[str, Observation], histories: Mapping[str, Sequence[Observation]]
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for metric, observation in selected.items():
        history_values = [item.value for item in histories.get(metric, ())]
        result[metric] = {
            "value": observation.value,
            "unit": observation.unit,
            "period": observation.period,
            "frequency": observation.frequency.value,
            "historical_percentile": (
                round(percentile(value=observation.value, reference=history_values), 4)
                if len(history_values) >= 5
                else None
            ),
            "within_country_z": (
                round(robust_zscore(value=observation.value, reference=history_values), 4)
                if len(history_values) >= 5
                else None
            ),
            "cross_country_percentile": None,
            "history_count": len(history_values),
        }
    return result


def build_country_report(
    *,
    provider: CountryProvider,
    options: FetchOptions,
    manual_payload: Mapping[str, Any],
    selected_concepts: Sequence[str],
    random_seed: int,
    sensitivity_iterations: int,
) -> dict[str, Any]:
    now = dt.datetime.now(dt.UTC).isoformat()
    manual = manual_observations(
        config=provider.config,
        payload=manual_payload,
        as_of=options.as_of,
        retrieved_at=now,
    )
    bundle = provider.fetch_evidence(options=options)
    candidates = (
        *(provider.seed_observations if options.use_seed else ()),
        *bundle.observations,
        *manual,
    )
    selected, histories, merge_warnings = merge_evidence(
        candidates=candidates,
        as_of=options.as_of,
        central_bank_only=options.central_bank_only,
    )
    add_derived_features(selected=selected, histories=histories)
    target_overrides = (
        {
            "headline_inflation_yoy": provider.config.inflation_target,
            "core_inflation_yoy": provider.config.inflation_target,
        }
        if provider.config.inflation_target is not None
        else {}
    )
    concept_results = {
        concept_id: estimate_concept(
            definition=CONCEPTS[concept_id],
            observations=selected,
            histories=histories,
            target_overrides=target_overrides,
            as_of=options.as_of,
            random_seed=random_seed + index,
            sensitivity_iterations=sensitivity_iterations,
        )
        for index, concept_id in enumerate(selected_concepts)
    }
    feature_universe = tuple(
        dict.fromkeys(
            item.feature_id
            for concept_id in selected_concepts
            for item in CONCEPTS[concept_id].inputs
        )
    )
    max_depth = max((len(items) for items in histories.values()), default=0)
    quality = data_quality(
        observations=selected,
        feature_universe=feature_universe,
        historical_depth=max_depth,
        as_of=options.as_of,
    )
    observation_payload: dict[str, Any] = {}
    for metric, observation in sorted(selected.items()):
        observation_payload[metric] = {
            **observation.as_dict(),
            "effective_confidence": round(
                observation_confidence(observation=observation, as_of=options.as_of), 4
            ),
            "freshness_factor": round(
                freshness_factor(observation=observation, as_of=options.as_of), 4
            ),
            "history_count": len(histories.get(metric, ())),
        }
    categories: dict[str, list[str]] = defaultdict(list)
    for concept_id, result in concept_results.items():
        categories[result.category].append(concept_id)
    statuses = Counter(result.evidence_status.value for result in concept_results.values())
    source_rows = {
        observation.source_url: {
            "name": observation.source_name,
            "url": observation.source_url,
            "tier": observation.source_tier.value,
            "type": observation.source_type,
            "official": observation.is_official,
        }
        for observation in selected.values()
    }
    warnings = [*bundle.warnings, *merge_warnings]
    if any(item.source_tier is SourceTier.SEED for item in selected.values()):
        warnings.append(
            "Seed fixtures are present and are explicitly lower-confidence fallbacks, not live data."
        )
    if options.central_bank_only:
        warnings.append(
            "Central-bank-only mode can leave distribution, food, poverty, and institutional concepts insufficient by design."
        )
    if any(item.release_date is None for item in selected.values()):
        warnings.append(
            "Some selected observations lack source-supplied release dates; strict historical as-of runs exclude them unless retrieved by that date."
        )
    seed_health = tuple(
        SourceHealth(
            source_id=f"seed:{item.metric_id}",
            success=True,
            cache_used=False,
            fallback_used=True,
            last_success=item.retrieved_at,
            http_status=None,
            parser_warning="Deterministic documented seed fixture.",
            staleness_days=None,
        )
        for item in selected.values()
        if item.source_tier is SourceTier.SEED
    )
    historical = {}
    if options.history_start is not None:
        historical = {
            concept_id: concept_history(
                definition=CONCEPTS[concept_id],
                observations=candidates,
                target_overrides=target_overrides,
                start=options.history_start,
                end=options.as_of,
                random_seed=random_seed + index,
                sensitivity_iterations=sensitivity_iterations,
            )
            for index, concept_id in enumerate(selected_concepts)
        }
    return {
        "metadata": {
            "key": provider.config.key,
            "iso2": provider.config.iso2,
            "iso3": provider.config.iso3,
            "name": provider.config.name,
            "currency": provider.config.currency,
            "central_bank": provider.config.central_bank,
            "monetary_framework": provider.config.monetary_framework,
            "inflation_target": provider.config.inflation_target,
            "inflation_target_note": provider.config.inflation_target_note,
            "euro_area": provider.config.euro_area,
        },
        "observations": observation_payload,
        "features": _feature_payload(selected=selected, histories=histories),
        "concepts": {key: value.as_dict() for key, value in concept_results.items()},
        "categories": dict(categories),
        "regimes": {
            "business_cycle": classify_regime(
                observations=selected, inflation_target=provider.config.inflation_target
            )
        },
        "relationships": {
            "declared": [item.as_dict() for item in DECLARED_RELATIONSHIPS],
            "estimated": [],
            "warning": "Declared pathways are theoretical; no causal effects are estimated.",
        },
        "evidence_summary": {
            "statuses": dict(statuses),
            "available_observations": len(selected),
            "history_depth": max_depth,
        },
        "data_quality": quality,
        "sources": list(source_rows.values()),
        "source_health": [item.as_dict() for item in (*bundle.source_health, *seed_health)],
        "lineage": {
            concept_id: [
                {
                    "concept": concept_id,
                    "feature": driver.feature_id,
                    "observation": selected[driver.feature_id].as_dict(),
                }
                for driver in result.drivers
            ]
            for concept_id, result in concept_results.items()
        },
        "historical": historical,
        "warnings": list(dict.fromkeys(warnings)),
        "methodology_version": METHODOLOGY_VERSION,
        "model_version": MODEL_VERSION,
    }
