# Model Card

## Model

Countries Human-Economic Model 1.0.1; methodology 1.0.1; weight registry `1.0.0-theory-prior`.

## Intended use

Research, education, official-data auditing, macroeconomic monitoring, cross-country exploratory comparison, transparent scenario/sensitivity work, and investigation of what central-bank evidence alone can support versus the broader official statistical ecosystem.

## Non-intended use

The system is not a welfare oracle, political classifier, famine declaration mechanism, credit rating, trading system, personalized advice engine, causal policy evaluator, or substitute for field assessments. It must not be used to accuse a government, firm, or population of oppression; infer intention; or rank societies by moral worth.

## Outputs

Direct values remain in native units. Derived, latent, normative-proxy, risk, and structural concepts use transparent 0–100 indices when evidence gates pass. Confidence is separate from score. Sensitivity ranges describe plausible implementation variation and are not frequentist confidence intervals. Risk scores are not probabilities unless an external calibration study is explicitly supplied and documented.

## Data and coverage limits

Central banks are strongest on monetary conditions, prices, liquidity, and some activity/financial measures. They generally cannot alone measure poverty, wealth distribution, food insecurity, housing burden, or institutional fairness. Auxiliary official sources improve breadth but may be annual, revised, modeled, differently defined, or released without observation-level publication timestamps. Offline seeds are snapshots with an explicit penalty.

## Bias and comparability

Availability bias favors economies with open structured APIs and regular official releases. Measurement definitions, informality, household structures, monetary regimes, exchange-rate arrangements, survey quality, wealth coverage, and revision practices differ. A common score does not eliminate those differences. Rankings are confidence-gated and disclose coverage/data quality, but should remain secondary to country-specific interpretation.

## Normative constructs

Justice/fairness weights are expert-prior normative choices. They emphasize distribution, basic security, access, labour outcomes, and institutional economic evidence. Other defensible value systems could choose different dimensions or weights. The model exposes all choices and cannot establish objective moral truth.

Economic-oppression risk measures conditions associated with vulnerability to economic coercion/exclusion. It neither observes oppression directly nor identifies responsible actors or intent.

## Famine safeguard

`famine_risk` requires both food-insecurity and undernourishment evidence. Food inflation, currency depreciation, or poverty alone cannot pass the gate. Even a calculated score is not an IPC classification or declaration of famine.

## Uncertainty and validation

Weight and observation perturbations, equal-weight alternatives, and leave-one-feature-out variants support sensitivity/robustness review. Formula, direction, boundary, missingness, staleness, source precedence, as-of, parser, schema, CLI, offline, HTML, and dependency rules have deterministic tests. Historical classification metrics are available only for concepts with defensible event labels; the repository does not claim completed cross-country probability calibration.

## Responsible interpretation

Read score, measurement class, evidence status, coverage, confidence, source lineage, sensitivity, and limitations together. Prefer `INSUFFICIENT_EVIDENCE` to imputation without a defensible model. Never treat association or index contribution “by construction” as causation.
