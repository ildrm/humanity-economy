from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from countries_human_economic_model.application.provider import FetchOptions
from countries_human_economic_model.countries.registry import PROVIDERS
from countries_human_economic_model.infrastructure.http import HttpClient, HttpResult
from countries_human_economic_model.sources.central_banks import (
    BankOfCanadaAdapter,
    BrazilSgsAdapter,
    EcbPolicyAdapter,
    FredAdapter,
)
from countries_human_economic_model.sources.world_bank import WorldBankAdapter
from tests.helpers import observation

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class FakeResponse:
    def __init__(
        self,
        *,
        body: bytes,
        status_code: int,
        content_length: int | None = None,
        final_url: str | None = None,
    ) -> None:
        self.body = body
        self.status_code = status_code
        self.encoding = "utf-8"
        self.headers = {"content-type": "application/json"}
        if final_url is not None:
            self.url = final_url
        if content_length is not None:
            self.headers["content-length"] = str(content_length)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, *, chunk_size: int):
        del chunk_size
        yield self.body


class FakeClient:
    def __init__(self, *, response: HttpResult) -> None:
        self.response = response

    def get(self, *, url: str, params=None, accept=None) -> HttpResult:
        del url, params, accept
        return self.response


class RoutingWorldBankClient:
    def __init__(self, *, responses: dict[int, HttpResult]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict[str, str | int]]] = []

    def get(self, *, url: str, params=None, accept=None) -> HttpResult:
        del accept
        request_params = dict(params or {})
        self.calls.append((url, request_params))
        return self.responses[int(request_params["source"])]


class RecoveringWorldBankClient:
    def __init__(self, *, wdi_response: HttpResult, wgi_response: HttpResult) -> None:
        self.wdi_response = wdi_response
        self.wgi_response = wgi_response
        self.calls: list[tuple[str, dict[str, str | int]]] = []
        self.failed_batch = False

    def get(self, *, url: str, params=None, accept=None) -> HttpResult:
        del accept
        request_params = dict(params or {})
        self.calls.append((url, request_params))
        source_id = int(request_params["source"])
        if source_id == 2 and ";" in url and not self.failed_batch:
            self.failed_batch = True
            raise ValueError("malformed batched response")
        return self.wdi_response if source_id == 2 else self.wgi_response


def options(*, directory: str) -> FetchOptions:
    return FetchOptions(
        as_of=dt.date(2026, 8, 25),
        central_bank_only=False,
        offline=False,
        debug=False,
        timeout_seconds=1.0,
        retry_count=0,
        cache_dir=directory,
        refresh_cache=True,
        use_seed=True,
        history_start=None,
    )


def result(*, text: str) -> HttpResult:
    return HttpResult(
        url="https://example.invalid/test",
        text=text,
        status_code=200,
        headers={"content-type": "application/json"},
        retrieved_at="2026-08-25T08:00:00+00:00",
        cache_used=False,
        stale_cache=False,
    )


