from __future__ import annotations

import math
import unittest

from countries_human_economic_model.application.calibration_service import classification_metrics
from countries_human_economic_model.domain.latent import (
    fit_first_principal_component,
    local_level_filter,
)
from countries_human_economic_model.domain.relationships import (
    lead_lag_correlations,
    pearson_correlation,
)
from countries_human_economic_model.domain.time_series import (
    annualized_growth,
    drawdown,
    rolling_mean,
    year_over_year,
)


class StatisticalSubsystemTests(unittest.TestCase):
    def test_pca_finds_common_factor(self) -> None:
        result = fit_first_principal_component(
            matrix=[[1.0, 2.0], [2.0, 4.1], [3.0, 5.9], [4.0, 8.0]]
        )
        self.assertTrue(result.converged)
        self.assertGreater(result.explained_variance_ratio, 0.99)
        self.assertEqual(len(result.scores), 4)

    def test_local_level_filter_supports_missing_observation(self) -> None:
        result = local_level_filter(
            observations=[1.0, 1.2, None, 1.5],
            process_variance=0.1,
            observation_variance=0.2,
        )
        self.assertEqual(len(result.filtered_state), 4)
        self.assertTrue(math.isnan(result.innovations[2]))

    def test_time_series_frequency_rules(self) -> None:
        values = list(range(100, 113))
        yoy = year_over_year(values=values, frequency="monthly")
        self.assertEqual(len(yoy), len(values))
        self.assertIsNone(yoy[11])
        self.assertAlmostEqual(yoy[12], 12.0)
        with self.assertRaises(ValueError):
            year_over_year(values=values, frequency="weekly")
        self.assertEqual(rolling_mean(values=[1.0, 2.0, 3.0], window=2), [None, 1.5, 2.5])
        self.assertAlmostEqual(
            annualized_growth(period_rate_percent=1.0, periods_per_year=4), 4.060401
        )
        result = drawdown(values=[10.0, 8.0, 12.0])
        self.assertEqual(result[0], 0.0)
        self.assertAlmostEqual(result[1], -20.0)
        self.assertEqual(result[2], 0.0)

    def test_relationship_language_and_metrics(self) -> None:
        self.assertAlmostEqual(pearson_correlation(left=[1, 2, 3], right=[2, 4, 6]), 1.0)
        rows = lead_lag_correlations(left=[1, 2, 3, 4], right=[1, 2, 3, 4], maximum_lag=1)
        self.assertTrue(all("not a causal" in row["language"] for row in rows))
        metrics = classification_metrics(
            labels=[0, 0, 1, 1], scores=[0.1, 0.4, 0.7, 0.9], threshold=0.5
        )
        self.assertEqual(metrics["roc_auc"], 1.0)
        self.assertEqual(metrics["calibration_status"], "UNCALIBRATED_DIAGNOSTIC")


if __name__ == "__main__":
    unittest.main()
