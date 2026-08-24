from __future__ import annotations

import datetime as dt
import math
import unittest

from countries_human_economic_model.domain.entities import period_end_date
from countries_human_economic_model.domain.normalization import (
    minmax,
    percentile,
    ratio_to_threshold,
    robust_zscore,
    winsorized_zscore,
    zscore,
)
from tests.helpers import observation


class ObservationTests(unittest.TestCase):
    def test_non_finite_and_invalid_dates_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite"):
            observation(metric_id="inflation", value=math.nan)
        with self.assertRaisesRegex(ValueError, "ISO date"):
            observation(metric_id="inflation", value=2.0, release_date="20 August")

    def test_release_and_retrieval_dates_are_not_conflated(self) -> None:
        item = observation(
            metric_id="inflation",
            value=2.0,
            release_date=None,
            retrieved_at="2026-08-20T10:00:00+00:00",
            period="2026-07",
        )
        self.assertIsNone(item.parsed_release_date)
        self.assertTrue(item.visible_as_of(as_of=dt.date(2026, 8, 21)))
        self.assertFalse(item.visible_as_of(as_of=dt.date(2026, 8, 19)))

    def test_future_release_is_invisible(self) -> None:
        item = observation(metric_id="inflation", value=2.0, release_date="2026-08-26")
        self.assertFalse(item.visible_as_of(as_of=dt.date(2026, 8, 25)))

    def test_period_end_semantics(self) -> None:
        self.assertEqual(period_end_date(period="2024"), dt.date(2024, 12, 31))
        self.assertEqual(period_end_date(period="2024-Q1"), dt.date(2024, 3, 31))
        self.assertEqual(period_end_date(period="2024-02"), dt.date(2024, 2, 29))


class NormalizationTests(unittest.TestCase):
    def test_normalizers_and_zero_dispersion(self) -> None:
        self.assertEqual(robust_zscore(value=5.0, reference=[1.0, 3.0, 5.0, 7.0, 9.0]), 0.0)
        self.assertEqual(robust_zscore(value=5.0, reference=[5.0] * 6), 0.0)
        self.assertAlmostEqual(zscore(value=3.0, reference=[1.0, 2.0, 3.0]), 1.0)
        self.assertEqual(minmax(value=2.0, reference=[1.0, 3.0]), 0.5)
        self.assertEqual(percentile(value=2.0, reference=[1.0, 2.0, 3.0]), 0.5)
        self.assertTrue(math.isfinite(winsorized_zscore(value=100.0, reference=list(range(20)))))

    def test_zero_threshold_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ratio_to_threshold(value=1.0, threshold=0.0)


if __name__ == "__main__":
    unittest.main()
