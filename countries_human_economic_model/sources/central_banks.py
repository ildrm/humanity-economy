"""Structured national/supranational central-bank adapters."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

from countries_human_economic_model.application.provider import FetchBundle, FetchOptions
from countries_human_economic_model.domain.entities import (
    CountryConfig,
    Frequency,
    Observation,
    RevisionStatus,
    SourceHealth,
    SourceTier,
)
from countries_human_economic_model.infrastructure.http import HttpClient, HttpResult
from countries_human_economic_model.infrastructure.parsing import csv_rows, finite_number


def _client(*, options: FetchOptions) -> HttpClient:
    return HttpClient(
        debug=options.debug,
        timeout_seconds=options.timeout_seconds,
        retry_count=options.retry_count,
        cache_dir=options.cache_dir,
        refresh_cache=options.refresh_cache,
        offline=options.offline,
    )


def _health(*, source_id: str, response: HttpResult, warning: str | None = None) -> SourceHealth:
    return SourceHealth(
        source_id=source_id,
        success=True,
        cache_used=response.cache_used,
        fallback_used=False,
        last_success=response.retrieved_at,
        http_status=response.status_code,
        parser_warning=warning,
        staleness_days=None,
    )


def _failure(*, source_id: str, error: Exception) -> FetchBundle:
    return FetchBundle(
        observations=(),
        source_health=(
            SourceHealth(
                source_id=source_id,
                success=False,
                cache_used=False,
                fallback_used=True,
                last_success=None,
                http_status=None,
                parser_warning=None,
                staleness_days=None,
                error=str(error),
            ),
        ),
        warnings=(f"{source_id} retrieval failed: {type(error).__name__}: {error}",),
    )


class EcbPolicyAdapter:
    source_id = "ecb_policy_rate"
    url = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        try:
            response = _client(options=options).get(
                url=self.url,
                params={"format": "csvdata", "lastNObservations": 20},
                accept="text/csv",
            )
            rows = csv_rows(text=response.text)
            parsed = [row for row in rows if row.get("OBS_VALUE") not in {None, ""}]
            if not parsed:
                raise ValueError("ECB CSV contained no observations")
            observations = tuple(
                Observation(
                    metric_id="policy_rate",
                    value=finite_number(raw=row["OBS_VALUE"], field_name="OBS_VALUE"),
                    unit="percent",
                    country=self.config.key,
                    currency=self.config.currency,
                    period=row.get("TIME_PERIOD", "unknown"),
                    period_start=row.get("TIME_PERIOD") or None,
                    period_end=row.get("TIME_PERIOD") or None,
                    frequency=Frequency.DAILY,
                    release_date=None,
                    retrieved_at=response.retrieved_at,
                    source_name="European Central Bank Data Portal — deposit facility rate",
                    source_url=self.url,
                    source_tier=SourceTier.SUPRANATIONAL_OFFICIAL,
                    source_type="supranational_central_bank",
                    source_quality=0.98,
                    is_official=True,
                    is_estimate=False,
                    is_seasonally_adjusted=None,
                    revision_status=RevisionStatus.FINAL,
                    vintage=None,
                    notes="Shared euro-area monetary policy; not a national policy rate.",
                )
                for row in parsed
            )
            return FetchBundle(
                observations=observations,
                source_health=(
                    _health(
                        source_id=self.source_id,
                        response=response,
                        warning="Publication timestamps are not in the data response.",
                    ),
                ),
                warnings=(),
            )
        except Exception as exc:
            return _failure(source_id=self.source_id, error=exc)


class BankOfCanadaAdapter:
    source_id = "bank_of_canada_valet"
    url = "https://www.bankofcanada.ca/valet/observations/V39079/json"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        try:
            response = _client(options=options).get(
                url=self.url, params={"recent": 30}, accept="application/json"
            )
            payload: Any = response.json()
            rows = payload.get("observations", []) if isinstance(payload, dict) else []
            observations: list[Observation] = []
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("V39079"), dict):
                    continue
                observations.append(
                    Observation(
                        metric_id="policy_rate",
                        value=finite_number(raw=row["V39079"].get("v"), field_name="V39079"),
                        unit="percent",
                        country=self.config.key,
                        currency=self.config.currency,
                        period=str(row.get("d", "unknown")),
                        period_start=str(row.get("d")) if row.get("d") else None,
                        period_end=str(row.get("d")) if row.get("d") else None,
                        frequency=Frequency.DAILY,
                        release_date=None,
                        retrieved_at=response.retrieved_at,
                        source_name="Bank of Canada Valet — target for the overnight rate",
                        source_url=self.url,
                        source_tier=SourceTier.NATIONAL_OFFICIAL,
                        source_type="national_central_bank",
                        source_quality=0.99,
                        is_official=True,
                        is_estimate=False,
                        is_seasonally_adjusted=None,
                        revision_status=RevisionStatus.FINAL,
                        vintage=None,
                        notes="Series V39079.",
                    )
                )
            if not observations:
                raise ValueError("Bank of Canada response contained no observations")
            return FetchBundle(
                observations=tuple(observations),
                source_health=(_health(source_id=self.source_id, response=response),),
                warnings=(),
            )
        except Exception as exc:
            return _failure(source_id=self.source_id, error=exc)


class BrazilSgsAdapter:
    source_id = "bcb_sgs_selic"
    url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        try:
            start = options.as_of - dt.timedelta(days=45)
            response = _client(options=options).get(
                url=self.url,
                params={
                    "formato": "json",
                    "dataInicial": start.strftime("%d/%m/%Y"),
                    "dataFinal": options.as_of.strftime("%d/%m/%Y"),
                },
                accept="application/json",
            )
            payload: Any = response.json()
            if not isinstance(payload, list):
                raise ValueError("BCB SGS response is not a list")
            observations: list[Observation] = []
            for row in payload:
                if not isinstance(row, dict):
                    continue
                day, month, year = str(row["data"]).split("/")
                period = f"{year}-{month}-{day}"
                observations.append(
                    Observation(
                        metric_id="policy_rate",
                        value=finite_number(
                            raw=str(row["valor"]).replace(",", "."), field_name="valor"
                        ),
                        unit="percent",
                        country=self.config.key,
                        currency=self.config.currency,
                        period=period,
                        period_start=period,
                        period_end=period,
                        frequency=Frequency.DAILY,
                        release_date=None,
                        retrieved_at=response.retrieved_at,
                        source_name="Banco Central do Brasil SGS — Selic target (series 432)",
                        source_url=self.url,
                        source_tier=SourceTier.NATIONAL_OFFICIAL,
                        source_type="national_central_bank",
                        source_quality=0.99,
                        is_official=True,
                        is_estimate=False,
                        is_seasonally_adjusted=None,
                        revision_status=RevisionStatus.FINAL,
                        vintage=None,
                        notes="Official SGS series 432.",
                    )
                )
            if not observations:
                raise ValueError("BCB SGS response contained no observations")
            return FetchBundle(
                observations=tuple(observations),
                source_health=(_health(source_id=self.source_id, response=response),),
                warnings=(),
            )
        except Exception as exc:
            return _failure(source_id=self.source_id, error=exc)


@dataclass(frozen=True, slots=True)
class FredSeries:
    metric_id: str
    series_id: str
    frequency: Frequency
    unit: str
    transform: str
    lag: int
    central_bank_origin: bool


FRED_SERIES = (
    FredSeries(
        "headline_inflation_yoy",
        "CPIAUCSL",
        Frequency.MONTHLY,
        "percent_yoy",
        "growth",
        12,
        False,
    ),
    FredSeries(
        "core_inflation_yoy", "CPILFESL", Frequency.MONTHLY, "percent_yoy", "growth", 12, False
    ),
    FredSeries(
        "unemployment_rate",
        "UNRATE",
        Frequency.MONTHLY,
        "percent_labor_force",
        "level",
        0,
        False,
    ),
    FredSeries("policy_rate", "FEDFUNDS", Frequency.MONTHLY, "percent", "level", 0, True),
    FredSeries("money_growth", "M2SL", Frequency.MONTHLY, "percent_yoy", "growth", 12, True),
    FredSeries(
        "industrial_production", "INDPRO", Frequency.MONTHLY, "percent_yoy", "growth", 12, True
    ),
    FredSeries("retail_sales", "RSAFS", Frequency.MONTHLY, "percent_yoy", "growth", 12, False),
    FredSeries(
        "yield_curve_slope", "T10Y2Y", Frequency.DAILY, "percentage_points", "level", 0, True
    ),
    FredSeries("real_gdp_growth", "GDPC1", Frequency.QUARTERLY, "percent_yoy", "growth", 4, False),
)


class FredAdapter:
    source_id = "federal_reserve_fred"
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        client = _client(options=options)
        observations: list[Observation] = []
        health: list[SourceHealth] = []
        warnings: list[str] = []
        for series in FRED_SERIES:
            if options.central_bank_only and not series.central_bank_origin:
                continue
            try:
                response = client.get(
                    url=self.url, params={"id": series.series_id}, accept="text/csv"
                )
                rows = csv_rows(text=response.text)
                values = [
                    (
                        row.get("DATE") or row.get("observation_date") or "",
                        finite_number(raw=row[series.series_id], field_name=series.series_id),
                    )
                    for row in rows
                    if row.get(series.series_id) not in {None, "", "."}
                ]
                if len(values) <= series.lag:
                    raise ValueError("Insufficient FRED history")
                for index in range(series.lag, len(values)):
                    period, raw = values[index]
                    value = raw
                    if series.transform == "growth":
                        previous = values[index - series.lag][1]
                        if previous == 0.0:
                            continue
                        value = 100.0 * (raw / previous - 1.0)
                    observations.append(
                        Observation(
                            metric_id=series.metric_id,
                            value=value,
                            unit=series.unit,
                            country=self.config.key,
                            currency=self.config.currency,
                            period=period,
                            period_start=period,
                            period_end=period,
                            frequency=series.frequency,
                            release_date=None,
                            retrieved_at=response.retrieved_at,
                            source_name=f"Federal Reserve Bank of St. Louis FRED — {series.series_id}",
                            source_url=f"https://fred.stlouisfed.org/series/{series.series_id}",
                            source_tier=SourceTier.NATIONAL_OFFICIAL,
                            source_type=(
                                "national_central_bank"
                                if series.central_bank_origin
                                else "national_official_auxiliary_dissemination"
                            ),
                            source_quality=0.94,
                            is_official=True,
                            is_estimate=series.transform == "growth",
                            is_seasonally_adjusted=True,
                            revision_status=RevisionStatus.UNKNOWN,
                            vintage=None,
                            notes=(
                                f"{'Derived growth from' if series.transform == 'growth' else 'Level from'} "
                                f"official series {series.series_id}; currently revised FRED history."
                            ),
                        )
                    )
                health.append(
                    _health(
                        source_id=f"{self.source_id}:{series.series_id}",
                        response=response,
                        warning="Use ALFRED vintages for strict historical backtesting.",
                    )
                )
            except Exception as exc:
                warnings.append(f"FRED {series.series_id}: {type(exc).__name__}: {exc}")
        return FetchBundle(
            observations=tuple(observations),
            source_health=tuple(health),
            warnings=tuple(warnings[:3]),
        )
