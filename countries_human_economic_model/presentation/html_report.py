"""Safe self-contained responsive HTML report renderer."""

from __future__ import annotations

import html
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
TOKEN = re.compile(r"__[A-Z0-9_]+__")
FLAGSHIP = (
    "economic_pressure",
    "cost_of_living_pressure",
    "recession_risk",
    "stagflation_risk",
    "employment_pressure",
    "income_inequality",
    "household_debt_pressure",
    "food_stress",
    "financial_fragility",
    "economic_justice",
    "economic_oppression_risk",
)


def _escape(*, value: Any) -> str:
    return html.escape(str(value), quote=True)


def _safe_url(*, value: str) -> str | None:
    parsed = urlparse(value)
    return value if parsed.scheme == "https" and parsed.netloc else None


def _tone(*, score: float | None) -> str:
    if score is None:
        return "na"
    return (
        "low" if score < 40.0 else "mid" if score < 60.0 else "high" if score < 80.0 else "extreme"
    )


def _gauge(*, score: float | None, label: str) -> str:
    if score is None:
        return '<div class="gauge gauge--na" role="img" aria-label="Score unavailable"><span>—</span></div>'
    circumference = 251.2
    offset = circumference * (1.0 - score / 100.0)
    return f"""
    <svg class="gauge" viewBox="0 0 100 100" role="img" aria-label="{_escape(value=label)} score {score:.1f} out of 100">
      <circle class="gauge-track" cx="50" cy="50" r="40"></circle>
      <circle class="gauge-value gauge-value--{_tone(score=score)}" cx="50" cy="50" r="40" style="stroke-dashoffset:{offset:.2f}"></circle>
      <text x="50" y="55" text-anchor="middle">{score:.1f}</text>
    </svg>"""


def _uncertainty_bar(*, interval: Mapping[str, Any] | None, label: str) -> str:
    if not interval:
        return ""
    lower = max(0.0, min(100.0, float(interval["p05"])))
    upper = max(lower, min(100.0, float(interval["p95"])))
    median = max(0.0, min(100.0, float(interval["median"])))
    aria = f"{label} sensitivity interval {lower:.1f} to {upper:.1f}; median {median:.1f}"
    return f"""
      <div class="sensitivity" role="img" aria-label="{_escape(value=aria)}">
        <i style="left:{lower:.2f}%;width:{upper - lower:.2f}%"></i>
        <b style="left:{median:.2f}%"></b>
      </div>"""


def _trend_chart(*, history: Sequence[Mapping[str, Any]], label: str) -> str:
    points = [row for row in history if row.get("score") is not None]
    if len(points) < 2:
        return ""
    coordinates = []
    for index, row in enumerate(points):
        x = 5.0 + 190.0 * index / (len(points) - 1)
        score = max(0.0, min(100.0, float(row["score"])))
        y = 55.0 - score * 0.5
        coordinates.append(f"{x:.2f},{y:.2f}")
    first_date = _escape(value=points[0]["as_of"])
    last_date = _escape(value=points[-1]["as_of"])
    aria = f"{label} historical score from {first_date} through {last_date}"
    return f"""
      <figure class="trend"><svg viewBox="0 0 200 62" role="img" aria-label="{_escape(value=aria)}">
        <line x1="5" y1="55" x2="195" y2="55"></line>
        <line x1="5" y1="5" x2="195" y2="5"></line>
        <polyline points="{" ".join(coordinates)}"></polyline></svg>
        <figcaption><span>{first_date}</span><span>{last_date}</span></figcaption></figure>"""