class HttpFailureTests(unittest.TestCase):
    def client(self, *, directory: str) -> HttpClient:
        return HttpClient(
            debug=False,
            timeout_seconds=1.0,
            retry_count=0,
            cache_dir=directory,
            refresh_cache=True,
            offline=False,
        )

    def test_rejects_unapproved_hosts_and_non_https(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = self.client(directory=directory)
            with self.assertRaises(ValueError):
                client.get(url="http://api.worldbank.org/test")
            with self.assertRaises(ValueError):
                client.get(url="https://127.0.0.1/private")

    def test_rejects_redirect_to_unapproved_host(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = self.client(directory=directory)
            client.session.get = Mock(
                return_value=FakeResponse(
                    body=b"{}",
                    status_code=200,
                    final_url="https://unapproved.example/private",
                )
            )
            with self.assertRaisesRegex(ValueError, "Unapproved"):
                client.get(url="https://api.worldbank.org/test")

    def test_http_404_and_500_propagate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for status in (404, 500):
                client = self.client(directory=directory)
                client.session.get = Mock(return_value=FakeResponse(body=b"{}", status_code=status))
                with self.assertRaises(requests.HTTPError):
                    client.get(url="https://api.worldbank.org/test")

    def test_timeout_and_oversized_response_fail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = self.client(directory=directory)
            client.session.get = Mock(side_effect=requests.Timeout("slow"))
            with self.assertRaises(requests.Timeout):
                client.get(url="https://api.worldbank.org/test")
            client.session.get = Mock(
                return_value=FakeResponse(body=b"{}", status_code=200, content_length=10_000_001)
            )
            with self.assertRaisesRegex(ValueError, "size limit"):
                client.get(url="https://api.worldbank.org/test")

    def test_offline_cache_miss_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            client = HttpClient(
                debug=False,
                timeout_seconds=1.0,
                retry_count=0,
                cache_dir=directory,
                refresh_cache=False,
                offline=True,
            )
            with self.assertRaisesRegex(ConnectionError, "No cached response"):
                client.get(url="https://api.worldbank.org/test")


class SourceContractFixtureTests(unittest.TestCase):
    def test_fred_central_only_excludes_non_fed_origin_series(self) -> None:
        response = result(text="DATE,FEDFUNDS\n2026-08-01,4.25\n")
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.central_banks._client",
                return_value=FakeClient(response=response),
            ),
        ):
            bundle = FredAdapter(config=PROVIDERS["us"].config)(
                options=replace(options(directory=directory), central_bank_only=True)
            )
        self.assertEqual({item.metric_id for item in bundle.observations}, {"policy_rate"})
        self.assertTrue(
            all(item.source_type == "national_central_bank" for item in bundle.observations)
        )

    def test_ecb_csv_contract(self) -> None:
        text = (FIXTURES / "ecb_policy.csv").read_text(encoding="utf-8")
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.central_banks._client",
                return_value=FakeClient(response=result(text=text)),
            ),
        ):
            bundle = EcbPolicyAdapter(config=PROVIDERS["de"].config)(
                options=options(directory=directory)
            )
        self.assertEqual(len(bundle.observations), 2)
        self.assertEqual(bundle.observations[-1].value, 2.25)
        self.assertEqual(bundle.observations[-1].source_type, "supranational_central_bank")

    def test_bank_of_canada_json_contract(self) -> None:
        text = (FIXTURES / "bank_of_canada.json").read_text(encoding="utf-8")
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.central_banks._client",
                return_value=FakeClient(response=result(text=text)),
            ),
        ):
            bundle = BankOfCanadaAdapter(config=PROVIDERS["ca"].config)(
                options=options(directory=directory)
            )
        self.assertEqual(bundle.observations[-1].period, "2026-08-20")
        self.assertEqual(bundle.observations[-1].value, 2.25)

    def test_brazil_sgs_json_contract(self) -> None:
        text = (FIXTURES / "bcb_sgs.json").read_text(encoding="utf-8")
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.central_banks._client",
                return_value=FakeClient(response=result(text=text)),
            ),
        ):
            bundle = BrazilSgsAdapter(config=PROVIDERS["br"].config)(
                options=options(directory=directory)
            )
        self.assertEqual(bundle.observations[-1].period, "2026-08-20")
        self.assertEqual(bundle.observations[-1].value, 14.0)

    def test_world_bank_partial_fixture_and_central_only_gate(self) -> None:
        text = (FIXTURES / "world_bank.json").read_text(encoding="utf-8")
        fake = FakeClient(response=result(text=text))
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.world_bank.HttpClient",
                return_value=fake,
            ),
        ):
            adapter = WorldBankAdapter(config=PROVIDERS["us"].config)
            bundle = adapter(options=options(directory=directory))
            central_options = replace(options(directory=directory), central_bank_only=True)
            gated = adapter(options=central_options)
        self.assertEqual(len(bundle.observations), 2)
        self.assertEqual(
            {item.metric_id for item in bundle.observations}, {"headline_inflation_yoy"}
        )
        self.assertTrue(
            all(item.source_type == "international_auxiliary" for item in bundle.observations)
        )
        self.assertFalse(gated.observations)

    def test_world_bank_batches_sources_and_builds_transparent_derivations(self) -> None:
        def row(*, indicator: str, period: str, value: float) -> dict[str, object]:
            return {"indicator": {"id": indicator}, "date": period, "value": value}

        wdi = [
            {"page": 1, "pages": 1},
            [
                row(indicator="FP.CPI.TOTL.ZG", period="2024", value=2.5),
                row(indicator="FX.OWN.TOTL.ZS", period="2024", value=95.0),
                row(indicator="PA.NUS.FCRF", period="2023", value=2.0),
                row(indicator="PA.NUS.FCRF", period="2024", value=3.0),
                row(indicator="FI.RES.TOTL.CD", period="2024", value=20.0),
                row(indicator="NY.GDP.MKTP.CD", period="2024", value=100.0),
            ],
        ]
        wgi = [
            {"page": 1, "pages": 1},
            [
                row(indicator="GOV_WGI_RL.EST", period="2024", value=1.1),
                row(indicator="GOV_WGI_CC.EST", period="2024", value=1.2),
                row(indicator="GOV_WGI_GE.EST", period="2024", value=1.3),
            ],
        ]
        fake = RoutingWorldBankClient(
            responses={
                2: result(text=json.dumps(wdi)),
                3: result(text=json.dumps(wgi)),
            }
        )
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.world_bank.HttpClient",
                return_value=fake,
            ),
        ):
            bundle = WorldBankAdapter(config=PROVIDERS["ca"].config)(
                options=options(directory=directory)
            )
        selected = {item.metric_id: item for item in bundle.observations}
        self.assertEqual(len(fake.calls), 2)
        self.assertEqual({call[1]["source"] for call in fake.calls}, {2, 3})
        self.assertIn(";", fake.calls[0][0])
        self.assertEqual(selected["fx_depreciation"].value, 50.0)
        self.assertEqual(selected["foreign_reserves"].value, 20.0)
        self.assertEqual(selected["financial_access"].unit, "percent_adults")
        self.assertEqual(selected["financial_access"].frequency.value, "irregular")
        self.assertEqual(selected["rule_of_law"].unit, "standard_score")
        self.assertIn("PA.NUS.FCRF[2023]=2", selected["fx_depreciation"].notes)
        self.assertIn("reserves=20", selected["foreign_reserves"].notes)
        self.assertNotIn("raw_official_exchange_rate", selected)

    def test_world_bank_isolates_a_bad_batch_without_discarding_good_series(self) -> None:
        wdi = [
            {"page": 1, "pages": 1},
            [
                {
                    "indicator": {"id": "FP.CPI.TOTL.ZG"},
                    "date": "2024",
                    "value": 2.5,
                }
            ],
        ]
        fake = RecoveringWorldBankClient(
            wdi_response=result(text=json.dumps(wdi)),
            wgi_response=result(text=json.dumps([{"page": 1, "pages": 1}, None])),
        )
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.world_bank.HttpClient",
                return_value=fake,
            ),
        ):
            bundle = WorldBankAdapter(config=PROVIDERS["ca"].config)(
                options=options(directory=directory)
            )
        self.assertEqual(len(fake.calls), 4)
        self.assertEqual(
            [item.metric_id for item in bundle.observations], ["headline_inflation_yoy"]
        )
        wdi_health = [
            item for item in bundle.source_health if item.source_id.startswith("world_bank_wdi:")
        ]
        self.assertTrue(wdi_health)
        self.assertTrue(all(item.fallback_used for item in wdi_health))
        self.assertIn("split into smaller requests", bundle.warnings[0])

    def test_fx_depreciation_requires_consecutive_years_and_a_non_usd_currency(self) -> None:
        nonadjacent = {
            "raw_official_exchange_rate": [
                observation(metric_id="raw_official_exchange_rate", value=2.0, period="2022"),
                observation(metric_id="raw_official_exchange_rate", value=3.0, period="2024"),
            ]
        }
        consecutive = {
            "raw_official_exchange_rate": [
                observation(metric_id="raw_official_exchange_rate", value=2.0, period="2023"),
                observation(metric_id="raw_official_exchange_rate", value=3.0, period="2024"),
            ]
        }
        canada = WorldBankAdapter(config=PROVIDERS["ca"].config)
        united_states = WorldBankAdapter(config=PROVIDERS["us"].config)
        self.assertFalse(canada._fx_depreciation(raw=nonadjacent))
        self.assertEqual(canada._fx_depreciation(raw=consecutive)[0].value, 50.0)
        self.assertFalse(united_states._fx_depreciation(raw=consecutive))

    def test_malformed_and_empty_source_payloads_degrade_to_health_failure(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "countries_human_economic_model.sources.central_banks._client",
                return_value=FakeClient(response=result(text="{}")),
            ),
        ):
            bundle = BankOfCanadaAdapter(config=PROVIDERS["ca"].config)(
                options=options(directory=directory)
            )
        self.assertFalse(bundle.observations)
        self.assertFalse(bundle.source_health[0].success)
        self.assertIn("no observations", bundle.warnings[0].lower())


if __name__ == "__main__":
    unittest.main()
