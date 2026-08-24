# Architecture

## Design constraints

1. Economic mathematics is testable without HTTP, filesystem, CLI, or HTML.
2. Every final value traces through concept → driver → selected observation → original source and dates.
3. Country/source peculiarities cannot leak into generic concept formulas.
4. Single-country and comparison runs share one application pipeline.
5. Source failure lowers coverage/confidence and records health; corrupted configuration and invalid manual input fail loudly.

## Layers

```text
human_economic_dashboard.py (thin root launcher)
                    |
                    v
presentation --> application --> domain
      |              ^  ^
      v              |  |
 countries ---------+  |
 sources ------------+  |
      |                  |
      +-> infrastructure-+
```

`domain` depends only on the standard library. It owns immutable entities, the feature/concept registries, normalization, transparent aggregation, confidence, sensitivity, robustness, regimes, time-series operations, latent/state-space models, and non-causal relationships.

`application` owns the provider port, point-in-time evidence merge, one-country/suite/history orchestration, cautious comparison, validation, and backtest metrics. It imports no presentation, country, source, or infrastructure implementation.

`infrastructure` owns bounded HTTPS, retry/backoff, content-size enforcement, an atomic metadata cache, strict parsing, and strict JSON I/O. Configured HTTP hosts are allow-listed; downloaded content is never executed.

`sources` implements official API contracts and returns immutable domain observations plus source health. `countries` is the composition root for country metadata, official identifiers, source adapters, and seeds. `presentation` owns all CLI and rendering concerns.

## Runtime flow

```text
CLI configuration
  -> provider registry
  -> official/cache/seed/manual candidate evidence
  -> central-bank-only and as-of eligibility
  -> authority/quality/freshness merge
  -> derived features with lineage
  -> evidence-gated concepts
  -> confidence + sensitivity + robustness
  -> regime + comparison
  -> terminal / JSON / embedded HTML
```

## Observation and time semantics

`Observation` is frozen and validates finite numbers, units, dates, ranges, source metadata, revision state, frequency, vintage, and provenance. Period, release date, and retrieval timestamp are independent.

Visibility uses release date when supplied. When a source supplies no release date, a live/cache observation is eligible only if it was actually retrieved by the requested as-of date and its period is not later. A seed without a release date therefore cannot appear in an earlier historical run merely because its economic period is old. This conservative rule prevents look-ahead bias.

Original frequencies remain unchanged. An annual observation does not become monthly when it is selected as the latest legitimately available evidence.

## Merge policy

Candidates are filtered for as-of visibility and, if requested, central-bank provenance. Selection uses source-tier authority, declared quality, frequency, freshness, recency, and a bounded manual-override preference. Manual data do not blindly erase newer superior evidence solely by list order. All eligible observations remain in history; only the current view is selected.

## Extension contract

Country additions are data changes plus, only where needed, one source adapter. A genuine country-specific economic transformation belongs in a domain strategy, not an `if country == ...` block in renderers or generic scoring. Concept additions never modify providers.

## Security and reliability

- HTTPS only and official-host allowlist;
- 10 MB response/cache-entry cap, streaming reads, connect/read timeout, retry/backoff, conditional cache requests;
- cache filenames are SHA-256 keys resolved inside the configured root;
- atomic output/cache replacement;
- strict JSON with rejection of `NaN`/`Infinity`;
- HTML escaping and safe-link scheme validation;
- bounded parser rows and no XML external-entity parsing;
- country failures are isolated during parallel suite construction.

## Versioning

Application/model, report schema, concept methodology, and weights have independent versions. Material formula or weight changes require methodology/weight version changes, changelog entry, regression review, and model-card review.
