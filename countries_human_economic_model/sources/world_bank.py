"""Official World Bank WDI and WGI auxiliary-data adapter."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import requests

from countries_human_economic_model.application.provider import FetchBundle, FetchOptions
from countries_human_economic_model.domain.entities import (
    CountryConfig,
    Frequency,
    Observation,
    RevisionStatus,
    SourceHealth,
    SourceTier,
)
from countries_human_economic_model.infrastructure.http import HttpClient
from countries_human_economic_model.infrastructure.parsing import world_bank_series_values

WORLD_BANK_API = "https://api.worldbank.org/v2"


@dataclass(frozen=True, slots=True)
class Series:
    metric_id: str
    indicator: str
    label: str
    unit: str
    frequency: Frequency = Frequency.ANNUAL
    source_id: int = 2
    quality: float = 0.90
    is_estimate: bool = False
    emit: bool = True
    notes: str = ""


SERIES = (
    Series(
        "headline_inflation_yoy",
        "FP.CPI.TOTL.ZG",
        "Inflation, consumer prices (annual %)",
        "percent_yoy",
    ),
    Series("real_gdp_growth", "NY.GDP.MKTP.KD.ZG", "GDP growth (annual %)", "percent_yoy"),
    Series("money_growth", "FM.LBL.BMNY.ZG", "Broad money growth (annual %)", "percent_yoy"),
    Series(
        "unemployment_rate",
        "SL.UEM.TOTL.ZS",
        "Unemployment, ILO modeled estimate",
        "percent_labor_force",
        is_estimate=True,
    ),
    Series(
        "labour_force_participation",
        "SL.TLF.CACT.ZS",
        "Labor-force participation, ILO modeled estimate",
        "percent_population_15_plus",
        is_estimate=True,
    ),
    Series(
        "youth_unemployment",
        "SL.UEM.1524.ZS",
        "Youth unemployment, ILO modeled estimate",
        "percent_youth_labor_force",
        is_estimate=True,
    ),
    Series(
        "gini",
        "SI.POV.GINI",
        "Gini index",
        "index",
        frequency=Frequency.IRREGULAR,
        is_estimate=True,
    ),
    Series(
        "private_credit_to_gdp",
        "FS.AST.PRVT.GD.ZS",
        "Domestic credit to private sector",
        "percent_gdp",
    ),
    Series(
        "government_debt_to_gdp",
        "GC.DOD.TOTL.GD.ZS",
        "Central government debt",
        "percent_gdp",
    ),
    Series(
        "current_account",
        "BN.CAB.XOKA.GD.ZS",
        "Current-account balance",
        "percent_gdp",
    ),
    Series(
        "poverty_rate",
        "SI.POV.SOPO",
        "Poverty headcount at the societal poverty line",
        "percent_population",
        frequency=Frequency.IRREGULAR,
        quality=0.88,
        is_estimate=True,
        notes="Comparable societal poverty line; this is not a national poverty-rate definition.",
    ),
    Series(
        "food_insecurity",
        "SN.ITK.SVFI.ZS",
        "Prevalence of severe food insecurity",
        "percent_population",
        is_estimate=True,
        notes="FAO Food Insecurity Experience Scale estimate, generally reported as a three-year average.",
    ),
    Series(
        "prevalence_of_undernourishment",
        "SN.ITK.DEFC.ZS",
        "Prevalence of undernourishment",
        "percent_population",
        is_estimate=True,
        notes="FAO model estimate of habitual food consumption below dietary energy requirements.",
    ),
    Series(
        "financial_access",
        "FX.OWN.TOTL.ZS",
        "Account ownership at a financial institution or mobile-money provider",
        "percent_adults",
        frequency=Frequency.IRREGULAR,
        quality=0.88,
        is_estimate=True,
        notes="Global Findex survey estimate for people age 15 and older.",
    ),
    Series(
        "bank_nonperforming_loans",
        "FB.AST.NPER.ZS",
        "Bank nonperforming loans to total gross loans",
        "percent_loans",
        quality=0.88,
    ),
    Series(
        "equity_market_cap_to_gdp",
        "CM.MKT.LCAP.GD.ZS",
        "Market capitalization of listed domestic companies",
        "percent_gdp",
        quality=0.86,
    ),
    Series(
        "fiscal_balance",
        "GC.NLD.TOTL.GD.ZS",
        "Net lending (+) / net borrowing (-)",
        "percent_gdp",
        quality=0.88,
    ),
    Series(
        "top_10_income_share",
        "SI.DST.10TH.10",
        "Income share held by the highest 10%",
        "percent",
        frequency=Frequency.IRREGULAR,
        quality=0.88,
        is_estimate=True,
    ),
    Series(
        "raw_official_exchange_rate",
        "PA.NUS.FCRF",
        "Official exchange rate, period average",
        "lcu_per_usd",
        emit=False,
    ),
    Series(
        "raw_foreign_reserves_usd",
        "FI.RES.TOTL.CD",
        "Total reserves including gold",
        "current_usd",
        emit=False,
    ),
    Series(
        "raw_nominal_gdp_usd",
        "NY.GDP.MKTP.CD",
        "GDP at current prices",
        "current_usd",
        emit=False,
    ),
    Series(
        "rule_of_law",
        "GOV_WGI_RL.EST",
        "Rule of Law governance estimate",
        "standard_score",
        source_id=3,
        is_estimate=True,
    ),
    Series(
        "control_of_corruption",
        "GOV_WGI_CC.EST",
        "Control of Corruption governance estimate",
        "standard_score",
        source_id=3,
        is_estimate=True,
    ),
    Series(
        "government_effectiveness",
        "GOV_WGI_GE.EST",
        "Government Effectiveness governance estimate",
        "standard_score",
        source_id=3,
        is_estimate=True,
    ),
)


class WorldBankAdapter:
    source_id = "world_bank"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

    @staticmethod
    def _source_namespace(*, source_id: int) -> str:
        return "wgi" if source_id == 3 else "wdi"

    def _series_url(self, *, series: Series) -> str:
        return f"{WORLD_BANK_API}/country/{self.config.iso3.lower()}/indicator/{series.indicator}"

    @staticmethod
    def _observation(
        *,
        config: CountryConfig,
        series: Series,
        period: str,
        value: float,
        retrieved_at: str,
        source_url: str,
    ) -> Observation:
        period_end = f"{period}-12-31" if period.isdigit() and len(period) == 4 else None
        namespace = WorldBankAdapter._source_namespace(source_id=series.source_id).upper()
        notes = (
            f"Series {series.indicator}; release date unavailable. Historical reconstruction "
            "uses currently revised data, not a point-in-time vintage."
        )
        if series.notes:
            notes += f" {series.notes}"
        return Observation(
            metric_id=series.metric_id,
            value=value,
            unit=series.unit,
            country=config.key,
            currency=config.currency,
            period=period,
            period_start=f"{period}-01-01" if period_end else None,
            period_end=period_end,
            frequency=series.frequency,
            release_date=None,
            retrieved_at=retrieved_at,
            source_name=f"World Bank {namespace} — {series.label}",
            source_url=source_url,
            source_tier=SourceTier.INTERNATIONAL_OFFICIAL,
            source_type=(
                "international_governance_auxiliary"
                if series.source_id == 3
                else "international_auxiliary"
            ),
            source_quality=series.quality,
            is_official=True,
            is_estimate=series.is_estimate,
            is_seasonally_adjusted=None,
            revision_status=RevisionStatus.UNKNOWN,
            vintage=None,
            notes=notes,
        )

    @staticmethod
    def _derived_observation(
        *,
        config: CountryConfig,
        metric_id: str,
        value: float,
        unit: str,
        period: str,
        period_end: str | None,
        retrieved_at: str | None,
        source_name: str,
        source_url: str,
        source_quality: float,
        notes: str,
    ) -> Observation:
        return Observation(
            metric_id=metric_id,
            value=value,
            unit=unit,
            country=config.key,
            currency=config.currency,
            period=period,
            period_start=f"{period}-01-01" if period_end else None,
            period_end=period_end,
            frequency=Frequency.ANNUAL,
            release_date=None,
            retrieved_at=retrieved_at,
            source_name=source_name,
            source_url=source_url,
            source_tier=SourceTier.INTERNATIONAL_OFFICIAL,
            source_type="transparent_derived_feature",
            source_quality=source_quality,
            is_official=False,
            is_estimate=False,
            is_seasonally_adjusted=None,
            revision_status=RevisionStatus.UNKNOWN,
            vintage=None,
            notes=notes,
        )

    def _fx_depreciation(self, *, raw: dict[str, list[Observation]]) -> tuple[Observation, ...]:
        if self.config.currency.upper() == "USD":
            return ()
        exchange_rates = sorted(
            raw.get("raw_official_exchange_rate", ()),
            key=lambda item: item.effective_period_end or item.parsed_release_date,
        )
        result: list[Observation] = []
        for previous, current in zip(exchange_rates, exchange_rates[1:], strict=False):
            if (
                previous.value <= 0.0
                or not previous.period.isdigit()
                or not current.period.isdigit()
                or int(current.period) != int(previous.period) + 1
            ):
                continue
            result.append(
                self._derived_observation(
                    config=self.config,
                    metric_id="fx_depreciation",
                    value=100.0 * (current.value / previous.value - 1.0),
                    unit="percent_yoy",
                    period=current.period,
                    period_end=current.period_end,
                    retrieved_at=current.retrieved_at,
                    source_name="Derived from World Bank WDI official exchange rates",
                    source_url=current.source_url,
                    source_quality=current.source_quality,
                    notes=(
                        "Formula: 100 × (PA.NUS.FCRF[current] / PA.NUS.FCRF[prior] - 1). "
                        "Positive values mean annual local-currency depreciation against the US "
                        f"dollar. Inputs: PA.NUS.FCRF[{previous.period}]={previous.value:g} and "
                        f"PA.NUS.FCRF[{current.period}]={current.value:g} LCU per US dollar."
                        + (
                            " The official Iranian rate may not represent parallel-market "
                            "exchange conditions."
                            if self.config.key == "ir"
                            else ""
                        )
                    ),
                )
            )
        return tuple(result)

    def _foreign_reserves_to_gdp(
        self, *, raw: dict[str, list[Observation]]
    ) -> tuple[Observation, ...]:
        reserves = {item.period: item for item in raw.get("raw_foreign_reserves_usd", ())}
        gdp = {item.period: item for item in raw.get("raw_nominal_gdp_usd", ())}
        result: list[Observation] = []
        for period in sorted(set(reserves) & set(gdp)):
            numerator = reserves[period]
            denominator = gdp[period]
            if denominator.value <= 0.0:
                continue
            retrieval_times = tuple(
                item for item in (numerator.retrieved_at, denominator.retrieved_at) if item
            )
            retrieved_at = max(retrieval_times) if retrieval_times else None
            result.append(
                self._derived_observation(
                    config=self.config,
                    metric_id="foreign_reserves",
                    value=100.0 * numerator.value / denominator.value,
                    unit="percent_gdp",
                    period=period,
                    period_end=numerator.period_end,
                    retrieved_at=retrieved_at,
                    source_name="Derived World Bank WDI reserves-to-GDP ratio",
                    source_url=numerator.source_url,
                    source_quality=min(numerator.source_quality, denominator.source_quality),
                    notes=(
                        "Formula: 100 × FI.RES.TOTL.CD / NY.GDP.MKTP.CD for the same year. "
                        f"Inputs for {period}: FI.RES.TOTL.CD reserves={numerator.value:g} "
                        f"current USD; NY.GDP.MKTP.CD nominal GDP={denominator.value:g} current "
                        f"USD. Denominator source: {denominator.source_url}."
                    ),
                )
            )
        return tuple(result)

    @staticmethod
    def _can_isolate_failure(*, error: Exception, offline: bool) -> bool:
        if offline:
            return True
        if isinstance(error, (requests.Timeout, requests.ConnectionError)):
            return False
        if isinstance(error, requests.HTTPError):
            response = error.response
            status_code = response.status_code if response is not None else None
            return status_code is not None and 400 <= status_code < 500
        return True

    def _retrieve_group(
        self,
        *,
        client: HttpClient,
        source_id: int,
        source_series: tuple[Series, ...],
        observations: list[Observation],
        raw: dict[str, list[Observation]],
        health: list[SourceHealth],
        errors: list[str],
        unavailable: list[str],
        isolated_sources: set[int],
        offline: bool,
        fallback_used: bool = False,
    ) -> None:
        indicators = ";".join(item.indicator for item in source_series)
        url = f"{WORLD_BANK_API}/country/{self.config.iso3.lower()}/indicator/{indicators}"
        try:
            response = client.get(
                url=url,
                params={"format": "json", "mrv": 12, "per_page": 500, "source": source_id},
                accept="application/json",
            )
            grouped = world_bank_series_values(payload=response.json())
        except Exception as exc:
            if len(source_series) > 1 and self._can_isolate_failure(error=exc, offline=offline):
                isolated_sources.add(source_id)
                midpoint = len(source_series) // 2
                for subgroup in (source_series[:midpoint], source_series[midpoint:]):
                    self._retrieve_group(
                        client=client,
                        source_id=source_id,
                        source_series=subgroup,
                        observations=observations,
                        raw=raw,
                        health=health,
                        errors=errors,
                        unavailable=unavailable,
                        isolated_sources=isolated_sources,
                        offline=offline,
                        fallback_used=True,
                    )
                return
            errors.append(f"source {source_id} ({indicators}): {type(exc).__name__}: {exc}")
            health.extend(
                SourceHealth(
                    source_id=(
                        f"{self.source_id}_{self._source_namespace(source_id=source_id)}:"
                        f"{series.indicator}"
                    ),
                    success=False,
                    cache_used=False,
                    fallback_used=True,
                    last_success=None,
                    http_status=None,
                    parser_warning=None,
                    staleness_days=None,
                    error=str(exc),
                )
                for series in source_series
            )
            return

        for series in source_series:
            values = grouped.get(series.indicator, ())
            source_url = f"{self._series_url(series=series)}?format=json&source={source_id}"
            if not values:
                unavailable.append(series.indicator)
                health.append(
                    SourceHealth(
                        source_id=(
                            f"{self.source_id}_{self._source_namespace(source_id=source_id)}:"
                            f"{series.indicator}"
                        ),
                        success=True,
                        cache_used=response.cache_used,
                        fallback_used=fallback_used,
                        last_success=response.retrieved_at,
                        http_status=response.status_code,
                        parser_warning="Official endpoint returned no country observations.",
                        staleness_days=None,
                    )
                )
                continue
            series_observations = [
                self._observation(
                    config=self.config,
                    series=series,
                    period=period,
                    value=value,
                    retrieved_at=response.retrieved_at,
                    source_url=source_url,
                )
                for period, value in values
            ]
            raw[series.metric_id].extend(series_observations)
            if series.emit:
                observations.extend(series_observations)
            health.append(
                SourceHealth(
                    source_id=(
                        f"{self.source_id}_{self._source_namespace(source_id=source_id)}:"
                        f"{series.indicator}"
                    ),
                    success=True,
                    cache_used=response.cache_used,
                    fallback_used=fallback_used,
                    last_success=response.retrieved_at,
                    http_status=response.status_code,
                    parser_warning="Release dates are not supplied by this endpoint.",
                    staleness_days=None,
                )
            )

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        if options.central_bank_only:
            return FetchBundle(observations=(), source_health=(), warnings=())
        client = HttpClient(
            debug=options.debug,
            timeout_seconds=options.timeout_seconds,
            retry_count=options.retry_count,
            cache_dir=options.cache_dir,
            refresh_cache=options.refresh_cache,
            offline=options.offline,
        )
        observations: list[Observation] = []
        raw: dict[str, list[Observation]] = defaultdict(list)
        health: list[SourceHealth] = []
        errors: list[str] = []
        unavailable: list[str] = []
        isolated_sources: set[int] = set()
        source_ids = tuple(dict.fromkeys(item.source_id for item in SERIES))
        for source_id in source_ids:
            source_series = tuple(item for item in SERIES if item.source_id == source_id)
            self._retrieve_group(
                client=client,
                source_id=source_id,
                source_series=source_series,
                observations=observations,
                raw=raw,
                health=health,
                errors=errors,
                unavailable=unavailable,
                isolated_sources=isolated_sources,
                offline=options.offline,
            )
        observations.extend(self._fx_depreciation(raw=raw))
        observations.extend(self._foreign_reserves_to_gdp(raw=raw))
        warnings: list[str] = []
        if isolated_sources:
            source_list = ", ".join(str(item) for item in sorted(isolated_sources))
            warnings.append(
                "World Bank batch retrieval was split into smaller requests to isolate a "
                f"source response failure (source IDs: {source_list})."
            )
        if errors:
            warnings.append(
                f"World Bank auxiliary retrieval had {len(errors)} unresolved issue(s): "
                + "; ".join(errors)
            )
        if unavailable:
            sample = ", ".join(unavailable[:5])
            warnings.append(
                f"World Bank reported no observations for {len(unavailable)} configured "
                f"series ({sample}{'…' if len(unavailable) > 5 else ''})."
            )
        return FetchBundle(
            observations=tuple(observations),
            source_health=tuple(health),
            warnings=tuple(warnings),
        )
