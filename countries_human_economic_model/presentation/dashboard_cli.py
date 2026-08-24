"""Canonical command-line interface."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from countries_human_economic_model.application.provider import FetchOptions
from countries_human_economic_model.application.suite_service import build_suite
from countries_human_economic_model.application.validation_service import validate_model
from countries_human_economic_model.countries.registry import (
    PROVIDERS,
    iter_providers,
    parse_country_selection,
)
from countries_human_economic_model.domain.concepts import CONCEPTS
from countries_human_economic_model.infrastructure.json_io import (
    load_json_object,
    write_json,
    write_text,
)
from countries_human_economic_model.presentation.console import (
    render_console,
    render_explanation,
    render_source_audit,
)
from countries_human_economic_model.presentation.html_report import render_html


def _date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected YYYY-MM-DD") from exc


def _concept_selection(*, value: str) -> list[str]:
    selected = (
        list(CONCEPTS)
        if value.strip().lower() == "all"
        else [item.strip() for item in value.split(",") if item.strip()]
    )
    unknown = [item for item in selected if item not in CONCEPTS]
    if unknown:
        raise ValueError(f"Unknown concept(s): {', '.join(unknown)}")
    return selected


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="human_economic_dashboard.py",
        description="Explainable, evidence-gated country human-economic analysis.",
    )
    parser.add_argument("--countries", default="all", help="Comma-separated country codes or all")
    parser.add_argument(
        "--concepts", default="all", help="Comma-separated concept identifiers or all"
    )
    parser.add_argument("--list-countries", action="store_true")
    parser.add_argument("--list-concepts", action="store_true")
    parser.add_argument("--central-bank-only", action="store_true")
    parser.add_argument(
        "--no-web", action="store_true", help="Use cache and documented seed fixtures only"
    )
    parser.add_argument(
        "--no-seed", action="store_true", help="Disable deterministic seed fallbacks"
    )
    parser.add_argument("--as-of", type=_date, default=dt.date.today())
    parser.add_argument("--history-start", type=_date)
    parser.add_argument("--output", help="Write versioned JSON report")
    parser.add_argument("--html", help="Write self-contained HTML report")
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout")
    parser.add_argument("--input-json", help="Manual verified observation JSON")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--source-audit", action="store_true")
    parser.add_argument("--explain", choices=tuple(CONCEPTS))
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--http-timeout", type=float, default=20.0)
    parser.add_argument("--retry-count", type=int, default=2)
    parser.add_argument("--cache-dir", default=str(Path(".cache") / "human-economic"))
    parser.add_argument("--refresh-cache", action="store_true")
    parser.add_argument("--random-seed", type=int, default=20_260_824)
    parser.add_argument("--sensitivity-iterations", type=int, default=400)
    parser.add_argument("--minimum-ranking-confidence", type=float, default=0.55)
    return parser


def _list_countries() -> str:
    return "\n".join(
        f"{key:2}  {provider.config.name:16} {provider.config.currency:3}  {provider.config.central_bank}"
        for key, provider in PROVIDERS.items()
    )


def _list_concepts() -> str:
    return "\n".join(
        f"{key:34} {definition.measurement_class.value:16} {definition.label}"
        for key, definition in CONCEPTS.items()
    )


def main(*, argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.list_countries:
            print(_list_countries())
            return 0
        if args.list_concepts:
            print(_list_concepts())
            return 0
        if args.explain:
            print(render_explanation(concept=CONCEPTS[args.explain]))
            return 0
        if args.http_timeout <= 0.0 or args.retry_count < 0:
            raise ValueError("HTTP timeout must be positive and retry count cannot be negative")
        if not 0.0 <= args.minimum_ranking_confidence <= 1.0:
            raise ValueError("minimum ranking confidence must be within [0, 1]")
        if args.sensitivity_iterations < 50:
            raise ValueError("sensitivity iterations must be at least 50")
        if args.history_start and args.history_start > args.as_of:
            raise ValueError("history start cannot be after as-of")
        selected_concepts = _concept_selection(value=args.concepts)
        country_keys = parse_country_selection(value=args.countries)
        providers = iter_providers(keys=country_keys)
        manual_payload = load_json_object(path=args.input_json)
        options = FetchOptions(
            as_of=args.as_of,
            central_bank_only=args.central_bank_only,
            offline=args.no_web,
            debug=args.debug,
            timeout_seconds=args.http_timeout,
            retry_count=args.retry_count,
            cache_dir=args.cache_dir,
            refresh_cache=args.refresh_cache,
            use_seed=not args.no_seed,
            history_start=args.history_start,
        )
        suite = build_suite(
            providers=providers,
            options=options,
            manual_payload=manual_payload,
            selected_concepts=selected_concepts,
            random_seed=args.random_seed,
            sensitivity_iterations=args.sensitivity_iterations,
            minimum_ranking_confidence=args.minimum_ranking_confidence,
        )
        errors = validate_model(suite=suite)
        if args.output:
            write_json(path=args.output, value=suite)
        if args.html:
            write_text(
                path=args.html,
                text=render_html(suite=suite, selected_concepts=selected_concepts),
            )
        if args.source_audit:
            print(render_source_audit(suite=suite))
        if args.validate:
            if errors:
                print("VALIDATION FAILED", file=sys.stderr)
                print("\n".join(f"- {item}" for item in errors), file=sys.stderr)
                return 1
            print("VALIDATION PASSED")
        elif args.json:
            print(json.dumps(suite, ensure_ascii=False, indent=2))
        elif not args.source_audit:
            print(render_console(suite=suite, selected_concepts=selected_concepts))
        return 0 if not errors else 1
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 2
