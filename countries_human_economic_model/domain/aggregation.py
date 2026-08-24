"""Pure transparent baseline concept estimator."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Mapping, Sequence

from countries_human_economic_model.domain.confidence import (
    concept_confidence,
    observation_confidence,
)
from countries_human_economic_model.domain.entities import (
    ConceptDefinition,
    ConceptResult,
    Driver,
    EvidenceStatus,
    MeasurementClass,
    Observation,
)
from countries_human_economic_model.domain.features import FEATURES
from countries_human_economic_model.domain.normalization import (
    distance_from_target,
    transform_signal,
)
from countries_human_economic_model.domain.uncertainty import (
    robustness_label,
    score_from_components,
    sensitivity_analysis,
)


def _evidence_status(*, definition: ConceptDefinition, confidence: float) -> EvidenceStatus:
    if confidence < 0.28:
        return EvidenceStatus.WEAK_EVIDENCE
    if definition.measurement_class is MeasurementClass.DIRECT:
        return EvidenceStatus.DIRECTLY_MEASURED
    if definition.measurement_class is MeasurementClass.NORMATIVE_PROXY:
        return EvidenceStatus.PROXY_ESTIMATE
    if definition.measurement_class in {MeasurementClass.LATENT, MeasurementClass.RISK_ESTIMATE}:
        return EvidenceStatus.MODEL_ESTIMATED
    return EvidenceStatus.STRONGLY_DERIVED


def _interpret(*, score: float, definition: ConceptDefinition) -> str:
    labels = ("very low", "low", "moderate", "high", "very high")
    thresholds = definition.interpretation_thresholds
    index = sum(score >= threshold for threshold in thresholds)
    direction = (
        "higher values indicate more pressure or risk"
        if definition.direction.value == "higher_is_worse"
        else "higher values indicate stronger conditions"
        if definition.direction.value == "higher_is_better"
        else "the scale is descriptive, not a good/bad ranking"
    )
    return f"{labels[index].title()} on this methodology; {direction}."


def insufficient_result(
    *,
    definition: ConceptDefinition,
    coverage: float,
    available: int,
    missing_required: Sequence[str],
    missing_inputs: Sequence[str],
) -> ConceptResult:
    detail = (
        f"Needed at least {definition.minimum_evidence} usable inputs and {definition.minimum_coverage:.0%} "
        f"coverage; found {available} and {coverage:.0%}."
    )
    if missing_required:
        detail += (
            " Missing mandatory evidence: "
            + ", ".join(FEATURES[metric].label for metric in missing_required)
            + "."
        )
    if missing_inputs:
        detail += (
            " Missing usable inputs: "
            + ", ".join(FEATURES[metric].label for metric in missing_inputs)
            + "."
        )
    return ConceptResult(
        id=definition.id,
        label=definition.label,
        value=None,
        unit=None,
        score=None,
        raw_score=None,
        measurement_class=definition.measurement_class,
        evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
        confidence=0.0,
        coverage=coverage,
        sensitivity_interval=None,
        robustness="UNAVAILABLE",
        category=definition.category,
        direction=definition.direction,
        interpretation=detail,
        drivers=(),
        method=definition.aggregation_method,
        source_ids=(),
        limitations=definition.limitations,
        warnings=(detail,),
    )


def estimate_concept(
    *,
    definition: ConceptDefinition,
    observations: Mapping[str, Observation],
    histories: Mapping[str, Sequence[Observation]],
    target_overrides: Mapping[str, float],
    as_of: dt.date,
    random_seed: int,
    sensitivity_iterations: int,
) -> ConceptResult:
    inputs = {item.feature_id: item for item in definition.inputs}
    total_weight = sum(item.weight for item in inputs.values())
    available = {metric: observations[metric] for metric in inputs if metric in observations}
    available_weight = sum(inputs[metric].weight for metric in available)
    coverage = available_weight / total_weight if total_weight else 0.0
    missing_required = [
        metric for metric in definition.required_features if metric not in available
    ]
    missing_inputs = [metric for metric in inputs if metric not in available]
    if (
        len(available) < definition.minimum_evidence
        or (
            coverage < definition.minimum_coverage
            and not math.isclose(
                coverage,
                definition.minimum_coverage,
                rel_tol=0.0,
                abs_tol=1e-12,
            )
        )
        or missing_required
    ):
        return insufficient_result(
            definition=definition,
            coverage=coverage,
            available=len(available),
            missing_required=missing_required,
            missing_inputs=missing_inputs,
        )

    if definition.measurement_class is MeasurementClass.DIRECT:
        observation = next(iter(available.values()))
        confidence = observation_confidence(observation=observation, as_of=as_of)
        return ConceptResult(
            id=definition.id,
            label=definition.label,
            value=observation.value,
            unit=observation.unit,
            score=None,
            raw_score=None,
            measurement_class=definition.measurement_class,
            evidence_status=_evidence_status(definition=definition, confidence=confidence),
            confidence=confidence,
            coverage=coverage,
            sensitivity_interval=None,
            robustness="NOT_APPLICABLE",
            category=definition.category,
            direction=definition.direction,
            interpretation=definition.claim_language,
            drivers=(),
            method="Latest observation visible under as-of rules; no 0-100 conversion.",
            source_ids=(observation.source_url,),
            limitations=definition.limitations,
        )

    drivers: list[Driver] = []
    signals: list[float] = []
    weights: list[float] = []
    confidences: list[float] = []
    normalization_note = "versioned feature-reference distance"
    for metric, observation in available.items():
        feature = FEATURES[metric]
        target = target_overrides.get(metric, feature.neutral)
        z_value = distance_from_target(value=observation.value, target=target, scale=feature.scale)
        concept_input = inputs[metric]
        signal = transform_signal(z_value=z_value, transform=concept_input.transform)
        directed = signal * concept_input.direction
        effective_weight = concept_input.weight / available_weight
        contribution = 50.0 * effective_weight * directed
        drivers.append(
            Driver(
                feature_id=metric,
                raw_value=observation.value,
                unit=observation.unit,
                normalized_value=signal,
                direction=concept_input.direction,
                base_weight=concept_input.weight,
                effective_weight=effective_weight,
                contribution=contribution,
                source_ids=(observation.source_url,),
            )
        )
        signals.append(directed)
        weights.append(concept_input.weight)
        confidences.append(observation_confidence(observation=observation, as_of=as_of))
    score = score_from_components(signals=signals, weights=weights)
    max_depth = max((len(histories.get(metric, ())) for metric in available), default=0)
    confidence = concept_confidence(
        observations=available,
        weights={metric: inputs[metric].weight for metric in available},
        coverage=coverage,
        directed_signals=signals,
        measurement_class=definition.measurement_class,
        historical_depth=max_depth,
        as_of=as_of,
    )
    interval = sensitivity_analysis(
        signals=signals,
        weights=weights,
        confidences=confidences,
        seed=random_seed,
        iterations=sensitivity_iterations,
    )
    robustness = robustness_label(signals=signals, weights=weights, interval=interval)
    sources = tuple(dict.fromkeys(url for driver in drivers for url in driver.source_ids))
    method = (
        f"50 + 50 × Σ(effective_weight × directed bounded signal); {normalization_note}; "
        f"weights {definition.weight_version} ({definition.weight_basis})."
    )
    return ConceptResult(
        id=definition.id,
        label=definition.label,
        value=None,
        unit=None,
        score=score,
        raw_score=sum(signal * weight for signal, weight in zip(signals, weights, strict=True))
        / sum(weights),
        measurement_class=definition.measurement_class,
        evidence_status=_evidence_status(definition=definition, confidence=confidence),
        confidence=confidence,
        coverage=coverage,
        sensitivity_interval=interval,
        robustness=robustness,
        category=definition.category,
        direction=definition.direction,
        interpretation=_interpret(score=score, definition=definition),
        drivers=tuple(sorted(drivers, key=lambda item: abs(item.contribution), reverse=True)),
        method=method,
        source_ids=sources,
        limitations=definition.limitations,
    )
