from __future__ import annotations

import datetime as dt
import os
import tempfile
import unittest

from countries_human_economic_model.application.provider import FetchOptions
from countries_human_economic_model.countries.registry import PROVIDERS


@unittest.skipUnless(os.environ.get("CHM_LIVE_TESTS") == "1", "live source tests are opt-in")
class LiveSourceTests(unittest.TestCase):
    def test_bank_of_canada_returns_official_policy_observations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bundle = PROVIDERS["ca"].fetch(
                options=FetchOptions(
                    as_of=dt.date.today(),
                    central_bank_only=True,
                    offline=False,
                    debug=False,
                    timeout_seconds=15.0,
                    retry_count=1,
                    cache_dir=directory,
                    refresh_cache=True,
                    use_seed=False,
                    history_start=None,
                )
            )
        policy = [item for item in bundle.observations if item.metric_id == "policy_rate"]
        self.assertTrue(policy)
        self.assertTrue(all(item.source_type == "national_central_bank" for item in policy))
        self.assertTrue(any(item.success for item in bundle.source_health))


if __name__ == "__main__":
    unittest.main()
