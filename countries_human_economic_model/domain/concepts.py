"""Versioned concept taxonomy and transparent weight registry."""

from __future__ import annotations

from countries_human_economic_model.domain.entities import (
    ConceptDefinition,
    ConceptDirection,
    ConceptInput,
    MeasurementClass,
)
from countries_human_economic_model.domain.features import FEATURES

METHODOLOGY_VERSION = "1.0.0"
WEIGHT_VERSION = "1.0.0-theory-prior"


def _definition(
    *,
    concept_id: str,
    label: str,
    category: str,
    measurement_class: MeasurementClass,
    direction: ConceptDirection,
    inputs: tuple[tuple[str, float, int, str], ...],
    required: tuple[str, ...] = (),
    minimum_evidence: int = 1,
    minimum_coverage: float = 0.45,
    description: str | None = None,
    claim_language: str | None = None,
    limitations: tuple[str, ...] = (),
    weight_basis: str = "theory_based",
) -> ConceptDefinition:
    feature_ids = tuple(item[0] for item in inputs)
    unknown = set(feature_ids) - set(FEATURES)
    if unknown:
        raise ValueError(f"Unknown features for {concept_id}: {sorted(unknown)}")
    required_features = required
    return ConceptDefinition(
        id=concept_id,
        label=label,
        description=description or f"Transparent evidence-based estimate of {label.lower()}.",
        category=category,
        measurement_class=measurement_class,
        direction=direction,
        required_features=required_features,
        optional_features=tuple(item for item in feature_ids if item not in required_features),
        minimum_evidence=minimum_evidence,
        minimum_coverage=minimum_coverage,
        normalization_method="feature_reference_distance; robust_zscore when history permits",
        aggregation_method="renormalized weighted arithmetic mean on bounded signals",
        inputs=tuple(
            ConceptInput(
                feature_id=feature, weight=weight, direction=item_direction, transform=transform
            )
            for feature, weight, item_direction, transform in inputs
        ),
        output_scale="native" if measurement_class is MeasurementClass.DIRECT else "0-100",
        interpretation_thresholds=(20.0, 40.0, 60.0, 80.0),
        uncertainty_method="deterministic Monte Carlo sensitivity analysis",
        claim_language=claim_language
        or "Model estimate; interpret with its evidence and limitations.",
        limitations=limitations or ("This index is descriptive and does not establish causality.",),
        weight_basis=weight_basis,
        weight_version=WEIGHT_VERSION,
    )


def _direct(*, concept_id: str, label: str, category: str, feature_id: str) -> ConceptDefinition:
    return _definition(
        concept_id=concept_id,
        label=label,
        category=category,
        measurement_class=MeasurementClass.DIRECT,
        direction=ConceptDirection.DESCRIPTIVE,
        inputs=((feature_id, 1.0, 1, "linear"),),
        required=(feature_id,),
        minimum_evidence=1,
        minimum_coverage=1.0,
        description=f"Latest legitimately available official {label.lower()} observation.",
        claim_language=f"Reports the observed {label.lower()} value and does not convert it to a welfare score.",
    )


def _risk(
    *,
    concept_id: str,
    label: str,
    category: str,
    inputs: tuple[tuple[str, float, int, str], ...],
    required: tuple[str, ...] = (),
    minimum_evidence: int = 2,
    minimum_coverage: float = 0.5,
    limitations: tuple[str, ...] = (),
) -> ConceptDefinition:
    return _definition(
        concept_id=concept_id,
        label=label,
        category=category,
        measurement_class=MeasurementClass.RISK_ESTIMATE,
        direction=ConceptDirection.HIGHER_IS_WORSE,
        inputs=inputs,
        required=required,
        minimum_evidence=minimum_evidence,
        minimum_coverage=minimum_coverage,
        claim_language="Uncalibrated risk score, not a probability or declaration that the event will occur.",
        limitations=limitations,
    )


def _latent(
    *,
    concept_id: str,
    label: str,
    category: str,
    inputs: tuple[tuple[str, float, int, str], ...],
    better: bool = False,
    required: tuple[str, ...] = (),
    minimum_evidence: int = 2,
    minimum_coverage: float = 0.45,
) -> ConceptDefinition:
    return _definition(
        concept_id=concept_id,
        label=label,
        category=category,
        measurement_class=MeasurementClass.LATENT,
        direction=(
            ConceptDirection.HIGHER_IS_BETTER if better else ConceptDirection.HIGHER_IS_WORSE
        ),
        inputs=inputs,
        required=required,
        minimum_evidence=minimum_evidence,
        minimum_coverage=minimum_coverage,
    )


