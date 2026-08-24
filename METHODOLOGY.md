# Methodology

## 1. Measurement ontology

Every concept declares exactly one measurement class:

- `DIRECT`: one official observation in its original unit;
- `DERIVED`: deterministic transformation of observations;
- `LATENT`: a construct estimated from several indicators;
- `NORMATIVE_PROXY`: an explicitly value-laden transparent proxy;
- `RISK_ESTIMATE`: an uncalibrated score for conditions associated with an event;
- `STRUCTURAL`: a descriptive economic-structure dimension without inherent good/bad direction.

Evidence status is separate: `DIRECTLY_MEASURED`, `STRONGLY_DERIVED`, `MODEL_ESTIMATED`, `PROXY_ESTIMATE`, `WEAK_EVIDENCE`, `INSUFFICIENT_EVIDENCE`, or `UNAVAILABLE`. Missing is never represented as economic zero.

## 2. Point-in-time evidence

For analysis date (A), an observation with source-supplied release date (R) is visible only if (R \le A). If (R) is absent, a retrieved/cached observation is visible only when its actual retrieval timestamp is no later than (A) and its economic period is not later than (A). This deliberately conservative rule avoids reconstructing publication dates from guesses.

Period, release, and retrieval fields never substitute for one another in output. True vintage series can be selected historically. Currently revised series disclose that their history is not a vintage reconstruction.

## 3. Evidence merge

After eligibility filtering, candidates are evaluated using source authority, declared source quality, freshness appropriate to original frequency, recency, frequency resolution, estimate status, and bounded manual-override preference. Live national evidence normally outranks supranational/international evidence, cache, and seed; however, order alone is not decisive.

Central-bank-only mode admits source types explicitly marked central bank or monetary authority, including the ECB for euro-area shared policy. Statistical agencies, World Bank, and generic manual evidence are excluded. A manual record may qualify only if its auditable `source_type` declares central-bank provenance.

## 4. Normalization

Available reusable methods are ordinary z-score, robust z-score, percentile, min-max, winsorized z-score, distance from target, and ratio to threshold.

Composite scores use each feature's versioned neutral reference (t_i) and scale (s_i > 0):

```text
z_i = (x_i - t_i) / s_i
```

This preserves absolute direction and cross-country comparability: a lower absolute poverty, food-insecurity, or institutional-risk input cannot receive a worse composite contribution merely because it rose relative to that country's own past. Country inflation targets override the generic inflation reference where formally encoded; there is no universal 2% target.

Historical context remains a separate descriptive perspective. With at least five observations, the report calculates a within-country robust z-score:

```text
z_history = (x - median) / (1.4826 × MAD)
```

If MAD is zero, the historical robust z-score is zero. It is shown alongside the historical percentile but is not substituted into a level/risk composite. Standardized composite inputs are bounded using:

```text
b_i = tanh(z_i / 2)
```

Transforms can retain the signed value, select only positive/negative excursions, take absolute target distance, square with sign, or saturate more quickly. This supports thresholds, asymmetric downside risk, target distance, and U-shaped stress without pretending all relations are linear.

Reports keep three perspectives distinct: the reference-normalized composite contribution, within-country robust z-score/historical percentile, and contemporaneous cross-country percentile. None is silently substituted for another.

## 5. Transparent baseline aggregation

Each input has a central, versioned base weight (w_i), direction (d_i \in \{-1,+1\}), and transform. Only after all mandatory features, minimum input count, and minimum weighted coverage pass are available weights renormalized:

```text
e_i = w_i / Σ_available w_i
contribution_i = 50 × e_i × d_i × b_i
score = clamp(50 + Σ contribution_i, 0, 100)
```

Contributions in the report therefore add exactly to `score - 50` apart from display rounding. Coverage is `Σ_available w / Σ_all w`. Missing inputs are absent, not zeros. A composite cannot be calculated from one weak convenience proxy when its evidence gate demands more.

Weight types are `theory_based` or `expert_prior` in version 1.0.1. None are claimed to be empirically calibrated. Research users can change the registry, but a material change must advance the weight/methodology version.

## 6. Confidence and data quality

Observation confidence combines declared source quality, tier factor, original-frequency freshness decay, estimate penalty, and an unknown-release penalty. Current tier factors are national 1.00, supranational 0.96, international auxiliary 0.90, manual verified 0.98, and seed 0.68. They are transparent heuristics, not probabilities.

Concept confidence is a weighted combination of observation evidence, coverage, directional concordance, historical depth, and a measurement-class method factor. Normative and risk constructs receive lower method factors than direct evidence. Confidence never changes the economic score.

Data quality is a separate 0–100 audit score using coverage, source authority, freshness, frequency suitability, revision metadata, and historical depth. It never means economic performance.

## 7. Sensitivity and robustness

For each calculated composite, deterministic Monte Carlo draws vary base weights by ±18% and add observation noise scaled by evidence confidence. The output reports median, p05, p25, p75, and p95. These are `sensitivity_interval` values, not statistical confidence intervals.

Robustness also compares equal weights and leave-one-feature-out scores. A combined spread no greater than 12 points is `HIGH`, no greater than 24 is `MODERATE`, and larger is `LOW`.

## 8. Major concept families

### Monetary and price conditions