def _concept_card(
    *, result: Mapping[str, Any], history: Sequence[Mapping[str, Any]], country_name: str
) -> str:
    score = result.get("score")
    score_number = float(score) if score is not None else None
    if result.get("value") is not None:
        display = f"{float(result['value']):g} {_escape(value=result.get('unit') or '')}"
        visual = f'<div class="direct-value">{display}</div>'
    else:
        visual = _gauge(score=score_number, label=str(result["label"]))
    driver_rows = []
    for item in result.get("drivers", [])[:4]:
        contribution = float(item["contribution"])
        direction = "up" if contribution >= 0 else "down"
        width = min(100.0, abs(contribution) * 8.0)
        driver_rows.append(
            f"""<li><span>{_escape(value=item["feature_id"].replace("_", " ").title())}</span>
            <i class="driver-bar {direction}" aria-hidden="true"><i style="width:{width:.1f}%"></i></i>
            <b class="{direction}">{contribution:+.1f}</b></li>"""
        )
    drivers = "".join(driver_rows)
    interval = result.get("sensitivity_interval")
    uncertainty = (
        f"Sensitivity p05–p95: {interval['p05']:.1f}–{interval['p95']:.1f}"
        if interval
        else "Sensitivity interval unavailable"
    )
    return f"""
    <article class="concept-card tone-{_tone(score=score_number)}" data-country-name="{_escape(value=country_name)}">
      <div class="concept-head"><div><p>{_escape(value=result["category"])}</p><h3>{_escape(value=result["label"])}</h3></div>
      <span class="badge">{_escape(value=result["measurement_class"])}</span></div>
      {visual}
      {_trend_chart(history=history, label=str(result["label"]))}
      <p class="interpretation">{_escape(value=result["interpretation"])}</p>
      <div class="confidence"><span>Confidence {float(result.get("confidence", 0)):.0%}</span><i style="width:{float(result.get("confidence", 0)) * 100:.1f}%"></i></div>
      {_uncertainty_bar(interval=interval, label=str(result["label"]))}
      <p class="micro">{_escape(value=result["evidence_status"].replace("_", " "))} · Coverage {float(result.get("coverage", 0)):.0%} · {_escape(value=uncertainty)}</p>
      {f'<ul class="drivers">{drivers}</ul>' if drivers else ""}
    </article>"""


def _country_overview(*, report: Mapping[str, Any]) -> str:
    metadata = report["metadata"]
    concepts = report.get("concepts", {})
    pressure = concepts.get("economic_pressure", {})
    score = pressure.get("score")
    quality = report["data_quality"]
    return f"""
    <button class="country-chip" data-country="{_escape(value=metadata["key"])}" aria-controls="country-{_escape(value=metadata["key"])}">
      <span><b>{_escape(value=metadata["name"])}</b><small>{_escape(value=metadata["currency"])} · {_escape(value=metadata["central_bank"])}</small></span>
      <span class="chip-stat"><small>Economic pressure</small><b>{"—" if score is None else f"{float(score):.1f}"}</b></span>
      <span class="chip-stat"><small>Data quality</small><b>{float(quality.get("score", 0)):.0f}</b></span>
    </button>"""


def _source_table(*, report: Mapping[str, Any]) -> str:
    rows = []
    for source in report.get("sources", []):
        url = _safe_url(value=str(source.get("url", "")))
        label = _escape(value=source.get("name", "Unknown"))
        source_cell = f'<a href="{_escape(value=url)}">{label}</a>' if url else label
        rows.append(
            f"<tr><td>{source_cell}</td><td>{_escape(value=source.get('tier'))}</td><td>{_escape(value=source.get('type'))}</td></tr>"
        )
    return "".join(rows) or '<tr><td colspan="3">No selected source evidence.</td></tr>'


def _observation_table(*, report: Mapping[str, Any]) -> str:
    rows = []
    for metric, item in report.get("observations", {}).items():
        rows.append(
            f"""<tr><th scope="row">{_escape(value=metric.replace("_", " ").title())}</th>
            <td>{float(item["value"]):g} {_escape(value=item["unit"])}</td><td>{_escape(value=item["period"])}</td>
            <td>{_escape(value=item["frequency"])}</td><td>{_escape(value=item.get("release_date") or "not supplied")}</td>
            <td>{float(item.get("effective_confidence", 0)):.0%}</td></tr>"""
        )
    return (
        "".join(rows)
        or '<tr><td colspan="6">No observations visible under the selected as-of rules.</td></tr>'
    )


