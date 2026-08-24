"""Data-driven country specifications and evidence-source composition."""

from __future__ import annotations

from dataclasses import dataclass

from countries_human_economic_model.application.provider import (
    CountryProvider,
    FetchBundle,
    FetchEvidence,
    FetchOptions,
)
from countries_human_economic_model.domain.entities import (
    CountryConfig,
    Frequency,
    Observation,
    RevisionStatus,
    SourceTier,
)
from countries_human_economic_model.sources.central_banks import (
    BankOfCanadaAdapter,
    BrazilSgsAdapter,
    EcbPolicyAdapter,
    FredAdapter,
)
from countries_human_economic_model.sources.world_bank import WorldBankAdapter

SEED_RETRIEVED_AT = "2026-08-24T20:00:00+00:00"


@dataclass(frozen=True, slots=True)
class CountrySpec:
    key: str
    iso2: str
    iso3: str
    name: str
    currency: str
    central_bank: str
    monetary_framework: str
    inflation_target: float | None
    inflation_target_note: str
    euro_area: bool
    aliases: tuple[str, ...]
    inflation: float
    growth: float
    money_growth: float | None
    policy_rate: float
    policy_date: str
    policy_source: str
    policy_url: str


class CompositeFetcher:
    def __init__(self, *, adapters: tuple[FetchEvidence, ...]) -> None:
        self.adapters = adapters

    def __call__(self, *, options: FetchOptions) -> FetchBundle:
        observations: list[Observation] = []
        health = []
        warnings: list[str] = []
        for adapter in self.adapters:
            bundle = adapter(options=options)
            observations.extend(bundle.observations)
            health.extend(bundle.source_health)
            warnings.extend(bundle.warnings)
        return FetchBundle(
            observations=tuple(observations),
            source_health=tuple(health),
            warnings=tuple(warnings),
        )


def _observation(
    *,
    config: CountryConfig,
    metric_id: str,
    value: float,
    unit: str,
    period: str,
    release_date: str | None,
    frequency: Frequency,
    source_name: str,
    source_url: str,
    source_type: str,
    quality: float,
    is_estimate: bool = False,
    notes: str | None = None,
) -> Observation:
    return Observation(
        metric_id=metric_id,
        value=value,
        unit=unit,
        country=config.key,
        currency=config.currency,
        period=period,
        period_start=None,
        period_end=None,
        frequency=frequency,
        release_date=release_date,
        retrieved_at=SEED_RETRIEVED_AT,
        source_name=source_name,
        source_url=source_url,
        source_tier=SourceTier.SEED,
        source_type=source_type,
        source_quality=quality,
        is_official=True,
        is_estimate=is_estimate,
        is_seasonally_adjusted=None,
        revision_status=RevisionStatus.UNKNOWN,
        vintage="seed-2026-08-24",
        notes=notes,
    )


def _standard_seeds(*, spec: CountrySpec, config: CountryConfig) -> list[Observation]:
    code = spec.iso3.upper()
    result = [
        _observation(
            config=config,
            metric_id="headline_inflation_yoy",
            value=spec.inflation,
            unit="percent_yoy",
            period="2025",
            release_date=None,
            frequency=Frequency.ANNUAL,
            source_name="World Bank WDI — Inflation, consumer prices (annual %)",
            source_url=f"https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG?locations={code}",
            source_type="international_auxiliary_seed",
            quality=0.86,
            notes="Offline fixture of currently revised WDI data; not a live or point-in-time vintage.",
        ),
        _observation(
            config=config,
            metric_id="real_gdp_growth",
            value=spec.growth,
            unit="percent_yoy",
            period="2025",
            release_date=None,
            frequency=Frequency.ANNUAL,
            source_name="World Bank WDI — GDP growth (annual %)",
            source_url=f"https://data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG?locations={code}",
            source_type="international_auxiliary_seed",
            quality=0.86,
            notes="Offline fixture of currently revised WDI data; not a live or point-in-time vintage.",
        ),
        _observation(
            config=config,
            metric_id="policy_rate",
            value=spec.policy_rate,
            unit="percent",
            period=spec.policy_date,
            release_date=spec.policy_date,
            frequency=Frequency.EVENT,
            source_name=spec.policy_source,
            source_url=spec.policy_url,
            source_type=(
                "supranational_central_bank_seed"
                if spec.euro_area
                else "national_central_bank_seed"
            ),
            quality=0.94,
        ),
    ]
    if spec.money_growth is not None:
        result.append(
            _observation(
                config=config,
                metric_id="money_growth",
                value=spec.money_growth,
                unit="percent_yoy",
                period="2025",
                release_date=None,
                frequency=Frequency.ANNUAL,
                source_name="World Bank WDI — Broad money growth (annual %)",
                source_url=f"https://data.worldbank.org/indicator/FM.LBL.BMNY.ZG?locations={code}",
                source_type="international_auxiliary_seed",
                quality=0.84,
                notes="Offline fixture of currently revised WDI data; not a live or point-in-time vintage.",
            )
        )
    return result