`inflation` is direct headline inflation. `inflation_pressure` combines headline (0.45), core (0.30), food (0.15), and expectations (0.10). Persistence emphasizes core and expectations. Deflation risk uses only below-target inflation and weak growth. Monetary tightness emphasizes real policy rate; stress treats extreme real-rate conditions, inflation, currency pressure, and credit weakness jointly. Monetary credibility rewards proximity to target/expectations anchoring and currency stability; it is a model construct, not an institutional verdict.

### Business cycle

`economic_growth` is the direct real-GDP growth observation. Stagnation/recession combine weak activity, industrial production, labour slack, retail, curve, and credit evidence. `stagflation_risk` requires inflation and growth, with optional labour slack, and continuously aggregates high inflation plus weak growth/labour. Regime labels distinguish inflationary expansion, stagflation, ordinary recession, deflationary recession, stagnation, and normal expansion. Risk outputs are not calibrated probabilities.

### Labour

Direct unemployment and underutilization remain native rates. Employment pressure combines unemployment, underutilization, and inverse participation. Real-wage pressure combines real-wage loss, inflation, and unemployment. Vulnerability/precarity add labour slack and wage weakness. Youth stress requires youth-unemployment evidence rather than substituting total unemployment alone.

### Household economic pressure

The flagship `economic_pressure` weights headline inflation 0.18, food inflation 0.12, housing burden 0.14, inverse real-wage growth 0.16, unemployment 0.15, debt service 0.13, and FX depreciation 0.12. At least three indicators and 42% weighted coverage are required. Separate cost-of-living, housing, household finance/debt, affordability, savings capacity, and insecurity scores prevent one opaque aggregate and reduce duplicated influence.

### Distribution and class

Income inequality never relies conceptually on Gini alone: optional top/bottom shares and labour share are declared. Wealth inequality and wealth concentration require top-wealth-share evidence. Class gap/polarization, middle-class strength/erosion, and mobility remain separate constructs with distinct inputs. Limited data correctly produces insufficient evidence.

### Basic needs and famine safeguard

Poverty pressure privileges a direct official poverty rate. Food stress can use food inflation/prices, food insecurity, and import dependence. `food_insecurity` is direct. `famine_risk` requires both food-insecurity and undernourishment observations and 80% weighted coverage; macro inflation cannot bypass that gate. The result is not an IPC classification or declaration. Housing affordability, energy poverty, and basic-needs security are separate.

### Financial and sovereign structure

Fragility combines credit intensity/growth, non-performing loans, debt service, and real rates. Banking stress requires NPL evidence. Credit/debt dependency, financialization, asset-price detachment, systemic risk, and capital-flight pressure use distinct channels. Sovereign stress uses debt, fiscal balance, spread, and external balance. These are descriptive/risk measures, not ratings or default probabilities.

### Capitalism/economic structure

No `capitalism` scalar exists. Market capital intensity, financialization, capital concentration, private-credit intensity, state/private balance, market-concentration proxy, and capital-income intensity form a multidimensional profile. Structural direction is explicitly descriptive and does not say that more is intrinsically better or worse.

### Justice and fairness

Distributional justice, opportunity fairness, basic economic security, institutional economic fairness, and `economic_justice` are `NORMATIVE_PROXY`. The headline proxy uses Gini and poverty (0.18 each), bottom share and financial access (0.12 each), unemployment, real wages, rule of law, and corruption control (0.10 each). At least three inputs and 40% coverage are required. Weights are expert priors. The output cannot establish objective moral justice.

### Exclusion and economic-oppression risk

Economic exclusion, financial dependency, labour vulnerability, household coercive pressure, and institutional constraint remain observable proxy dimensions. `economic_oppression_risk` combines access, poverty, unemployment/underutilization, debt service, Gini, rule of law, and corruption control; it requires four inputs and 50% coverage. It describes conditions associated with vulnerability to coercion/exclusion and cannot infer political oppression, an actor, or intent.

## 9. Latent/statistical subsystem

The transparent baseline always remains available. When a sufficiently complete panel exists, the package provides a standardized first-principal-component estimator using covariance and power iteration, returning loadings, scores, explained variance, convergence, and iterations. A local-level Kalman filter supports irregular/missing time-series observations with explicit process/observation variances, filtered state, uncertainty, innovations, and likelihood.

Advanced models must not be forced onto insufficient samples. Their training period, parameters, diagnostics, version, uncertainty, and fallback must accompany any report integration.

## 10. Relationships, validation, and calibration

The relationship layer supplies Pearson and lead/lag correlations with explicitly non-causal language. Declared theoretical pathways are labelled separately from empirical associations. A valid causal claim would require an independently designed identification strategy, which is not part of version 1.0.1.

Classification metrics (precision, recall, ROC-AUC, Brier, false-positive rate) are available only for risk concepts with defensible binary outcomes. Version 1.0.1 risk scores are labelled uncalibrated diagnostics; they are not probabilities. Revised-data historical tests must never be described as genuine real-time backtests.

## 11. Versioning and reproducibility

Every report records model/schema/methodology/weight versions, Python version, analysis date, mode, random seed, sensitivity iterations, selected concepts, source health, and observation vintages. Stochastic sensitivity is deterministic for a fixed seed.
