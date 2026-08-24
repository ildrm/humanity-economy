"""Compact terminal report rendering."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

FLAGSHIP = (
    "economic_pressure",
    "cost_of_living_pressure",
    "recession_risk",
    "stagflation_risk",
    "employment_pressure",
    "income_inequality",
    "food_stress",
    "financial_fragility",
    "economic_justice",
    "economic_oppression_risk",
    "famine_risk",
)


def _result_line(*, result: Mapping[str, Any]) -> str:
    if result.get("score") is not None:
        value = f"{float(result['score']):5.1f}/100"
    elif result.get("value") is not None:
        value = f"{float(result['value']):g} {result.get('unit') or ''}".strip()
    else:
        value = "INSUFFICIENT EVIDENCE"
    return (
        f"  {str(result['label'])[:34]:34} {value:24} "
        f"conf {float(result.get('confidence', 0.0)):.0%}  {result['evidence_status']}"
    )


def render_console(*, suite: Mapping[str, Any], selected_concepts: Sequence[str]) -> str:
    lines = [
        "COUNTRIES HUMAN-ECONOMIC MODEL",
        f"As of {suite['as_of']} | model {suite['model_version']} | schema {suite['schema_version']}",
        (
            "Mode: "
            + ("offline/cache/seed" if suite["mode"]["offline"] else "live with fallback")
            + (
                " | CENTRAL BANK ONLY"
                if suite["mode"]["central_bank_only"]
                else " | complete official ecosystem"
            )
        ),
        "",
    ]
    preferred = [item for item in FLAGSHIP if item in selected_concepts]
    shown = preferred or list(selected_concepts[:12])
    for report in suite["countries"]:
        metadata = report["metadata"]
        quality = report["data_quality"]
        regime = report.get("regimes", {}).get("business_cycle", {})
        lines.extend(
            [
                f"{metadata['name']} ({metadata['key']}) — {metadata['central_bank']}",
                f"  Regime: {str(regime.get('name', 'UNAVAILABLE')).replace('_', ' ')} | Data quality: {quality.get('score', 0):.1f}/100 ({quality.get('status')})",
            ]
        )
        for concept_id in shown:
            result = report.get("concepts", {}).get(concept_id)
            if result is not None:
                lines.append(_result_line(result=result))
        warnings = report.get("warnings", [])
        if warnings:
            lines.append(f"  Notes: {warnings[0]}")
        lines.append("")
    lines.append(
        "Scores are transparent research indices, not causal findings, moral facts, or policy advice."
    )
    return "\n".join(lines)


def render_source_audit(*, suite: Mapping[str, Any]) -> str:
    lines = ["SOURCE HEALTH AUDIT"]
    for item in suite.get("source_health", []):
        status = "OK" if item.get("success") else "FAIL"
        cache = " cache" if item.get("cache_used") else ""
        fallback = " fallback" if item.get("fallback_used") else ""
        lines.append(
            f"  {item.get('country', '?'):2} {status:4} {item.get('source_id', '?')}{cache}{fallback}"
        )
        if item.get("error"):
            lines.append(f"       {item['error']}")
    return "\n".join(lines)


def render_explanation(*, concept: Any) -> str:
    lines = [
        f"{concept.label} ({concept.id})",
        f"Measurement class: {concept.measurement_class.value}",
        f"Category: {concept.category}",
        f"Direction: {concept.direction.value}",
        f"Description: {concept.description}",
        f"Evidence gate: {concept.minimum_evidence} input(s), {concept.minimum_coverage:.0%} weighted coverage",
        f"Weights: {concept.weight_basis}, version {concept.weight_version}",
        "Inputs:",
    ]
    lines.extend(
        f"  {item.feature_id}: weight={item.weight:g}, direction={item.direction:+d}, transform={item.transform}"
        for item in concept.inputs
    )
    lines.extend(
        [
            f"Method: {concept.aggregation_method}",
            f"Claim language: {concept.claim_language}",
            "Limitations:",
            *(f"  - {item}" for item in concept.limitations),
        ]
    )
    return "\n".join(lines)
