from __future__ import annotations

import datetime as dt
import unittest

from countries_human_economic_model.application.provider import FetchOptions
from countries_human_economic_model.application.suite_service import build_suite, validate_suite
from countries_human_economic_model.countries.registry import PROVIDERS


def options(*, central_bank_only: bool = False) -> FetchOptions:
    return FetchOptions(
        as_of=dt.date(2026, 8, 25),
        central_bank_only=central_bank_only,
        offline=True,
        debug=False,
        timeout_seconds=1.0,
        retry_count=0,
        cache_dir=".cache/test-offline",
        refresh_cache=False,
        use_seed=True,
        history_start=None,
    )


SELECTED = (
    "inflation",
    "economic_growth",
    "inflation_pressure",
    "recession_risk",
    "stagflation_risk",
    "economic_pressure",
    "income_inequality",
    "financialization",
    "economic_justice",
    "economic_oppression_risk",
    "famine_risk",
)


class OfflineSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.suite = build_suite(
            providers=list(PROVIDERS.values()),
            options=options(),
            manual_payload={},
            selected_concepts=SELECTED,
            random_seed=123,
            sensitivity_iterations=60,
            minimum_ranking_confidence=0.4,
        )

    def test_all_countries_complete_without_network(self) -> None:
        self.assertEqual(len(self.suite["countries"]), 18)
        self.assertFalse(validate_suite(suite=self.suite))
        self.assertTrue(
            all(report["metadata"]["key"] in PROVIDERS for report in self.suite["countries"])
        )

    def test_seed_provenance_is_visible(self) -> None:
        for report in self.suite["countries"]:
            if report["observations"]:
                self.assertTrue(
                    any(item["source_tier"] == "SEED" for item in report["observations"].values())
                )
                self.assertTrue(any("Seed fixtures" in item for item in report["warnings"]))

    def test_missing_and_famine_are_safe(self) -> None:
        for report in self.suite["countries"]:
            famine = report["concepts"]["famine_risk"]
            self.assertIsNone(famine["score"])
            self.assertEqual(famine["evidence_status"], "INSUFFICIENT_EVIDENCE")
            self.assertNotEqual(report["concepts"]["inflation"].get("value"), 0)

    def test_direct_and_composite_regression(self) -> None:
        reports = {item["metadata"]["key"]: item for item in self.suite["countries"]}
        self.assertEqual(reports["us"]["concepts"]["inflation"]["value"], 3.4)
        self.assertEqual(reports["jp"]["concepts"]["economic_growth"]["value"], 0.6)
        self.assertAlmostEqual(
            reports["de"]["concepts"]["stagflation_risk"]["score"], 56.98, places=2
        )

    def test_central_bank_only_reduces_evidence_honestly(self) -> None:
        suite = build_suite(
            providers=[PROVIDERS["us"]],
            options=options(central_bank_only=True),
            manual_payload={},
            selected_concepts=(
                "inflation",
                "economic_growth",
                "stagflation_risk",
                "economic_justice",
            ),
            random_seed=123,
            sensitivity_iterations=60,
            minimum_ranking_confidence=0.4,
        )
        report = suite["countries"][0]
        self.assertEqual(
            report["concepts"]["inflation"]["evidence_status"], "INSUFFICIENT_EVIDENCE"
        )
        self.assertIsNotNone(report["concepts"]["economic_growth"]["value"])
        self.assertIsNone(report["concepts"]["economic_justice"]["score"])
        self.assertTrue(any("Central-bank-only" in item for item in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
