from __future__ import annotations

import unittest

from countries_human_economic_model.application.report_service import (
    manual_observations,
    merge_evidence,
)
from countries_human_economic_model.countries.registry import (
    PROVIDERS,
    parse_country_selection,
)
from countries_human_economic_model.domain.entities import SourceTier
from tests.helpers import AS_OF, observation


class MergeTests(unittest.TestCase):
    def test_manual_current_data_beats_seed(self) -> None:
        seed = observation(
            metric_id="policy_rate",
            value=2.0,
            release_date="2026-07-01",
            source_tier=SourceTier.SEED,
            source_type="national_central_bank_seed",
            source_quality=0.7,
        )
        manual = observation(
            metric_id="policy_rate",
            value=3.0,
            release_date="2026-08-20",
            source_tier=SourceTier.MANUAL_VERIFIED,
            source_type="manual_verified",
            manual_override=True,
        )
        selected, _, _ = merge_evidence(
            candidates=[seed, manual], as_of=AS_OF, central_bank_only=False
        )
        self.assertEqual(selected["policy_rate"].value, 3.0)

    def test_new_high_quality_data_beats_old_manual(self) -> None:
        manual = observation(
            metric_id="policy_rate",
            value=2.0,
            release_date="2020-01-01",
            period="2020-01",
            source_tier=SourceTier.MANUAL_VERIFIED,
            source_type="manual_verified",
            manual_override=True,
        )
        live = observation(
            metric_id="policy_rate",
            value=3.0,
            release_date="2026-08-20",
            source_tier=SourceTier.NATIONAL_OFFICIAL,
            source_type="national_central_bank",
        )
        selected, _, _ = merge_evidence(
            candidates=[manual, live], as_of=AS_OF, central_bank_only=False
        )
        self.assertEqual(selected["policy_rate"].value, 3.0)

    def test_central_bank_only_excludes_statistical_and_manual_unknown(self) -> None:
        candidates = [
            observation(metric_id="policy_rate", value=3.0),
            observation(
                metric_id="headline_inflation_yoy",
                value=4.0,
                source_type="national_statistical",
            ),
            observation(
                metric_id="real_gdp_growth",
                value=2.0,
                source_tier=SourceTier.MANUAL_VERIFIED,
                source_type="manual_verified",
                manual_override=True,
            ),
        ]
        selected, _, warnings = merge_evidence(
            candidates=candidates, as_of=AS_OF, central_bank_only=True
        )
        self.assertEqual(set(selected), {"policy_rate"})
        self.assertTrue(any("excluded 2" in item.lower() for item in warnings))

    def test_as_of_excludes_post_date_release(self) -> None:
        selected, _, warnings = merge_evidence(
            candidates=[observation(metric_id="policy_rate", value=3.0, release_date="2026-09-01")],
            as_of=AS_OF,
            central_bank_only=False,
        )
        self.assertFalse(selected)
        self.assertTrue(warnings)

    def test_manual_value_outside_feature_domain_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid maximum"):
            manual_observations(
                config=PROVIDERS["us"].config,
                payload={"unemployment_rate": 101.0},
                as_of=AS_OF,
                retrieved_at="2026-08-25T08:00:00+00:00",
            )

    def test_manual_incompatible_unit_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "incompatible"):
            manual_observations(
                config=PROVIDERS["us"].config,
                payload={"unemployment_rate": {"value": 5.0, "unit": "kilograms"}},
                as_of=AS_OF,
                retrieved_at="2026-08-25T08:00:00+00:00",
            )


class RegistryTests(unittest.TestCase):
    def test_all_initial_countries_and_aliases(self) -> None:
        self.assertEqual(len(PROVIDERS), 18)
        self.assertEqual(
            set(PROVIDERS),
            {
                "ir",
                "us",
                "cn",
                "de",
                "jp",
                "gb",
                "tr",
                "fr",
                "be",
                "nl",
                "es",
                "it",
                "az",
                "am",
                "fi",
                "se",
                "ca",
                "br",
            },
        )
        self.assertEqual(parse_country_selection(value="USA, uk, Türkiye"), ["us", "gb", "tr"])

    def test_euro_area_metadata_is_explicit(self) -> None:
        self.assertTrue(PROVIDERS["de"].config.euro_area)
        self.assertIn("European Central Bank", PROVIDERS["de"].config.central_bank)
        self.assertFalse(PROVIDERS["se"].config.euro_area)


if __name__ == "__main__":
    unittest.main()
