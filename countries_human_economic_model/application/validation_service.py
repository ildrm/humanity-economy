"""Scientific and schema validation entry point."""

from __future__ import annotations

from typing import Any

from countries_human_economic_model.application.suite_service import validate_suite
from countries_human_economic_model.domain.concepts import CONCEPTS
from countries_human_economic_model.domain.entities import MeasurementClass


def validate_model(*, suite: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    justice = CONCEPTS.get("economic_justice")
    if justice is None or justice.measurement_class is not MeasurementClass.NORMATIVE_PROXY:
        errors.append("economic_justice must be a NORMATIVE_PROXY")
    oppression = CONCEPTS.get("economic_oppression_risk")
    if oppression is None or "proof" not in oppression.claim_language.lower():
        errors.append("economic_oppression_risk must reject proof claims")
    famine = CONCEPTS.get("famine_risk")
    if famine is None or not {"food_insecurity", "prevalence_of_undernourishment"} <= set(
        famine.required_features
    ):
        errors.append("famine_risk must require food-security and undernourishment evidence")
    if "capitalism" in CONCEPTS:
        errors.append("A morally ranked capitalism scalar is forbidden")
    if suite is not None:
        errors.extend(validate_suite(suite=suite))
    return errors
