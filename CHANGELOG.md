# Changelog

All notable methodology and application changes are documented here. The project follows semantic versioning; methodology and weight versions are also reported independently.

## 1.0.1 — 2026-08-25

- Expanded the World Bank adapter with batched WDI/WGI retrieval for societal poverty, food insecurity, undernourishment, financial access, governance, bank NPLs, market capitalization, fiscal balance, and top-decile income share.
- Added transparent annual FX-depreciation and reserves-to-GDP derivations from official WDI inputs.
- Fixed exact evidence-coverage thresholds being rejected because of floating-point representation and added explicit missing-input diagnostics.
- Distinguished valid no-data responses from malformed World Bank payloads and added per-series source-health reporting.
- Kept composite scoring on versioned absolute feature references while reporting historical z-scores separately, preventing low absolute poverty, food-risk, or governance values from being inverted by country-specific histories.

## 1.0.0 — 2026-08-25

- Initial clean-architecture release with 18 registered countries and 77 unique concepts (the requested taxonomy repeats `financialization` and `labour_vulnerability` across categories).
- Added immutable observations, release-aware as-of filtering, mixed-frequency metadata, merge precedence, caching, source health, manual overrides, and central-bank-only mode.
- Added transparent deterministic scoring, evidence gates, confidence, Monte Carlo sensitivity, robustness checks, PCA, local-level state-space filtering, relationship analysis, and backtest metrics.
- Added terminal, versioned JSON, and responsive self-contained HTML reports.
- Added a color-preserving A4 landscape print layout with compact cards, print-safe tables, and automatic disclosure expansion.
- Corrected negative-side transforms so contractionary signals increase rather than reduce applicable risk scores.
- Added offline fixtures, live official adapters, scientific validation, architecture tests, and full project documentation.
