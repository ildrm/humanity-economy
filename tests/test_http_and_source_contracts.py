from __future__ import annotations

import datetime as dt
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
        self.assertEqual(len(bundle.observations), 20)
        self.assertTrue(
            all(item.source_type == "international_auxiliary" for item in bundle.observations)
        )
        self.assertFalse(gated.observations)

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