def _country_section(*, report: Mapping[str, Any], selected_concepts: Sequence[str]) -> str:
    metadata = report["metadata"]
    concept_cards = "".join(
        _concept_card(
            result=report["concepts"][concept_id],
            history=report.get("historical", {}).get(concept_id, []),
            country_name=str(metadata["name"]),
        )
        for concept_id in selected_concepts
        if concept_id in report.get("concepts", {})
    )
    warnings = "".join(f"<li>{_escape(value=item)}</li>" for item in report.get("warnings", []))
    regime = report.get("regimes", {}).get("business_cycle", {})
    target = metadata.get("inflation_target")
    return f"""
    <section class="country-section" id="country-{_escape(value=metadata["key"])}" data-country="{_escape(value=metadata["key"])}">
      <header class="country-heading"><div><p class="eyebrow">COUNTRY PROFILE · {_escape(value=metadata["iso3"])}</p><h2>{_escape(value=metadata["name"])}</h2>
      <p>{_escape(value=metadata["central_bank"])} · {_escape(value=metadata.get("monetary_framework", "Framework unavailable"))}</p></div>
      <div class="regime"><small>Business-cycle regime</small><b>{_escape(value=str(regime.get("name", "UNAVAILABLE")).replace("_", " "))}</b>
      <span>{_escape(value=regime.get("explanation", ""))}</span></div></header>
      <div class="quality-grid">
        <div><small>Data quality</small><b>{float(report["data_quality"].get("score", 0)):.1f}/100</b><span>{_escape(value=report["data_quality"].get("status"))}</span></div>
        <div><small>Observed features</small><b>{len(report.get("observations", {}))}</b><span>Missing is never zero</span></div>
        <div><small>Inflation target</small><b>{"Not encoded" if target is None else f"{float(target):g}%"}</b><span>{_escape(value=metadata.get("inflation_target_note", ""))}</span></div>
        <div><small>Historical depth</small><b>{report.get("evidence_summary", {}).get("history_depth", 0)}</b><span>Maximum observations per feature</span></div>
      </div>
      <div class="concept-grid">{concept_cards}</div>
      <div class="evidence-appendix">
      <h3 class="print-only">{_escape(value=metadata["name"])} · evidence appendix</h3>
      <div class="details-grid">
        <details><summary>Observation evidence</summary><div class="table-wrap"><table><thead><tr><th>Feature</th><th>Value</th><th>Period</th><th>Frequency</th><th>Released</th><th>Confidence</th></tr></thead><tbody>{_observation_table(report=report)}</tbody></table></div></details>
        <details><summary>Source provenance</summary><div class="table-wrap"><table><thead><tr><th>Source</th><th>Tier</th><th>Type</th></tr></thead><tbody>{_source_table(report=report)}</tbody></table></div></details>
        <details><summary>Warnings and limitations</summary><ul class="warning-list">{warnings or "<li>No country-specific warnings.</li>"}</ul></details>
      </div></div>
    </section>"""


