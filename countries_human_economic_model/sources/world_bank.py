"""Official international auxiliary World Bank Indicators API adapter."""

from __future__ import annotations

from dataclasses import dataclass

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
from countries_human_economic_model.infrastructure.parsing import latest_world_bank_values

WORLD_BANK_API = "https://api.worldbank.org/v2"


@dataclass(frozen=True, slots=True)
class Series:
    metric_id: str
    indicator: str
    label: str
    unit: str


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
    ),
    Series(
        "labour_force_participation",
        "SL.TLF.CACT.ZS",
        "Labor-force participation",
        "percent_population_15_plus",
    ),
    Series(
        "youth_unemployment", "SL.UEM.1524.ZS", "Youth unemployment", "percent_youth_labor_force"
    ),
    Series("gini", "SI.POV.GINI", "Gini index", "index"),
    Series(
        "private_credit_to_gdp",
        "FS.AST.PRVT.GD.ZS",
        "Domestic credit to private sector",
        "percent_gdp",
    ),
    Series("government_debt_to_gdp", "GC.DOD.TOTL.GD.ZS", "Central government debt", "percent_gdp"),
    Series("current_account", "BN.CAB.XOKA.GD.ZS", "Current-account balance", "percent_gdp"),
)


class WorldBankAdapter:
    source_id = "world_bank_wdi"

    def __init__(self, *, config: CountryConfig) -> None:
        self.config = config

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
        health: list[SourceHealth] = []
        failures: list[str] = []
        for series in SERIES:
            url = (
                f"{WORLD_BANK_API}/country/{self.config.iso3.lower()}/indicator/{series.indicator}"
            )
            try:
                response = client.get(
                    url=url,
                    params={"format": "json", "mrv": 12, "per_page": 12},
                    accept="application/json",
                )
                values = latest_world_bank_values(payload=response.json())
                if not values:
                    failures.append(f"{series.indicator}: empty")
                    continue
                for period, value in values:
                    period_end = (
                        f"{period}-12-31" if period.isdigit() and len(period) == 4 else None
                    )
                    observations.append(
                        Observation(
                            metric_id=series.metric_id,
                            value=value,
                            unit=series.unit,
                            country=self.config.key,
                            currency=self.config.currency,
                            period=period,
                            period_start=f"{period}-01-01" if period_end else None,
                            period_end=period_end,
                            frequency=Frequency.ANNUAL,
                            release_date=None,
                            retrieved_at=response.retrieved_at,
                            source_name=f"World Bank WDI — {series.label}",
                            source_url=f"{url}?format=json",
                            source_tier=SourceTier.INTERNATIONAL_OFFICIAL,
                            source_type="international_auxiliary",
                            source_quality=0.90,
                            is_official=True,
                            is_estimate="modeled" in series.label.lower(),
                            is_seasonally_adjusted=None,
                            revision_status=RevisionStatus.UNKNOWN,
                            vintage=None,
                            notes=(
                                f"Series {series.indicator}; release date unavailable. Historical "
                                "reconstruction uses currently revised data, not a point-in-time vintage."
                            ),
                        )
                    )
                health.append(
                    SourceHealth(
                        source_id=f"{self.source_id}:{series.indicator}",
                        success=True,
                        cache_used=response.cache_used,
                        fallback_used=False,
                        last_success=response.retrieved_at,
                        http_status=response.status_code,
                        parser_warning="Release dates are not supplied by this endpoint.",
                        staleness_days=None,
                    )
                )
            except Exception as exc:
                failures.append(f"{series.indicator}: {type(exc).__name__}: {exc}")
                health.append(
                    SourceHealth(
                        source_id=f"{self.source_id}:{series.indicator}",
                        success=False,
                        cache_used=False,
                        fallback_used=True,
                        last_success=None,
                        http_status=None,
                        parser_warning=None,
                        staleness_days=None,
                        error=str(exc),
                    )
                )
        warnings = ()
        if failures:
            sample = "; ".join(failures[:3])
            warnings = (f"World Bank auxiliary retrieval had {len(failures)} issue(s): {sample}",)
        return FetchBundle(
            observations=tuple(observations),
            source_health=tuple(health),
            warnings=warnings,
        )
