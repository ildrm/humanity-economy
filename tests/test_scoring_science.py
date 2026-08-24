from __future__ import annotations

import unittest

from countries_human_economic_model.domain.aggregation import estimate_concept
from countries_human_economic_model.domain.concepts import CONCEPTS
from countries_human_economic_model.domain.confidence import observation_confidence
from countries_human_economic_model.domain.entities import EvidenceStatus, MeasurementClass
from tests.helpers import AS_OF, observation


def estimate(*, concept_id: str, values: dict[str, float]):
    observations = {key: observation(metric_id=key, value=value) for key, value in values.items()}
    return estimate_concept(
        definition=CONCEPTS[concept_id],
        observations=observations,
        histories={key: (item,) for key, item in observations.items()},
        target_overrides={"headline_inflation_yoy": 2.0},
        as_of=AS_OF,
        random_seed=42,
        sensitivity_iterations=100,
    )


def estimate_with_histories(
    *,
    concept_id: str,
    values: dict[str, float],
    historical_values: dict[str, tuple[float, ...]],
):
    observations = {key: observation(metric_id=key, value=value) for key, value in values.items()}
    histories = {
        key: tuple(
            observation(metric_id=key, value=value, period=str(2010 + index))
            for index, value in enumerate(history)
        )
        for key, history in historical_values.items()
    }
    return estimate_concept(
        definition=CONCEPTS[concept_id],
        observations=observations,
        histories=histories,
        target_overrides={},
        as_of=AS_OF,
        random_seed=42,
        sensitivity_iterations=100,
    )