def _heatmap(*, suite: Mapping[str, Any]) -> str:
    concepts = [
        item
        for item in FLAGSHIP
        if any(item in report.get("concepts", {}) for report in suite["countries"])
    ]
    header = "".join(
        f"<th>{_escape(value=item.replace('_', ' ').title())}</th>" for item in concepts
    )
    rows = []
    for report in suite["countries"]:
        cells = []
        for concept_id in concepts:
            result = report.get("concepts", {}).get(concept_id, {})
            score = result.get("score")
            score_number = None if score is None else float(score)
            score_label = "unavailable" if score_number is None else f"{score_number:.1f}"
            score_display = "—" if score_number is None else f"{score_number:.0f}"
            cells.append(
                f'<td class="heat heat-{_tone(score=score_number)}" '
                f'aria-label="{_escape(value=concept_id)} {score_label}">{score_display}</td>'
            )
        rows.append(
            f"<tr><th>{_escape(value=report['metadata']['name'])}</th>{''.join(cells)}</tr>"
        )
    return (
        f'<table class="heatmap"><thead><tr><th>Country</th>{header}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _ranking_tables(*, suite: Mapping[str, Any]) -> str:
    sections = []
    for concept_id, rows in list(suite.get("comparison", {}).get("rankings", {}).items())[:8]:
        body = "".join(
            f"<tr><td>{index}</td><td>{_escape(value=row['country'])}</td><td>{float(row['score']):.1f}</td><td>{float(row['confidence']):.0%}</td><td>{float(row['coverage']):.0%}</td><td>{float(row['data_quality']):.1f}</td></tr>"
            for index, row in enumerate(rows, start=1)
        )
        sections.append(
            f'<section class="ranking"><h3>{_escape(value=concept_id.replace("_", " ").title())}</h3>'
            '<div class="table-wrap"><table><thead><tr><th>Rank</th><th>Country</th>'
            "<th>Score</th><th>Confidence</th><th>Coverage</th><th>Data quality</th>"
            f"</tr></thead><tbody>{body}</tbody></table></div></section>"
        )
    return "".join(sections) or "<p>No ranking met the comparison confidence gate.</p>"


def _relationship_graph(*, suite: Mapping[str, Any]) -> str:
    if not suite.get("countries"):
        return "<p>No declared relationships are available.</p>"
    relationships = suite["countries"][0].get("relationships", {}).get("declared", [])
    rows = []
    for index, item in enumerate(relationships):
        y = 22 + index * 62
        source = _escape(value=str(item["source"]).replace("_", " ").title())
        target = _escape(value=str(item["target"]).replace("_", " ").title())
        sign = "＋" if item.get("sign") == "positive" else "−"
        rows.append(
            f"""<g><rect x="10" y="{y}" width="350" height="42" rx="4"></rect>
            <text x="28" y="{y + 26}">{source}</text>
            <line x1="360" y1="{y + 21}" x2="620" y2="{y + 21}" marker-end="url(#arrow)"></line>
            <text class="relationship-sign" x="490" y="{y + 14}" text-anchor="middle">{sign}</text>
            <rect x="630" y="{y}" width="350" height="42" rx="4"></rect>
            <text x="648" y="{y + 26}">{target}</text></g>"""
        )
    height = max(90, 32 + len(rows) * 62)
    return f"""
    <div class="relationship-graph">
      <svg viewBox="0 0 990 {height}" role="img" aria-label="Declared theoretical relationship graph">
        <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z"></path></marker></defs>
        {"".join(rows)}
      </svg>
      <p>These arrows are declared theoretical or index-construction pathways—not estimated causal effects.</p>
    </div>"""


def render_html(*, suite: Mapping[str, Any], selected_concepts: Sequence[str]) -> str:
    template = (ROOT / "templates" / "report.html").read_text(encoding="utf-8")
    css = (ROOT / "assets" / "report.css").read_text(encoding="utf-8")
    javascript = (ROOT / "assets" / "report.js").read_text(encoding="utf-8")
    embedded = json.dumps(suite, ensure_ascii=False).replace("</", "<\\/")
    replacements = {
        "__STYLES__": css,
        "__SCRIPT__": javascript,
        "__AS_OF__": _escape(value=suite["as_of"]),
        "__GENERATED_AT__": _escape(value=suite["generated_at"]),
        "__MODE__": "CENTRAL BANK ONLY"
        if suite["mode"]["central_bank_only"]
        else "COMPLETE OFFICIAL ECOSYSTEM",
        "__COUNTRY_COUNT__": str(len(suite["countries"])),
        "__COUNTRY_OPTIONS__": "".join(
            f'<option value="{_escape(value=report["metadata"]["key"])}">{_escape(value=report["metadata"]["name"])}</option>'
            for report in suite["countries"]
        ),
        "__COUNTRY_CHIPS__": "".join(
            _country_overview(report=report) for report in suite["countries"]
        ),
        "__HEATMAP__": _heatmap(suite=suite),
        "__RANKINGS__": _ranking_tables(suite=suite),
        "__RELATIONSHIP_GRAPH__": _relationship_graph(suite=suite),
        "__COUNTRY_SECTIONS__": "".join(
            _country_section(report=report, selected_concepts=selected_concepts)
            for report in suite["countries"]
        ),
        "__EMBEDDED_JSON__": embedded,
        "__MODEL_VERSION__": _escape(value=suite["model_version"]),
        "__SCHEMA_VERSION__": _escape(value=suite["schema_version"]),
    }
    return TOKEN.sub(lambda match: replacements.get(match.group(0), match.group(0)), template)