P = "Monetary and price conditions"
C = "Business cycle"
L = "Labour"
H = "Household pressure"
D = "Distribution and class"
B = "Basic needs"
F = "Financial structure"
S = "Sovereign structure"
E = "Economic structure"
J = "Justice and fairness"
EXCLUSION = "Economic exclusion and coercive pressure"


CONCEPTS = {
    item.id: item
    for item in (
        _direct(
            concept_id="inflation",
            label="Inflation",
            category=P,
            feature_id="headline_inflation_yoy",
        ),
        _latent(
            concept_id="inflation_pressure",
            label="Inflation Pressure",
            category=P,
            inputs=(
                ("headline_inflation_yoy", 0.45, 1, "linear"),
                ("core_inflation_yoy", 0.30, 1, "linear"),
                ("food_inflation_yoy", 0.15, 1, "linear"),
                ("inflation_expectations", 0.10, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="inflation_persistence",
            label="Inflation Persistence",
            category=P,
            inputs=(
                ("core_inflation_yoy", 0.55, 1, "linear"),
                ("inflation_expectations", 0.30, 1, "linear"),
                ("headline_inflation_yoy", 0.15, 1, "linear"),
            ),
        ),
        _risk(
            concept_id="deflation_risk",
            label="Deflation Risk",
            category=P,
            inputs=(
                ("headline_inflation_yoy", 0.60, -1, "negative_only"),
                ("core_inflation_yoy", 0.25, -1, "negative_only"),
                ("real_gdp_growth", 0.15, -1, "negative_only"),
            ),
        ),
        _latent(
            concept_id="monetary_tightness",
            label="Monetary Tightness",
            category=P,
            inputs=(
                ("real_policy_rate", 0.65, 1, "linear"),
                ("policy_rate", 0.20, 1, "linear"),
                ("credit_growth", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="monetary_stress",
            label="Monetary Stress",
            category=P,
            inputs=(
                ("real_policy_rate", 0.35, 1, "absolute"),
                ("headline_inflation_yoy", 0.30, 1, "linear"),
                ("fx_depreciation", 0.20, 1, "linear"),
                ("credit_growth", 0.15, -1, "negative_only"),
            ),
        ),
        _latent(
            concept_id="liquidity_pressure",
            label="Liquidity Pressure",
            category=P,
            inputs=(
                ("money_growth", 0.55, -1, "negative_only"),
                ("credit_growth", 0.45, -1, "negative_only"),
            ),
        ),
        _latent(
            concept_id="currency_stress",
            label="Currency Stress",
            category=P,
            inputs=(
                ("fx_depreciation", 0.55, 1, "linear"),
                ("foreign_reserves", 0.25, -1, "linear"),
                ("current_account", 0.20, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="monetary_credibility",
            label="Monetary Credibility",
            category=P,
            better=True,
            inputs=(
                ("headline_inflation_yoy", 0.45, -1, "absolute"),
                ("inflation_expectations", 0.35, -1, "absolute"),
                ("fx_depreciation", 0.20, -1, "absolute"),
            ),
        ),
        _latent(
            concept_id="purchasing_power_pressure",
            label="Purchasing-Power Pressure",
            category=P,
            inputs=(
                ("headline_inflation_yoy", 0.45, 1, "linear"),
                ("food_inflation_yoy", 0.25, 1, "linear"),
                ("real_wage_growth", 0.30, -1, "linear"),
            ),
        ),
        _direct(
            concept_id="economic_growth",
            label="Economic Growth",
            category=C,
            feature_id="real_gdp_growth",
        ),
        _latent(
            concept_id="economic_stagnation",
            label="Economic Stagnation",
            category=C,
            inputs=(
                ("real_gdp_growth", 0.45, -1, "negative_only"),
                ("industrial_production", 0.25, -1, "negative_only"),
                ("business_activity", 0.15, -1, "negative_only"),
                ("unemployment_rate", 0.15, 1, "linear"),
            ),
        ),
        _risk(
            concept_id="recession_risk",
            label="Recession Risk",
            category=C,
            inputs=(
                ("real_gdp_growth", 0.30, -1, "negative_only"),
                ("industrial_production", 0.20, -1, "negative_only"),
                ("unemployment_rate", 0.18, 1, "linear"),
                ("retail_sales", 0.12, -1, "negative_only"),
                ("yield_curve_slope", 0.10, -1, "negative_only"),
                ("credit_growth", 0.10, -1, "negative_only"),
            ),
        ),
        _risk(
            concept_id="stagflation_risk",
            label="Stagflation Risk",
            category=C,
            inputs=(
                ("headline_inflation_yoy", 0.40, 1, "positive_only"),
                ("real_gdp_growth", 0.35, -1, "negative_only"),
                ("unemployment_rate", 0.25, 1, "positive_only"),
            ),
            required=("headline_inflation_yoy", "real_gdp_growth"),
            minimum_evidence=2,
            minimum_coverage=0.7,
        ),
        _risk(
            concept_id="overheating_risk",
            label="Overheating Risk",
            category=C,
            inputs=(
                ("headline_inflation_yoy", 0.35, 1, "positive_only"),
                ("real_gdp_growth", 0.30, 1, "positive_only"),
                ("output_gap", 0.20, 1, "positive_only"),
                ("unemployment_rate", 0.15, -1, "negative_only"),
            ),
        ),
        _latent(
            concept_id="macro_volatility",
            label="Macro Volatility",
            category=C,
            inputs=(
                ("macro_volatility", 0.50, 1, "linear"),
                ("headline_inflation_yoy", 0.20, 1, "absolute"),
                ("real_gdp_growth", 0.20, 1, "absolute"),
                ("fx_depreciation", 0.10, 1, "absolute"),
            ),
        ),
        _latent(
            concept_id="economic_resilience",
            label="Economic Resilience",
            category=C,
            better=True,
            inputs=(
                ("real_gdp_growth", 0.35, 1, "linear"),
                ("unemployment_rate", 0.20, -1, "linear"),
                ("foreign_reserves", 0.15, 1, "linear"),
                ("government_debt_to_gdp", 0.15, -1, "linear"),
                ("macro_volatility", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="economic_prosperity",
            label="Economic Prosperity",
            category=C,
            better=True,
            inputs=(
                ("real_gdp_growth", 0.35, 1, "linear"),
                ("real_wage_growth", 0.25, 1, "linear"),
                ("unemployment_rate", 0.20, -1, "linear"),
                ("poverty_rate", 0.20, -1, "linear"),
            ),
        ),
        _direct(
            concept_id="unemployment",
            label="Unemployment",
            category=L,
            feature_id="unemployment_rate",
        ),
        _direct(
            concept_id="labour_underutilization",
            label="Labour Underutilization",
            category=L,
            feature_id="labour_underutilization",
        ),
        _latent(
            concept_id="employment_pressure",
            label="Employment Pressure",
            category=L,
            inputs=(
                ("unemployment_rate", 0.45, 1, "linear"),
                ("labour_underutilization", 0.30, 1, "linear"),
                ("labour_force_participation", 0.25, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="real_wage_pressure",
            label="Real-Wage Pressure",
            category=L,
            inputs=(
                ("real_wage_growth", 0.60, -1, "linear"),
                ("headline_inflation_yoy", 0.25, 1, "linear"),
                ("unemployment_rate", 0.15, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="labour_vulnerability",
            label="Labour Vulnerability",
            category=L,
            inputs=(
                ("unemployment_rate", 0.30, 1, "linear"),
                ("labour_underutilization", 0.30, 1, "linear"),
                ("real_wage_growth", 0.25, -1, "linear"),
                ("labour_force_participation", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="labour_precarity",
            label="Labour Precarity",
            category=L,
            inputs=(
                ("labour_underutilization", 0.40, 1, "linear"),
                ("unemployment_rate", 0.30, 1, "linear"),
                ("real_wage_growth", 0.30, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="youth_labour_stress",
            label="Youth Labour Stress",
            category=L,
            inputs=(
                ("youth_unemployment", 0.70, 1, "linear"),
                ("unemployment_rate", 0.30, 1, "linear"),
            ),
            required=("youth_unemployment",),
            minimum_evidence=1,
            minimum_coverage=0.65,
        ),
        _latent(
            concept_id="economic_pressure",
            label="Economic Pressure",
            category=H,
            inputs=(
                ("headline_inflation_yoy", 0.18, 1, "linear"),
                ("food_inflation_yoy", 0.12, 1, "linear"),
                ("housing_cost_burden", 0.14, 1, "linear"),
                ("real_wage_growth", 0.16, -1, "linear"),
                ("unemployment_rate", 0.15, 1, "linear"),
                ("debt_service_ratio", 0.13, 1, "linear"),
                ("fx_depreciation", 0.12, 1, "linear"),
            ),
            minimum_evidence=3,
            minimum_coverage=0.42,
        ),
        _latent(
            concept_id="cost_of_living_pressure",
            label="Cost-of-Living Pressure",
            category=H,
            inputs=(
                ("headline_inflation_yoy", 0.35, 1, "linear"),
                ("food_inflation_yoy", 0.25, 1, "linear"),
                ("energy_inflation_yoy", 0.15, 1, "linear"),
                ("housing_inflation_yoy", 0.15, 1, "linear"),
                ("real_wage_growth", 0.10, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="household_financial_pressure",
            label="Household Financial Pressure",
            category=H,
            inputs=(
                ("debt_service_ratio", 0.35, 1, "linear"),
                ("household_debt_to_income", 0.20, 1, "linear"),
                ("unemployment_rate", 0.20, 1, "linear"),
                ("real_wage_growth", 0.15, -1, "linear"),
                ("policy_rate", 0.10, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="household_debt_pressure",
            label="Household Debt Pressure",
            category=H,
            inputs=(
                ("household_debt_to_income", 0.50, 1, "linear"),
                ("debt_service_ratio", 0.35, 1, "linear"),
                ("real_policy_rate", 0.15, 1, "positive_only"),
            ),
        ),
        _latent(
            concept_id="affordability_pressure",
            label="Affordability Pressure",
            category=H,
            inputs=(
                ("housing_cost_burden", 0.35, 1, "linear"),
                ("headline_inflation_yoy", 0.25, 1, "linear"),
                ("real_wage_growth", 0.20, -1, "linear"),
                ("poverty_rate", 0.20, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="housing_pressure",
            label="Housing Pressure",
            category=H,
            inputs=(
                ("housing_cost_burden", 0.40, 1, "linear"),
                ("price_to_income", 0.30, 1, "linear"),
                ("housing_inflation_yoy", 0.20, 1, "linear"),
                ("real_wage_growth", 0.10, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="savings_capacity",
            label="Savings Capacity",
            category=H,
            better=True,
            inputs=(
                ("real_wage_growth", 0.40, 1, "linear"),
                ("debt_service_ratio", 0.25, -1, "linear"),
                ("unemployment_rate", 0.20, -1, "linear"),
                ("headline_inflation_yoy", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="economic_insecurity",
            label="Economic Insecurity",
            category=H,
            inputs=(
                ("unemployment_rate", 0.25, 1, "linear"),
                ("real_wage_growth", 0.20, -1, "linear"),
                ("poverty_rate", 0.20, 1, "linear"),
                ("housing_cost_burden", 0.15, 1, "linear"),
                ("food_insecurity", 0.20, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="income_inequality",
            label="Income Inequality",
            category=D,
            inputs=(
                ("gini", 0.45, 1, "linear"),
                ("top_10_income_share", 0.25, 1, "linear"),
                ("bottom_50_income_share", 0.20, -1, "linear"),
                ("labour_income_share", 0.10, -1, "linear"),
            ),
            minimum_evidence=1,
            minimum_coverage=0.4,
        ),
        _latent(
            concept_id="wealth_inequality",
            label="Wealth Inequality",
            category=D,
            inputs=(
                ("top_wealth_share", 0.70, 1, "linear"),
                ("gini", 0.15, 1, "linear"),
                ("financial_assets_to_gdp", 0.15, 1, "linear"),
            ),
            required=("top_wealth_share",),
            minimum_evidence=1,
            minimum_coverage=0.65,
        ),
        _latent(
            concept_id="income_class_gap",
            label="Income Class Gap",
            category=D,
            inputs=(
                ("gini", 0.35, 1, "linear"),
                ("top_10_income_share", 0.30, 1, "linear"),
                ("bottom_50_income_share", 0.25, -1, "linear"),
                ("labour_income_share", 0.10, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="class_polarization",
            label="Class Polarization",
            category=D,
            inputs=(
                ("top_10_income_share", 0.35, 1, "linear"),
                ("bottom_50_income_share", 0.30, -1, "linear"),
                ("gini", 0.20, 1, "linear"),
                ("poverty_rate", 0.15, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="middle_class_strength",
            label="Middle-Class Strength",
            category=D,
            better=True,
            inputs=(
                ("gini", 0.30, -1, "linear"),
                ("poverty_rate", 0.25, -1, "linear"),
                ("real_wage_growth", 0.25, 1, "linear"),
                ("housing_cost_burden", 0.20, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="middle_class_erosion",
            label="Middle-Class Erosion",
            category=D,
            inputs=(
                ("gini", 0.25, 1, "linear"),
                ("real_wage_growth", 0.25, -1, "linear"),
                ("housing_cost_burden", 0.25, 1, "linear"),
                ("household_debt_to_income", 0.25, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="economic_mobility",
            label="Economic Mobility",
            category=D,
            better=True,
            inputs=(
                ("financial_access", 0.25, 1, "linear"),
                ("government_effectiveness", 0.25, 1, "linear"),
                ("gini", 0.25, -1, "linear"),
                ("poverty_rate", 0.25, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="wealth_concentration",
            label="Wealth Concentration",
            category=D,
            inputs=(
                ("top_wealth_share", 0.65, 1, "linear"),
                ("equity_market_cap_to_gdp", 0.15, 1, "linear"),
                ("market_concentration_proxy", 0.20, 1, "linear"),
            ),
            required=("top_wealth_share",),
            minimum_evidence=1,
            minimum_coverage=0.6,
        ),
        _latent(
            concept_id="poverty_pressure",
            label="Poverty Pressure",
            category=B,
            inputs=(
                ("poverty_rate", 0.55, 1, "linear"),
                ("unemployment_rate", 0.20, 1, "linear"),
                ("real_wage_growth", 0.15, -1, "linear"),
                ("headline_inflation_yoy", 0.10, 1, "linear"),
            ),
            required=("poverty_rate",),
            minimum_evidence=1,
            minimum_coverage=0.5,
        ),
        _latent(
            concept_id="food_stress",
            label="Food Stress",
            category=B,
            inputs=(
                ("food_inflation_yoy", 0.30, 1, "linear"),
                ("food_price_index", 0.20, 1, "linear"),
                ("food_insecurity", 0.30, 1, "linear"),
                ("food_import_dependency", 0.20, 1, "linear"),
            ),
        ),
        _direct(
            concept_id="food_insecurity",
            label="Food Insecurity",
            category=B,
            feature_id="food_insecurity",
        ),
        _risk(
            concept_id="famine_risk",
            label="Famine Risk",
            category=B,
            inputs=(
                ("food_insecurity", 0.45, 1, "linear"),
                ("prevalence_of_undernourishment", 0.35, 1, "linear"),
                ("food_price_index", 0.10, 1, "linear"),
                ("food_import_dependency", 0.10, 1, "linear"),
            ),
            required=("food_insecurity", "prevalence_of_undernourishment"),
            minimum_evidence=2,
            minimum_coverage=0.8,
            limitations=(
                "This score is not an IPC famine classification or declaration of famine.",
                "Macroeconomic inflation alone can never satisfy its evidence gate.",
            ),
        ),
        _latent(
            concept_id="housing_affordability_stress",
            label="Housing Affordability Stress",
            category=B,
            inputs=(
                ("housing_cost_burden", 0.45, 1, "linear"),
                ("price_to_income", 0.35, 1, "linear"),
                ("house_price_growth", 0.20, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="energy_poverty_pressure",
            label="Energy Poverty Pressure",
            category=B,
            inputs=(
                ("energy_poverty_rate", 0.55, 1, "linear"),
                ("energy_inflation_yoy", 0.25, 1, "linear"),
                ("poverty_rate", 0.20, 1, "linear"),
            ),
            required=("energy_poverty_rate",),
            minimum_evidence=1,
            minimum_coverage=0.5,
        ),
        _latent(
            concept_id="basic_needs_security",
            label="Basic-Needs Security",
            category=B,
            better=True,
            inputs=(
                ("poverty_rate", 0.30, -1, "linear"),
                ("food_insecurity", 0.30, -1, "linear"),
                ("housing_cost_burden", 0.20, -1, "linear"),
                ("energy_poverty_rate", 0.20, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="financial_fragility",
            label="Financial Fragility",
            category=F,
            inputs=(
                ("private_credit_to_gdp", 0.20, 1, "linear"),
                ("credit_growth", 0.15, 1, "linear"),
                ("bank_nonperforming_loans", 0.30, 1, "linear"),
                ("debt_service_ratio", 0.20, 1, "linear"),
                ("real_policy_rate", 0.15, 1, "positive_only"),
            ),
        ),
        _latent(
            concept_id="banking_stress",
            label="Banking Stress",
            category=F,
            inputs=(
                ("bank_nonperforming_loans", 0.50, 1, "linear"),
                ("credit_growth", 0.20, -1, "negative_only"),
                ("real_policy_rate", 0.15, 1, "positive_only"),
                ("sovereign_spread", 0.15, 1, "linear"),
            ),
            required=("bank_nonperforming_loans",),
            minimum_evidence=1,
            minimum_coverage=0.5,
        ),
        _latent(
            concept_id="credit_dependency",
            label="Credit Dependency",
            category=F,
            inputs=(
                ("private_credit_to_gdp", 0.55, 1, "linear"),
                ("credit_growth", 0.25, 1, "linear"),
                ("household_debt_to_income", 0.20, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="debt_dependency",
            label="Debt Dependency",
            category=F,
            inputs=(
                ("private_credit_to_gdp", 0.30, 1, "linear"),
                ("government_debt_to_gdp", 0.25, 1, "linear"),
                ("household_debt_to_income", 0.25, 1, "linear"),
                ("debt_service_ratio", 0.20, 1, "linear"),
            ),
        ),
        _definition(
            concept_id="financialization",
            label="Financialization",
            category=F,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(
                ("private_credit_to_gdp", 0.30, 1, "linear"),
                ("financial_assets_to_gdp", 0.30, 1, "linear"),
                ("equity_market_cap_to_gdp", 0.20, 1, "linear"),
                ("household_debt_to_income", 0.20, 1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.45,
            claim_language="Descriptive structural index; a higher score is not inherently good or bad.",
        ),
        _latent(
            concept_id="asset_price_detachment",
            label="Asset-Price Detachment",
            category=F,
            inputs=(
                ("house_price_growth", 0.30, 1, "linear"),
                ("price_to_income", 0.35, 1, "linear"),
                ("equity_market_cap_to_gdp", 0.20, 1, "linear"),
                ("real_wage_growth", 0.15, -1, "linear"),
            ),
        ),
        _risk(
            concept_id="systemic_financial_risk",
            label="Systemic Financial Risk",
            category=F,
            inputs=(
                ("bank_nonperforming_loans", 0.30, 1, "linear"),
                ("private_credit_to_gdp", 0.20, 1, "linear"),
                ("credit_growth", 0.15, 1, "absolute"),
                ("sovereign_spread", 0.20, 1, "linear"),
                ("capital_flows", 0.15, -1, "negative_only"),
            ),
        ),
        _latent(
            concept_id="capital_flight_pressure",
            label="Capital-Flight Pressure",
            category=F,
            inputs=(
                ("capital_flows", 0.40, -1, "negative_only"),
                ("fx_depreciation", 0.30, 1, "linear"),
                ("foreign_reserves", 0.20, -1, "linear"),
                ("sovereign_spread", 0.10, 1, "linear"),
            ),
        ),
        _risk(
            concept_id="sovereign_stress",
            label="Sovereign Stress",
            category=S,
            inputs=(
                ("government_debt_to_gdp", 0.30, 1, "linear"),
                ("fiscal_balance", 0.25, -1, "linear"),
                ("sovereign_spread", 0.30, 1, "linear"),
                ("current_account", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="fiscal_burden",
            label="Fiscal Burden",
            category=S,
            inputs=(
                ("government_debt_to_gdp", 0.50, 1, "linear"),
                ("fiscal_balance", 0.30, -1, "linear"),
                ("sovereign_spread", 0.20, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="public_debt_pressure",
            label="Public-Debt Pressure",
            category=S,
            inputs=(
                ("government_debt_to_gdp", 0.65, 1, "linear"),
                ("sovereign_spread", 0.20, 1, "linear"),
                ("real_gdp_growth", 0.15, -1, "linear"),
            ),
        ),
        _latent(
            concept_id="intergenerational_burden",
            label="Intergenerational Burden",
            category=S,
            inputs=(
                ("government_debt_to_gdp", 0.45, 1, "linear"),
                ("fiscal_balance", 0.20, -1, "linear"),
                ("real_gdp_growth", 0.20, -1, "linear"),
                ("youth_unemployment", 0.15, 1, "linear"),
            ),
        ),
        _latent(
            concept_id="external_vulnerability",
            label="External Vulnerability",
            category=S,
            inputs=(
                ("current_account", 0.30, -1, "linear"),
                ("foreign_reserves", 0.25, -1, "linear"),
                ("fx_depreciation", 0.25, 1, "linear"),
                ("capital_flows", 0.20, -1, "negative_only"),
            ),
        ),
        _definition(
            concept_id="market_capital_intensity",
            label="Market Capital Intensity",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(
                ("equity_market_cap_to_gdp", 0.50, 1, "linear"),
                ("private_credit_to_gdp", 0.30, 1, "linear"),
                ("financial_assets_to_gdp", 0.20, 1, "linear"),
            ),
            minimum_evidence=1,
            minimum_coverage=0.45,
        ),
        _definition(
            concept_id="capital_concentration",
            label="Capital Concentration",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(
                ("top_wealth_share", 0.50, 1, "linear"),
                ("market_concentration_proxy", 0.30, 1, "linear"),
                ("top_10_income_share", 0.20, 1, "linear"),
            ),
            required=("top_wealth_share",),
            minimum_evidence=1,
            minimum_coverage=0.45,
        ),
        _definition(
            concept_id="private_credit_intensity",
            label="Private Credit Intensity",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(("private_credit_to_gdp", 1.0, 1, "linear"),),
            minimum_evidence=1,
            minimum_coverage=1.0,
        ),
        _definition(
            concept_id="state_private_balance",
            label="State/Private Balance",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(
                ("state_enterprise_share", 0.60, 1, "linear"),
                ("private_credit_to_gdp", 0.40, -1, "linear"),
            ),
            minimum_evidence=1,
            minimum_coverage=0.55,
        ),
        _definition(
            concept_id="market_concentration_proxy",
            label="Market Concentration Proxy",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(("market_concentration_proxy", 1.0, 1, "linear"),),
            minimum_evidence=1,
            minimum_coverage=1.0,
        ),
        _definition(
            concept_id="capital_income_intensity",
            label="Capital-Income Intensity",
            category=E,
            measurement_class=MeasurementClass.STRUCTURAL,
            direction=ConceptDirection.DESCRIPTIVE,
            inputs=(
                ("labour_income_share", 0.60, -1, "linear"),
                ("financial_assets_to_gdp", 0.40, 1, "linear"),
            ),
            minimum_evidence=1,
            minimum_coverage=0.55,
        ),
        _definition(
            concept_id="distributional_justice",
            label="Distributional Justice Proxy",
            category=J,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_BETTER,
            inputs=(
                ("gini", 0.35, -1, "linear"),
                ("bottom_50_income_share", 0.25, 1, "linear"),
                ("poverty_rate", 0.25, -1, "linear"),
                ("labour_income_share", 0.15, 1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.45,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="opportunity_fairness",
            label="Opportunity Fairness Proxy",
            category=J,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_BETTER,
            inputs=(
                ("financial_access", 0.30, 1, "linear"),
                ("labour_force_participation", 0.20, 1, "linear"),
                ("youth_unemployment", 0.20, -1, "linear"),
                ("rule_of_law", 0.15, 1, "linear"),
                ("government_effectiveness", 0.15, 1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.4,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="basic_economic_security",
            label="Basic Economic Security Proxy",
            category=J,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_BETTER,
            inputs=(
                ("poverty_rate", 0.30, -1, "linear"),
                ("food_insecurity", 0.25, -1, "linear"),
                ("housing_cost_burden", 0.20, -1, "linear"),
                ("unemployment_rate", 0.15, -1, "linear"),
                ("energy_poverty_rate", 0.10, -1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.4,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="institutional_economic_fairness",
            label="Institutional Economic Fairness Proxy",
            category=J,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_BETTER,
            inputs=(
                ("rule_of_law", 0.35, 1, "linear"),
                ("control_of_corruption", 0.35, 1, "linear"),
                ("government_effectiveness", 0.20, 1, "linear"),
                ("financial_access", 0.10, 1, "linear"),
            ),
            required=("rule_of_law", "control_of_corruption"),
            minimum_evidence=2,
            minimum_coverage=0.65,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="economic_justice",
            label="Economic Justice Proxy",
            category=J,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_BETTER,
            inputs=(
                ("gini", 0.18, -1, "linear"),
                ("poverty_rate", 0.18, -1, "linear"),
                ("bottom_50_income_share", 0.12, 1, "linear"),
                ("financial_access", 0.12, 1, "linear"),
                ("unemployment_rate", 0.10, -1, "linear"),
                ("real_wage_growth", 0.10, 1, "linear"),
                ("rule_of_law", 0.10, 1, "linear"),
                ("control_of_corruption", 0.10, 1, "linear"),
            ),
            minimum_evidence=3,
            minimum_coverage=0.4,
            claim_language="Transparent normative economic proxy, not an objective measurement of moral justice.",
            limitations=(
                "Weights encode explicit normative choices and are not universal moral facts.",
                "The score cannot establish whether a society is just.",
            ),
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="economic_exclusion",
            label="Economic Exclusion",
            category=EXCLUSION,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_WORSE,
            inputs=(
                ("financial_access", 0.35, -1, "linear"),
                ("labour_force_participation", 0.20, -1, "linear"),
                ("poverty_rate", 0.25, 1, "linear"),
                ("youth_unemployment", 0.20, 1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.45,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="financial_dependency",
            label="Financial Dependency",
            category=EXCLUSION,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_WORSE,
            inputs=(
                ("household_debt_to_income", 0.40, 1, "linear"),
                ("debt_service_ratio", 0.35, 1, "linear"),
                ("financial_access", 0.25, -1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.5,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="household_coercive_pressure",
            label="Household Coercive Pressure",
            category=EXCLUSION,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_WORSE,
            inputs=(
                ("debt_service_ratio", 0.25, 1, "linear"),
                ("housing_cost_burden", 0.25, 1, "linear"),
                ("poverty_rate", 0.20, 1, "linear"),
                ("unemployment_rate", 0.15, 1, "linear"),
                ("real_wage_growth", 0.15, -1, "linear"),
            ),
            minimum_evidence=2,
            minimum_coverage=0.4,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="institutional_constraint_proxy",
            label="Institutional Constraint Proxy",
            category=EXCLUSION,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_WORSE,
            inputs=(
                ("rule_of_law", 0.35, -1, "linear"),
                ("control_of_corruption", 0.35, -1, "linear"),
                ("government_effectiveness", 0.30, -1, "linear"),
            ),
            required=("rule_of_law", "control_of_corruption"),
            minimum_evidence=2,
            minimum_coverage=0.65,
            weight_basis="expert_prior",
        ),
        _definition(
            concept_id="economic_oppression_risk",
            label="Economic Oppression Risk",
            category=EXCLUSION,
            measurement_class=MeasurementClass.NORMATIVE_PROXY,
            direction=ConceptDirection.HIGHER_IS_WORSE,
            inputs=(
                ("financial_access", 0.14, -1, "linear"),
                ("poverty_rate", 0.16, 1, "linear"),
                ("unemployment_rate", 0.12, 1, "linear"),
                ("labour_underutilization", 0.12, 1, "linear"),
                ("debt_service_ratio", 0.12, 1, "linear"),
                ("gini", 0.12, 1, "linear"),
                ("rule_of_law", 0.11, -1, "linear"),
                ("control_of_corruption", 0.11, -1, "linear"),
            ),
            minimum_evidence=4,
            minimum_coverage=0.5,
            claim_language="Proxy risk for conditions associated with economic coercion or exclusion; never proof of political oppression or intent.",
            limitations=(
                "The model cannot infer government or private intent.",
                "Macroeconomic evidence cannot prove political oppression.",
            ),
            weight_basis="expert_prior",
        ),
    )
}


def concept_ids() -> tuple[str, ...]:
    return tuple(CONCEPTS)