def _special_seeds(*, config: CountryConfig) -> list[Observation]:
    data: dict[str, tuple[tuple[object, ...], ...]] = {
        "ir": (
            (
                "headline_inflation_yoy",
                83.9,
                "percent_yoy",
                "1405-04",
                "2026-07-28",
                Frequency.MONTHLY,
                "CBI-reported seed snapshot",
                "https://cbi.ir/simplelist/LatestEconomicData_fa.aspx",
                "national_central_bank_seed",
                0.55,
                False,
            ),
            (
                "money_growth",
                53.3,
                "percent_yoy",
                "1404-end",
                "2026-06-22",
                Frequency.ANNUAL,
                "CBI-reported liquidity growth seed",
                "https://cbi.ir/simplelist/LatestEconomicData_fa.aspx",
                "national_central_bank_seed",
                0.50,
                False,
            ),
            (
                "real_gdp_growth",
                -0.7,
                "percent_real",
                "1404",
                "2026-06-23",
                Frequency.ANNUAL,
                "CBI-reported GDP seed",
                "https://cbi.ir/simplelist/LatestEconomicData_fa.aspx",
                "national_central_bank_seed",
                0.50,
                False,
            ),
            (
                "policy_rate",
                23.94,
                "percent",
                "1405-05-14",
                "2026-08-05",
                Frequency.WEEKLY,
                "Central Bank of Iran interbank rate",
                "https://www.cbi.ir/PolicyRates/policyrates_fa.aspx",
                "national_central_bank_seed",
                0.55,
                False,
            ),
        ),
        "us": (
            (
                "headline_inflation_yoy",
                3.4,
                "percent_yoy",
                "2026-07",
                "2026-08-12",
                Frequency.MONTHLY,
                "FRED / CPIAUCNS (underlying source: BLS)",
                "https://fred.stlouisfed.org/series/CPIAUCNS",
                "national_statistical_seed",
                0.92,
                False,
            ),
            (
                "real_gdp_growth",
                2.1,
                "percent_annualized_qoq",
                "2026-Q1",
                "2026-06-25",
                Frequency.QUARTERLY,
                "Federal Reserve Board — GDP at a glance",
                "https://www.federalreserve.gov/economy-at-a-glance-gross-domestic-product.htm",
                "national_central_bank_seed",
                0.90,
                False,
            ),
            (
                "policy_rate",
                3.63,
                "percent",
                "2026-08-19",
                "2026-08-20",
                Frequency.DAILY,
                "Federal Reserve Board H.15 — effective federal funds rate",
                "https://www.federalreserve.gov/releases/h15/",
                "national_central_bank_seed",
                0.98,
                False,
            ),
        ),
        "cn": (
            (
                "headline_inflation_yoy",
                0.5,
                "percent_yoy",
                "2026-07",
                "2026-08-10",
                Frequency.MONTHLY,
                "National Bureau of Statistics CPI",
                "https://www.stats.gov.cn/english/PressRelease/",
                "national_statistical_seed",
                0.90,
                False,
            ),
            (
                "core_inflation_yoy",
                0.9,
                "percent_yoy",
                "2026-07",
                "2026-08-10",
                Frequency.MONTHLY,
                "National Bureau of Statistics core CPI",
                "https://www.stats.gov.cn/english/PressRelease/",
                "national_statistical_seed",
                0.90,
                False,
            ),
            (
                "real_gdp_growth",
                4.3,
                "percent_yoy",
                "2026-Q2",
                "2026-07-15",
                Frequency.QUARTERLY,
                "PBOC monetary-policy macro context",
                "https://www.pbc.gov.cn/",
                "national_central_bank_seed",
                0.78,
                False,
            ),
            (
                "policy_rate",
                1.4,
                "percent",
                "2026-07-31",
                "2026-07-31",
                Frequency.DAILY,
                "People's Bank of China — 7-day reverse repo rate",
                "https://www.pbc.gov.cn/zhengcehuobisi/",
                "national_central_bank_seed",
                0.93,
                False,
            ),
            (
                "money_growth",
                7.7,
                "percent_yoy",
                "2026-07",
                "2026-08-14",
                Frequency.MONTHLY,
                "People's Bank of China — M2",
                "https://www.pbc.gov.cn/",
                "national_central_bank_seed",
                0.92,
                False,
            ),
        ),
        "de": (
            (
                "headline_inflation_yoy",
                2.8,
                "percent_hicp_yoy",
                "2026-07",
                "2026-08-19",
                Frequency.MONTHLY,
                "Deutsche Bundesbank — HICP",
                "https://www.bundesbank.de/en/statistics/economic-activity-and-prices/harmonised-consumer-prices",
                "national_central_bank_seed",
                0.97,
                False,
            ),
            (
                "core_inflation_yoy",
                2.6,
                "percent_hicp_yoy",
                "2026-07",
                "2026-08-19",
                Frequency.MONTHLY,
                "Deutsche Bundesbank — core HICP",
                "https://www.bundesbank.de/en/statistics/economic-activity-and-prices/harmonised-consumer-prices",
                "national_central_bank_seed",
                0.97,
                False,
            ),
            (
                "real_gdp_growth",
                0.5,
                "percent_forecast",
                "2026",
                "2026-06-12",
                Frequency.ANNUAL,
                "Deutsche Bundesbank June 2026 forecast",
                "https://www.bundesbank.de/en/press/press-releases/",
                "national_central_bank_seed",
                0.91,
                True,
            ),
            (
                "policy_rate",
                2.4,
                "percent",
                "2026-06-30",
                "2026-06-30",
                Frequency.MONTHLY,
                "Deutsche Bundesbank — ECB MRO rate",
                "https://www.bundesbank.de/en/statistics/money-and-capital-markets/interest-rates-and-yields/ecb-interest-rates-626986",
                "supranational_central_bank_seed",
                0.95,
                False,
            ),
        ),
        "jp": (
            (
                "headline_inflation_yoy",
                2.5,
                "percent_forecast",
                "2026",
                "2026-07-31",
                Frequency.QUARTERLY,
                "Bank of Japan July 2026 Outlook",
                "https://www.boj.or.jp/en/mopo/outlook/",
                "national_central_bank_seed",
                0.91,
                True,
            ),
            (
                "real_gdp_growth",
                0.6,
                "percent_forecast",
                "2026",
                "2026-07-31",
                Frequency.QUARTERLY,
                "Bank of Japan July 2026 Outlook",
                "https://www.boj.or.jp/en/mopo/outlook/",
                "national_central_bank_seed",
                0.91,
                True,
            ),
            (
                "policy_rate",
                1.0,
                "percent",
                "2026-07-31",
                "2026-07-31",
                Frequency.EVENT,
                "Bank of Japan policy statement",
                "https://www.boj.or.jp/en/mopo/mpmdeci/state_2026/index.htm",
                "national_central_bank_seed",
                0.98,
                False,
            ),
            (
                "money_growth",
                2.2,
                "percent_yoy",
                "2026-07",
                "2026-08-11",
                Frequency.MONTHLY,
                "Bank of Japan Money Stock",
                "https://www.boj.or.jp/en/statistics/money/ms/index.htm",
                "national_central_bank_seed",
                0.90,
                False,
            ),
        ),
        "gb": (
            (
                "headline_inflation_yoy",
                2.6,
                "percent_cpi_yoy",
                "2026-06",
                "2026-07-30",
                Frequency.MONTHLY,
                "Bank of England July 2026 Monetary Policy Report",
                "https://www.bankofengland.co.uk/monetary-policy-report/2026/july-2026",
                "national_central_bank_seed",
                0.97,
                False,
            ),
            (
                "real_gdp_growth",
                1.1,
                "percent_forecast",
                "2026",
                "2026-07-30",
                Frequency.QUARTERLY,
                "Bank of England central projection",
                "https://www.bankofengland.co.uk/monetary-policy-report/2026/july-2026",
                "national_central_bank_seed",
                0.92,
                True,
            ),
            (
                "policy_rate",
                3.75,
                "percent",
                "2026-07-29",
                "2026-07-30",
                Frequency.EVENT,
                "Bank of England MPC decision",
                "https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/july-2026",
                "national_central_bank_seed",
                0.99,
                False,
            ),
        ),
    }
    return [
        _observation(
            config=config,
            metric_id=str(row[0]),
            value=float(row[1]),
            unit=str(row[2]),
            period=str(row[3]),
            release_date=str(row[4]),
            frequency=row[5],
            source_name=str(row[6]),
            source_url=str(row[7]),
            source_type=str(row[8]),
            quality=float(row[9]),
            is_estimate=bool(row[10]),
        )
        for row in data.get(config.key, ())
    ]


def build_provider(*, spec: CountrySpec) -> CountryProvider:
    config = CountryConfig(
        key=spec.key,
        iso2=spec.iso2,
        iso3=spec.iso3,
        name=spec.name,
        currency=spec.currency,
        central_bank=spec.central_bank,
        monetary_framework=spec.monetary_framework,
        inflation_target=spec.inflation_target,
        inflation_target_note=spec.inflation_target_note,
        euro_area=spec.euro_area,
        aliases=spec.aliases,
        metadata={"national_plus_shared_policy": str(spec.euro_area).lower()},
    )
    seeds = _special_seeds(config=config) or _standard_seeds(spec=spec, config=config)
    adapters: list[FetchEvidence] = []
    if spec.key == "us":
        adapters.append(FredAdapter(config=config))
    if spec.key == "ca":
        adapters.append(BankOfCanadaAdapter(config=config))
    if spec.key == "br":
        adapters.append(BrazilSgsAdapter(config=config))
    if spec.euro_area:
        adapters.append(EcbPolicyAdapter(config=config))
    adapters.append(WorldBankAdapter(config=config))
    return CountryProvider(
        config=config,
        seed_observations=tuple(seeds),
        fetch_evidence=CompositeFetcher(adapters=tuple(adapters)),
    )