class ScientificSafeguardTests(unittest.TestCase):
    def test_direct_value_stays_native_and_has_no_score(self) -> None:
        result = estimate(concept_id="inflation", values={"headline_inflation_yoy": 3.4})
        self.assertEqual(result.value, 3.4)
        self.assertIsNone(result.score)
        self.assertEqual(result.evidence_status, EvidenceStatus.DIRECTLY_MEASURED)

    def test_missing_is_not_zero(self) -> None:
        result = estimate(concept_id="economic_pressure", values={})
        self.assertIsNone(result.score)
        self.assertEqual(result.evidence_status, EvidenceStatus.INSUFFICIENT_EVIDENCE)
        self.assertIn("Missing usable inputs", result.interpretation)

    def test_exact_coverage_boundary_is_not_lost_to_float_rounding(self) -> None:
        result = estimate(
            concept_id="labour_vulnerability",
            values={"unemployment_rate": 7.0, "labour_force_participation": 62.0},
        )
        self.assertAlmostEqual(result.coverage, 0.45)
        self.assertIsNotNone(result.score)
        self.assertNotEqual(result.evidence_status, EvidenceStatus.INSUFFICIENT_EVIDENCE)

    def test_single_indicator_does_not_bypass_composite_gate(self) -> None:
        result = estimate(concept_id="inflation_pressure", values={"headline_inflation_yoy": 8.0})
        self.assertIsNone(result.score)
        self.assertEqual(result.evidence_status, EvidenceStatus.INSUFFICIENT_EVIDENCE)

    def test_famine_cannot_be_inferred_from_inflation(self) -> None:
        result = estimate(
            concept_id="famine_risk",
            values={"food_price_index": 100.0, "food_import_dependency": 90.0},
        )
        self.assertIsNone(result.score)
        self.assertIn("Severe food insecurity", result.interpretation)

    def test_famine_requires_strong_food_evidence(self) -> None:
        result = estimate(
            concept_id="famine_risk",
            values={
                "food_insecurity": 35.0,
                "prevalence_of_undernourishment": 22.0,
                "food_price_index": 18.0,
            },
        )
        self.assertIsNotNone(result.score)
        self.assertEqual(result.measurement_class, MeasurementClass.RISK_ESTIMATE)

    def test_absolute_famine_inputs_are_not_inverted_by_country_history(self) -> None:
        low_absolute = estimate_with_histories(
            concept_id="famine_risk",
            values={"food_insecurity": 2.7, "prevalence_of_undernourishment": 2.5},
            historical_values={
                "food_insecurity": (1.0, 1.2, 1.4, 1.6, 2.7),
                "prevalence_of_undernourishment": (2.0, 2.1, 2.2, 2.3, 2.5),
            },
        )
        high_absolute = estimate_with_histories(
            concept_id="famine_risk",
            values={"food_insecurity": 20.0, "prevalence_of_undernourishment": 10.0},
            historical_values={
                "food_insecurity": (35.0, 31.0, 27.0, 23.0, 20.0),
                "prevalence_of_undernourishment": (18.0, 16.0, 14.0, 12.0, 10.0),
            },
        )
        self.assertGreater(high_absolute.score, low_absolute.score)
        self.assertIn("feature-reference distance", high_absolute.method)

    def test_normative_and_structural_labels_are_safe(self) -> None:
        self.assertEqual(
            CONCEPTS["economic_justice"].measurement_class, MeasurementClass.NORMATIVE_PROXY
        )
        self.assertIn("not an objective", CONCEPTS["economic_justice"].claim_language)
        self.assertIn("never proof", CONCEPTS["economic_oppression_risk"].claim_language)
        self.assertNotIn("capitalism", CONCEPTS)
        self.assertEqual(
            CONCEPTS["financialization"].measurement_class, MeasurementClass.STRUCTURAL
        )

    def test_actual_driver_contributions_sum_to_score(self) -> None:
        result = estimate(
            concept_id="stagflation_risk",
            values={
                "headline_inflation_yoy": 8.0,
                "real_gdp_growth": -2.0,
                "unemployment_rate": 10.0,
            },
        )
        self.assertIsNotNone(result.score)
        self.assertAlmostEqual(
            50.0 + sum(item.contribution for item in result.drivers), result.score, places=9
        )

    def test_direction_changes_score_as_expected(self) -> None:
        benign = estimate(
            concept_id="stagflation_risk",
            values={
                "headline_inflation_yoy": 2.0,
                "real_gdp_growth": 4.0,
                "unemployment_rate": 3.0,
            },
        )
        stressed = estimate(
            concept_id="stagflation_risk",
            values={
                "headline_inflation_yoy": 12.0,
                "real_gdp_growth": -4.0,
                "unemployment_rate": 15.0,
            },
        )
        self.assertGreater(stressed.score, benign.score)

    def test_recession_model_rises_with_contraction_and_labour_slack(self) -> None:
        benign = estimate(
            concept_id="recession_risk",
            values={
                "real_gdp_growth": 4.0,
                "industrial_production": 5.0,
                "unemployment_rate": 3.0,
                "retail_sales": 4.0,
                "yield_curve_slope": 1.5,
                "credit_growth": 8.0,
            },
        )
        stressed = estimate(
            concept_id="recession_risk",
            values={
                "real_gdp_growth": -4.0,
                "industrial_production": -8.0,
                "unemployment_rate": 14.0,
                "retail_sales": -7.0,
                "yield_curve_slope": -2.0,
                "credit_growth": -5.0,
            },
        )
        self.assertGreater(stressed.score, benign.score)

    def test_staleness_reduces_observation_confidence(self) -> None:
        current = observation(metric_id="policy_rate", value=4.0)
        old = observation(
            metric_id="policy_rate",
            value=4.0,
            period="2020-01",
            release_date="2020-02-01",
        )
        self.assertGreater(
            observation_confidence(observation=current, as_of=AS_OF),
            observation_confidence(observation=old, as_of=AS_OF),
        )

    def test_sensitivity_is_deterministic(self) -> None:
        first = estimate(
            concept_id="inflation_pressure",
            values={"headline_inflation_yoy": 6.0, "core_inflation_yoy": 5.0},
        )
        second = estimate(
            concept_id="inflation_pressure",
            values={"headline_inflation_yoy": 6.0, "core_inflation_yoy": 5.0},
        )
        self.assertEqual(first.sensitivity_interval, second.sensitivity_interval)


if __name__ == "__main__":
    unittest.main()
