# Countries Human-Economic Model

Countries Human-Economic Model is a command-line, provenance-first Python research system for comparing economic conditions without confusing observed statistics with latent, normative, or risk constructs. It retrieves structured official evidence where reliable adapters exist, uses documented cache/seed fallbacks offline, and produces terminal, versioned JSON, and self-contained responsive HTML reports.

The model asks: what can official evidence support about inflation, growth, labour, household pressure, distribution, basic needs, financial structure, sovereign vulnerability, and institutional-economic proxies? It does **not** claim to measure moral justice, political oppression, famine, or “capitalism” directly.

## Scientific contract

- Direct observations stay in their native units. Inflation of 3.4% is not silently turned into “inflation = 63.”
- Composite outputs declare one of `DERIVED`, `LATENT`, `NORMATIVE_PROXY`, `RISK_ESTIMATE`, or `STRUCTURAL`.
- Missing observations never become zero. A concept either passes its documented evidence gate or returns `INSUFFICIENT_EVIDENCE`.
- `economic_justice` is a transparent normative proxy. `economic_oppression_risk` describes vulnerability-associated conditions and cannot prove oppression or infer intent.
- `famine_risk` requires official food-insecurity and undernourishment evidence. Inflation alone cannot produce it.
- Financialization and capital concentration are descriptive structural dimensions. There is no morally ranked capitalism score.
- Correlations and declared pathways are not causal estimates.

## Installation

Python 3.11 or newer is required.

```text
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[test]"
```

On Linux/macOS, activate with `source .venv/bin/activate` and use `python3` if needed. Runtime requires only `requests`; statistical baseline, PCA, state-space filtering, scoring, and HTML rendering use the standard library.

## Usage

```text
python human_economic_dashboard.py
python human_economic_dashboard.py --no-web --countries us,jp,de
python human_economic_dashboard.py --countries us --concepts economic_pressure,stagflation_risk
python human_economic_dashboard.py --central-bank-only --countries de,fr,it
python human_economic_dashboard.py --as-of 2025-12-31 --no-web
python human_economic_dashboard.py --no-web --output report.json --html report.html
python human_economic_dashboard.py --input-json examples/manual_overrides.json
python human_economic_dashboard.py --list-countries
python human_economic_dashboard.py --list-concepts
python human_economic_dashboard.py --explain economic_justice
python human_economic_dashboard.py --source-audit --countries ca
python human_economic_dashboard.py --validate --no-web
```

The installed `human-economic-model` command is equivalent to the root launcher.

Useful options:

| Option | Effect |
| --- | --- |
| `--no-web` | Prohibits network calls; use unexpired/expired cache where available, then documented seeds. |
| `--no-seed` | Disables seed fallback. |
| `--central-bank-only` | Allows only central-bank/monetary-authority evidence to affect concepts. |
| `--as-of YYYY-MM-DD` | Applies strict point-in-time visibility rules. |
| `--history-start YYYY-MM-DD` | Reconstructs release-date histories when point-in-time evidence exists. |
| `--cache-dir`, `--refresh-cache` | Controls the bounded metadata cache. |
| `--random-seed`, `--sensitivity-iterations` | Makes sensitivity analysis reproducible. |
| `--minimum-ranking-confidence` | Sets the comparison evidence gate. |

## Supported countries

`ir` Iran, `us` United States, `cn` China, `de` Germany, `jp` Japan, `gb` United Kingdom, `tr` Türkiye, `fr` France, `be` Belgium, `nl` Netherlands, `es` Spain, `it` Italy, `az` Azerbaijan, `am` Armenia, `fi` Finland, `se` Sweden, `ca` Canada, and `br` Brazil.

Euro-area reports distinguish national economic evidence from shared ECB/Eurosystem monetary policy. Inflation targets are country metadata rather than a universal hard-coded 2%.

## Sources and precedence

The merge engine considers authority, source quality, frequency, freshness, release/period dates, and explicit manual override status. The default hierarchy is manual verified, live national, live supranational, live international auxiliary, valid cached official evidence, and seed fixture—but an old weak observation does not win solely because of a hard-coded label.

Implemented structured live integrations:

- Federal Reserve Bank of St. Louis FRED CSV dissemination for US macro series;
- ECB Data Portal SDMX-CSV for the shared deposit-facility rate;
- Bank of Canada Valet for the overnight-rate target;
- Banco Central do Brasil SGS for the Selic target;
- World Bank Indicators API for batched WDI/WGI retrieval, including comparable macro/labour data, societal poverty, FAO food-security measures, Global Findex access, financial-system indicators, and governance estimates.

Other countries retain central-bank metadata and documented official policy-rate seed evidence while the live national parser is unavailable. This limitation is reported, never filled with fabricated live data. See [DATA_SOURCES.md](DATA_SOURCES.md).

