"""Parallel multi-country orchestration and cautious comparison."""

from __future__ import annotations

import datetime as dt
import importlib.metadata
import math
import platform
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from countries_human_economic_model.application.provider import CountryProvider, FetchOptions
from countries_human_economic_model.application.report_service import (
    MODEL_VERSION,
    SCHEMA_VERSION,
    build_country_report,
)
from countries_human_economic_model.domain.concepts import (
    CONCEPTS,
    METHODOLOGY_VERSION,
    WEIGHT_VERSION,
)
from countries_human_economic_model.domain.normalization import percentile


def payload_for_country(
    *, payload: Mapping[str, Any], provider: CountryProvider, providers: Sequence[CountryProvider]
) -> dict[str, Any]:
    aliases = {
        provider.config.key,
        provider.config.iso2.lower(),
        provider.config.iso3.lower(),
        provider.config.name.lower().replace(" ", "_"),
        *provider.config.aliases,
    }
    for key, value in payload.items():
        if key.lower().replace("-", "_").replace(" ", "_") in aliases:
            if not isinstance(value, dict):
                raise ValueError(f"Manual input for {provider.config.key} must be an object")
            return value
    known = {
        alias
        for item in providers
        for alias in (
            item.config.key,
            item.config.iso2.lower(),
            item.config.iso3.lower(),
            item.config.name.lower().replace(" ", "_"),
            *item.config.aliases,
        )
    }
    normalized_keys = {key.lower().replace("-", "_").replace(" ", "_") for key in payload}
    return dict(payload) if len(providers) == 1 and not normalized_keys & known else {}


def _failure_report(*, provider: CountryProvider, error: Exception) -> dict[str, Any]:
    return {
        "metadata": {
            "key": provider.config.key,
            "iso2": provider.config.iso2,
            "iso3": provider.config.iso3,
            "name": provider.config.name,
            "currency": provider.config.currency,
            "central_bank": provider.config.central_bank,
        },
        "observations": {},
        "features": {},
        "concepts": {},
        "categories": {},
        "regimes": {"business_cycle": {"name": "UNAVAILABLE", "confidence": 0.0}},
        "relationships": {"declared": [], "estimated": []},
        "evidence_summary": {"statuses": {"UNAVAILABLE": len(CONCEPTS)}},
        "data_quality": {"score": 0.0, "status": "UNAVAILABLE"},
        "sources": [],
        "source_health": [],
        "lineage": {},
        "warnings": [f"Country analysis failed: {type(error).__name__}: {error}"],
    }


def _add_cross_country_positions(*, reports: Sequence[dict[str, Any]]) -> None:
    metrics = {metric for report in reports for metric in report.get("features", {})}
    for metric in metrics:
        values = [
            float(report["features"][metric]["value"])
            for report in reports
            if metric in report.get("features", {})
        ]
        if len(values) < 3:
            continue
        for report in reports:
            if metric in report.get("features", {}):
                value = float(report["features"][metric]["value"])
                report["features"][metric]["cross_country_percentile"] = round(
                    percentile(value=value, reference=values), 4
                )


def build_suite(
    *,
    providers: Sequence[CountryProvider],
    options: FetchOptions,
    manual_payload: Mapping[str, Any],
    selected_concepts: Sequence[str],
    random_seed: int,
    sensitivity_iterations: int,
    minimum_ranking_confidence: float,
) -> dict[str, Any]:
    if not providers:
        raise ValueError("At least one country provider is required")
    reports_by_key: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(providers))) as pool:
        futures = {
            pool.submit(
                build_country_report,
                provider=provider,
                options=options,
                manual_payload=payload_for_country(
                    payload=manual_payload, provider=provider, providers=providers
                ),
                selected_concepts=selected_concepts,
                random_seed=random_seed,
                sensitivity_iterations=sensitivity_iterations,
            ): provider
            for provider in providers
        }
        for future in as_completed(futures):
            provider = futures[future]
            try:
                reports_by_key[provider.config.key] = future.result()
            except Exception as exc:
                reports_by_key[provider.config.key] = _failure_report(provider=provider, error=exc)
    reports = [reports_by_key[provider.config.key] for provider in providers]
    _add_cross_country_positions(reports=reports)
    rankings: dict[str, list[dict[str, Any]]] = {}
    for concept_id in selected_concepts:
        rows = []
        for report in reports:
            result = report.get("concepts", {}).get(concept_id)
            if (
                result is None
                or result.get("score") is None
                or float(result.get("confidence", 0.0)) < minimum_ranking_confidence
            ):
                continue
            rows.append(
                {
                    "country_key": report["metadata"]["key"],
                    "country": report["metadata"]["name"],
                    "score": result["score"],
                    "confidence": result["confidence"],
                    "coverage": result["coverage"],
                    "data_quality": report["data_quality"]["score"],
                    "direction": result["direction"],
                }
            )
        if len(rows) >= 2:
            rankings[concept_id] = sorted(rows, key=lambda item: item["score"], reverse=True)
    warnings = []
    if rankings:
        warnings.append(
            "Rankings include only results meeting the configured confidence threshold and do not erase structural comparability limits."
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "model_version": MODEL_VERSION,
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "as_of": options.as_of.isoformat(),
        "mode": {
            "offline": options.offline,
            "central_bank_only": options.central_bank_only,
            "seed_fallback": True,
        },
        "methodology": {
            "methodology_version": METHODOLOGY_VERSION,
            "weight_version": WEIGHT_VERSION,
            "direct_values": "Native units; no 0-100 welfare conversion.",
            "composite_score": "50 + 50 × weighted mean of directed bounded standardized signals.",
            "uncertainty": "Deterministic sensitivity interval, not a confidence interval.",
            "ranking_confidence_threshold": minimum_ranking_confidence,
        },
        "reproducibility": {
            "python_version": platform.python_version(),
            "dependency_versions": {"requests": importlib.metadata.version("requests")},
            "random_seed": random_seed,
            "sensitivity_iterations": sensitivity_iterations,
            "selected_concepts": list(selected_concepts),
        },
        "countries": reports,
        "comparison": {"rankings": rankings},
        "warnings": warnings,
        "source_health": [
            {"country": report["metadata"]["key"], **item}
            for report in reports
            for item in report.get("source_health", [])
        ],
    }


def validate_suite(*, suite: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    if suite.get("schema_version") != SCHEMA_VERSION:
        errors.append("Unexpected schema version")
    for report in suite.get("countries", []):
        country = report.get("metadata", {}).get("key", "unknown")
        for concept_id, concept in report.get("concepts", {}).items():
            score = concept.get("score")
            confidence = concept.get("confidence")
            if score is not None and (
                not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0.0 <= score <= 100.0
            ):
                errors.append(f"{country}/{concept_id}: invalid score")
            if not isinstance(confidence, (int, float)) or not 0.0 <= confidence <= 1.0:
                errors.append(f"{country}/{concept_id}: invalid confidence")
            if concept.get("evidence_status") == "INSUFFICIENT_EVIDENCE" and score is not None:
                errors.append(f"{country}/{concept_id}: insufficient evidence has a score")
            if concept_id == "famine_risk" and score is not None:
                features = {driver["feature_id"] for driver in concept.get("drivers", [])}
                if not {"food_insecurity", "prevalence_of_undernourishment"} <= features:
                    errors.append(f"{country}/famine_risk: mandatory food-security evidence absent")
    return errors
