"""Canonical registry and country-selection validation."""

from __future__ import annotations

from collections.abc import Iterable

from countries_human_economic_model.application.provider import CountryProvider
from countries_human_economic_model.countries.common import build_provider
from countries_human_economic_model.countries.specifications import SPECS

PROVIDERS: dict[str, CountryProvider] = {
    provider.config.key: provider for provider in (build_provider(spec=spec) for spec in SPECS)
}

ALIASES = {
    alias.lower().replace(" ", "_").replace("-", "_"): provider.config.key
    for provider in PROVIDERS.values()
    for alias in (
        provider.config.key,
        provider.config.iso2,
        provider.config.iso3,
        provider.config.name,
        *provider.config.aliases,
    )
}


def normalize_country_key(*, value: str) -> str:
    normalized = value.strip().lower().replace(" ", "_").replace("-", "_")
    if normalized not in ALIASES:
        raise ValueError(f"Unknown country '{value}'. Valid codes: {', '.join(PROVIDERS)}")
    return ALIASES[normalized]


def parse_country_selection(*, value: str) -> list[str]:
    if value.strip().lower() == "all":
        return list(PROVIDERS)
    selected: list[str] = []
    for item in value.split(","):
        key = normalize_country_key(value=item)
        if key not in selected:
            selected.append(key)
    if not selected:
        raise ValueError("Select at least one country")
    return selected


def get_provider(*, value: str) -> CountryProvider:
    return PROVIDERS[normalize_country_key(value=value)]


def iter_providers(*, keys: Iterable[str]) -> list[CountryProvider]:
    return [get_provider(value=key) for key in keys]