### Evidence coverage

The model only resolves an insufficient result when the configured minimum inputs, weighted coverage, and any concept-specific mandatory inputs are all present. A refreshed 18-country run on 2026-08-25 reduced `INSUFFICIENT_EVIDENCE` country-concept cells from 1,037 to 559 (46.1%) by adding traceable official evidence; no generic gate was lowered.

The remaining gaps are concentrated in concepts for which the current providers do not expose comparable inputs, especially household debt service and housing burden, wealth concentration, real-wage and cost-of-living pressure, labour underutilization/precarity, energy poverty, market concentration, and savings capacity. They remain explicit rather than being filled with unrelated proxies. Run with web access to refresh international evidence; `--no-web` uses valid cache entries and documented core seeds, so a new clean offline installation will intentionally show more gaps until its cache is populated or verified manual data is supplied.

## Manual input

A one-country simple payload is accepted:

```json
{"headline_inflation_yoy": 3.4}
```

Auditable metadata are preferred:

```json
{
  "headline_inflation_yoy": {
    "value": 3.4,
    "unit": "percent_yoy",
    "period": "2026-07",
    "release_date": "2026-08-12",
    "frequency": "monthly",
    "source": "Manually verified official release",
    "source_url": "https://www.bls.gov/cpi/",
    "source_type": "national_official_statistical",
    "base_confidence": 0.98
  }
}
```

For comparisons, group observations under country codes. Non-finite numbers, booleans, invalid dates/frequencies, unknown feature names, and confidence outside `[0,1]` are rejected. In central-bank-only mode, manual inputs must declare a central-bank or monetary-authority `source_type` to be eligible.

## Concepts

The versioned registry currently contains 77 unique concepts across monetary/price conditions, business cycle, labour, household pressure, distribution/class, basic needs, financial structure, sovereign structure, economic structure, justice/fairness, and economic exclusion/coercive pressure. Run `--list-concepts` for the complete taxonomy and `--explain ID` for exact inputs, weights, directions, transforms, evidence gates, claim language, and limitations.

Every calculated composite exposes raw inputs, standardized signals, direction, base/effective weight, actual additive contribution, sensitivity percentiles, robustness, coverage, confidence, evidence status, source URLs, and limitations.

## Outputs

- Terminal: major concepts, native direct values/scores, confidence, evidence status, regime, data quality, and warnings.
- JSON: stable schema `1.0.0`; the formal schema is in [schemas/report.schema.json](schemas/report.schema.json).
- HTML: all CSS, JavaScript, SVG, and report data embedded in one file. It includes KPI cards, gauges, heatmap, confidence-gated rankings, decompositions, provenance, methodology, accessibility labels, and mobile breakpoints. Its dedicated A4 landscape print layout preserves colors and backgrounds, expands evidence appendices, repeats useful table headers, controls page breaks, and adds page-numbered footers for high-quality PDF export.

## Architecture

```text
presentation ──> application ──> domain
      │               ▲
      ├──> countries ─┤
      ├──> sources ───┤
      └──> infrastructure
```

The domain is pure standard-library economics/statistics. Application services coordinate use cases. Infrastructure owns HTTP/cache/JSON/parsing. Sources implement official contracts. Countries contain metadata, seeds, and composition only. Presentation owns CLI/terminal/HTML. Automated tests enforce inward dependencies. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Adding a country

1. Add one immutable `CountrySpec` in `countries/specifications.py`.
2. If a reliable structured national endpoint exists, add an adapter under `sources/` and compose it in `build_provider`.
3. Store official identifiers, target metadata, source URLs, and honest seed provenance in the country layer.
4. Add parser fixtures, offline pipeline coverage, source-contract tests, and a documented matrix row.

No concept mathematics or presentation code needs country-specific branches.

## Adding a concept

1. Define needed raw features in `domain/features.py`.
2. Register one `ConceptDefinition` in `domain/concepts.py`, including measurement class, direction, evidence gate, weights, transforms, claim language, and limitations.
3. Document the methodological rationale and weight basis.
4. Add direction, missing-data, boundary, confidence, sensitivity, and regression tests.

## Testing and quality

```text
python -m unittest discover -s tests -v
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

The deterministic normal suite never requires internet access. Separately marked live smoke tests run only when `CHM_LIVE_TESTS=1`.

## Limitations

Official datasets differ in definition, frequency, revisions, release metadata, and coverage. Many distribution, wealth, food, housing, debt-service, and institutional concepts will be unavailable in central-bank-only mode. WDI histories are currently revised rather than true vintages. Uncalibrated risk scores are not event probabilities. Country comparisons cannot remove structural heterogeneity. See [METHODOLOGY.md](METHODOLOGY.md) and [MODEL_CARD.md](MODEL_CARD.md).

## License

MIT. See [LICENSE](LICENSE).
