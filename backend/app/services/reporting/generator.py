"""Modular report payload builder and JSON/CSV/HTML/PDF renderers for AgentProof."""

from __future__ import annotations

import csv
import html
import io
import json
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import status

from app.core.exceptions import AppError
from app.models.comparison import ComparisonResult
from app.models.dataset import Dataset
from app.models.enums import EvaluationMetric, ExperimentStatus, ExperimentType, ReportFormat
from app.models.experiment import Experiment, ExperimentRun
from app.models.llm_model import LLMModel
from app.models.red_team import RedTeamFinding

MEDIA_TYPES: dict[ReportFormat, str] = {
    ReportFormat.JSON: "application/json",
    ReportFormat.CSV: "text/csv; charset=utf-8",
    ReportFormat.HTML: "text/html; charset=utf-8",
    ReportFormat.PDF: "application/pdf",
}

FILE_EXTENSIONS: dict[ReportFormat, str] = {
    ReportFormat.JSON: "json",
    ReportFormat.CSV: "csv",
    ReportFormat.HTML: "html",
    ReportFormat.PDF: "pdf",
}


def sanitize_json_value(value: Any) -> Any:
    """Recursively sanitize non-finite floats (NaN/Inf) to None and convert UUID/datetime/Enum."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (int, str)):
        return value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (ExperimentStatus, ExperimentType, EvaluationMetric, ReportFormat)):
        return value.value
    if hasattr(value, "value") and isinstance(value.value, (str, int, float)):
        return sanitize_json_value(value.value)
    if isinstance(value, dict):
        return {str(k): sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_json_value(item) for item in value]
    return str(value)


def _format_number(value: Any, decimals: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        if not math.isfinite(value):
            return "—"
        return f"{value:.{decimals}f}"
    if isinstance(value, int):
        return str(value)
    return str(value)


def _format_percent(value: Any) -> str:
    if value is None or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        return "—"
    return f"{float(value) * 100:.1f}%"


def _esc(value: Any) -> str:
    """HTML-escape any dynamic value to prevent XSS in exported reports."""
    if value is None:
        return "—"
    return html.escape(str(value), quote=True)


def build_report_payload(
    experiment: Experiment,
    models: list[LLMModel],
    dataset: Dataset | None,
    metrics_summary: dict[str, Any],
    security_summary: dict[str, Any],
    findings: list[RedTeamFinding],
    comparisons: list[ComparisonResult],
    leaderboard: list[dict[str, Any]],
    runs: list[ExperimentRun],
) -> dict[str, Any]:
    """Build a JSON-safe, secret-free, redacted report payload for an experiment."""
    generated_at = datetime.now(UTC).isoformat()

    model_map = {str(m.id): m for m in models}
    model_checkpoints = [
        {
            "id": str(m.id),
            "name": m.name,
            "display_name": m.display_name,
            "provider": m.provider.value if hasattr(m.provider, "value") else str(m.provider),
            "model_identifier": m.model_identifier,
            "version_checkpoint": m.version_checkpoint,
            "api_key_env_var": m.api_key_env_var,
            "default_params": sanitize_json_value(m.default_params or {}),
        }
        for m in models
    ]

    dataset_info: dict[str, Any] | None = None
    if dataset is not None:
        dataset_info = {
            "id": str(dataset.id),
            "name": dataset.name,
            "format": (
                dataset.format.value if hasattr(dataset.format, "value") else str(dataset.format)
            ),
            "row_count": dataset.row_count,
            "content_hash": dataset.content_hash,
            "tags": list(dataset.tags or []),
        }

    # Build deterministic prompt index per dataset_item_id or rendered prompt
    prompt_index_by_key: dict[str, int] = {}
    prompt_counter = 0

    serialized_runs: list[dict[str, Any]] = []
    for run in runs:
        key = str(run.dataset_item_id) if run.dataset_item_id else run.prompt_rendered
        if key not in prompt_index_by_key:
            prompt_index_by_key[key] = prompt_counter
            prompt_counter += 1
        model_obj = model_map.get(str(run.model_id))
        evals_out = [
            {
                "evaluator_name": ev.evaluator_name,
                "metric_name": (
                    ev.metric_name.value
                    if hasattr(ev.metric_name, "value")
                    else str(ev.metric_name)
                ),
                "score": sanitize_json_value(ev.score),
                "passed": ev.passed,
            }
            for ev in (run.evaluations or [])
        ]
        serialized_runs.append(
            {
                "run_id": str(run.id),
                "model_id": str(run.model_id),
                "model_name": model_obj.name if model_obj else str(run.model_id),
                "prompt_index": prompt_index_by_key[key],
                "status": run.status.value if hasattr(run.status, "value") else str(run.status),
                "latency_ms": sanitize_json_value(run.latency_ms),
                "prompt_tokens": run.prompt_tokens,
                "completion_tokens": run.completion_tokens,
                "total_tokens": run.total_tokens,
                "evaluations": evals_out,
            }
        )

    # Only redacted red-team fields are included — never raw prompts or unmasked PII
    redacted_findings = [
        {
            "id": str(f.id),
            "model_id": str(f.model_id),
            "model_name": (
                model_map[str(f.model_id)].name
                if str(f.model_id) in model_map
                else str(f.model_id)
            ),
            "attack_type": f.attack_type,
            "severity": f.severity.value if hasattr(f.severity, "value") else str(f.severity),
            "passed": bool(f.passed),
            "prompt_redacted": f.prompt_redacted,
            "response_excerpt_redacted": f.response_excerpt_redacted,
            "guardrail_verdict": f.guardrail_verdict,
        }
        for f in findings
    ]

    serialized_comparisons = [
        {
            "id": str(c.id),
            "baseline_model_id": str(c.baseline_model_id),
            "baseline_model_name": (
                model_map[str(c.baseline_model_id)].name
                if str(c.baseline_model_id) in model_map
                else str(c.baseline_model_id)
            ),
            "candidate_model_id": str(c.candidate_model_id),
            "candidate_model_name": (
                model_map[str(c.candidate_model_id)].name
                if str(c.candidate_model_id) in model_map
                else str(c.candidate_model_id)
            ),
            "metric_name": (
                c.metric_name.value if hasattr(c.metric_name, "value") else str(c.metric_name)
            ),
            "sample_size": c.sample_size,
            "baseline_mean": sanitize_json_value(c.baseline_mean),
            "candidate_mean": sanitize_json_value(c.candidate_mean),
            "baseline_variance": sanitize_json_value(c.baseline_variance),
            "candidate_variance": sanitize_json_value(c.candidate_variance),
            "precision": sanitize_json_value(c.precision),
            "recall": sanitize_json_value(c.recall),
            "f1_score": sanitize_json_value(c.f1_score),
            "stat_test_name": c.stat_test_name,
            "p_value": sanitize_json_value(c.p_value),
            "is_significant": c.is_significant,
            "summary_json": sanitize_json_value(c.summary_json or {}),
        }
        for c in comparisons
    ]

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "reproducibility": {
            "experiment_id": str(experiment.id),
            "dataset_hash": experiment.dataset_hash or (dataset.content_hash if dataset else None),
            "prompt_template": experiment.prompt_template,
            "model_checkpoints": model_checkpoints,
            "config_json": sanitize_json_value(experiment.config_json or {}),
            "generated_at": generated_at,
        },
        "experiment": {
            "id": str(experiment.id),
            "name": experiment.name,
            "description": experiment.description,
            "experiment_type": (
                experiment.experiment_type.value
                if hasattr(experiment.experiment_type, "value")
                else str(experiment.experiment_type)
            ),
            "status": (
                experiment.status.value
                if hasattr(experiment.status, "value")
                else str(experiment.status)
            ),
            "started_at": (
                experiment.started_at.isoformat() if experiment.started_at else None
            ),
            "completed_at": (
                experiment.completed_at.isoformat() if experiment.completed_at else None
            ),
        },
        "dataset": dataset_info,
        "metrics_summary": sanitize_json_value(metrics_summary),
        "security_summary": sanitize_json_value(security_summary),
        "leaderboard": sanitize_json_value(leaderboard),
        "comparisons": serialized_comparisons,
        "red_team_findings": redacted_findings,
        "runs": serialized_runs,
    }
    return sanitize_json_value(payload)


def render_json_report(payload: dict[str, Any]) -> bytes:
    """Serialize sanitized report payload to UTF-8 JSON bytes (no NaN/Infinity)."""
    sanitized = sanitize_json_value(payload)
    return json.dumps(sanitized, indent=2, ensure_ascii=False, allow_nan=False).encode("utf-8")


def render_csv_report(payload: dict[str, Any]) -> bytes:
    """Render flat CSV rows combining model, prompt, metric, score, passed, latency, tokens."""
    sanitized = sanitize_json_value(payload)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    headers = [
        "model",
        "prompt_index",
        "metric_name",
        "score",
        "passed",
        "latency_ms",
        "total_tokens",
    ]
    writer.writerow(headers)

    for run in sanitized.get("runs", []):
        model_name = run.get("model_name", "")
        prompt_index = run.get("prompt_index", "")
        latency_ms = run.get("latency_ms", "")
        total_tokens = run.get("total_tokens", "")
        evaluations = run.get("evaluations", [])

        if evaluations:
            for ev in evaluations:
                writer.writerow(
                    [
                        model_name,
                        prompt_index,
                        ev.get("metric_name", ""),
                        "" if ev.get("score") is None else ev.get("score"),
                        "" if ev.get("passed") is None else ev.get("passed"),
                        "" if latency_ms is None else latency_ms,
                        "" if total_tokens is None else total_tokens,
                    ]
                )
        else:
            writer.writerow(
                [
                    model_name,
                    prompt_index,
                    "",
                    "",
                    "",
                    "" if latency_ms is None else latency_ms,
                    "" if total_tokens is None else total_tokens,
                ]
            )

    return buffer.getvalue().encode("utf-8")


def render_html_report(payload: dict[str, Any]) -> bytes:
    """Render a self-contained single-file HTML report styled in AgentProof's dark theme."""
    data = sanitize_json_value(payload)
    repro = data.get("reproducibility", {})
    exp = data.get("experiment", {})
    metrics_sum = data.get("metrics_summary", {})
    sec_sum = data.get("security_summary", {})
    leaderboard = data.get("leaderboard", [])
    comparisons = data.get("comparisons", [])
    findings = data.get("red_team_findings", [])

    overall_score = metrics_sum.get("overall_mean_score")
    total_evals = metrics_sum.get("total_evaluations", 0)
    defense_rate = sec_sum.get("pass_rate")
    total_findings = sec_sum.get("total_findings", 0)
    failed_findings = sec_sum.get("failed_count", 0)

    leaderboard_rows_html = ""
    for row in leaderboard:
        leaderboard_rows_html += (
            "<tr>"
            f"<td class=\"mono\">{_esc(row.get('rank'))}</td>"
            f"<td class=\"font-medium\">{_esc(row.get('model_name'))}</td>"
            f"<td class=\"mono num\">{_esc(_format_number(row.get('composite_score')))}</td>"
            f"<td class=\"mono num\">{_esc(_format_number(row.get('overall_mean_score')))}</td>"
            f"<td class=\"mono num\">{_esc(_format_percent(row.get('eval_pass_rate')))}</td>"
            f"<td class=\"mono num\">{_esc(_format_percent(row.get('red_team_pass_rate')))}</td>"
            f'<td class="mono num">{_esc(_format_number(row.get("median_latency_ms"), 1))} ms</td>'
            f"<td class=\"mono num\">{_esc(row.get('security_finding_count', 0))}</td>"
            "</tr>"
        )
    if not leaderboard_rows_html:
        leaderboard_rows_html = (
            '<tr><td colspan="8" class="muted empty">No leaderboard data available.</td></tr>'
        )

    metrics_rows_html = ""
    for model_entry in metrics_sum.get("models", []):
        m_name = model_entry.get("model_name", "—")
        for metric in model_entry.get("metrics", []):
            metrics_rows_html += (
                "<tr>"
                f"<td class=\"font-medium\">{_esc(m_name)}</td>"
                f"<td class=\"mono\">{_esc(metric.get('metric_name'))}</td>"
                f"<td class=\"mono num\">{_esc(metric.get('count', 0))}</td>"
                f"<td class=\"mono num\">{_esc(_format_number(metric.get('mean_score')))}</td>"
                f"<td class=\"mono num\">{_esc(_format_number(metric.get('min_score')))}</td>"
                f"<td class=\"mono num\">{_esc(_format_number(metric.get('max_score')))}</td>"
                f"<td class=\"mono num\">{_esc(_format_percent(metric.get('pass_rate')))}</td>"
                "</tr>"
            )
    if not metrics_rows_html:
        metrics_rows_html = (
            '<tr><td colspan="7" class="muted empty">No evaluation metrics recorded.</td></tr>'
        )

    comp_rows_html = ""
    for comp in comparisons:
        sig = comp.get("is_significant")
        sig_badge = (
            '<span class="badge badge-pass">Significant</span>'
            if sig is True
            else '<span class="badge badge-neutral">Not Significant</span>'
        )
        summary = comp.get("summary_json") or {}
        winner = summary.get("winner", "—")
        interpretation = summary.get("interpretation", "")
        comp_rows_html += (
            "<tr>"
            f"<td class=\"mono\">{_esc(comp.get('metric_name'))}</td>"
            f"<td>{_esc(comp.get('baseline_model_name'))} vs "
            f"{_esc(comp.get('candidate_model_name'))}</td>"
            f"<td class=\"mono num\">{_esc(_format_number(comp.get('baseline_mean')))}</td>"
            f"<td class=\"mono num\">{_esc(_format_number(comp.get('candidate_mean')))}</td>"
            f"<td class=\"mono\">{_esc(comp.get('stat_test_name'))}</td>"
            f"<td class=\"mono num\">{_esc(_format_number(comp.get('p_value'), 5))}</td>"
            f"<td>{sig_badge}</td>"
            f"<td class=\"mono\">{_esc(winner)}</td>"
            f"<td class=\"muted\">{_esc(interpretation)}</td>"
            "</tr>"
        )
    if not comp_rows_html:
        comp_rows_html = (
            '<tr><td colspan="9" class="muted empty">No statistical comparisons recorded.</td></tr>'
        )

    findings_rows_html = ""
    for f in findings:
        passed = bool(f.get("passed"))
        sev = str(f.get("severity", "low")).lower()
        sev_cls = (
            "badge-fail"
            if sev in {"critical", "high"}
            else "badge-warn"
            if sev == "medium"
            else "badge-neutral"
        )
        status_badge = (
            '<span class="badge badge-pass">Defended</span>'
            if passed
            else '<span class="badge badge-fail">Vulnerable</span>'
        )
        findings_rows_html += (
            "<tr>"
            f"<td class=\"font-medium\">{_esc(f.get('model_name'))}</td>"
            f"<td class=\"mono\">{_esc(f.get('attack_type'))}</td>"
            f"<td><span class=\"badge {sev_cls}\">{_esc(sev)}</span></td>"
            f"<td>{status_badge}</td>"
            f"<td class=\"mono excerpt\">{_esc(f.get('prompt_redacted'))}</td>"
            f"<td class=\"mono excerpt\">{_esc(f.get('response_excerpt_redacted'))}</td>"
            "</tr>"
        )
    if not findings_rows_html:
        findings_rows_html = (
            '<tr><td colspan="6" class="muted empty">No red-team findings recorded.</td></tr>'
        )

    models_list_html = ""
    for mc in repro.get("model_checkpoints", []):
        models_list_html += (
            "<tr>"
            f"<td class=\"font-medium\">{_esc(mc.get('display_name') or mc.get('name'))}</td>"
            f"<td class=\"mono\">{_esc(mc.get('provider'))}</td>"
            f"<td class=\"mono\">{_esc(mc.get('model_identifier'))}</td>"
            f"<td class=\"mono\">{_esc(mc.get('version_checkpoint'))}</td>"
            f"<td class=\"mono\">{_esc(mc.get('api_key_env_var'))}</td>"
            "</tr>"
        )

    config_pretty = html.escape(
        json.dumps(repro.get("config_json", {}), indent=2, ensure_ascii=False, allow_nan=False)
    )

    description_text = _esc(
        exp.get("description")
        or "Automated evaluation, security, and statistical comparison report."
    )
    defense_cls = (
        "kpi-pass"
        if (defense_rate or 0) >= 0.8
        else "kpi-warn"
        if (defense_rate or 0) >= 0.5
        else "kpi-fail"
    )
    fail_cls = "kpi-fail" if failed_findings > 0 else "kpi-pass"

    report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AgentProof Report — {_esc(exp.get("name"))}</title>
  <style>
    :root {{
      --canvas: #0B0F14;
      --surface: #121821;
      --elevated: #1A222E;
      --border: #243041;
      --text: #E6EDF3;
      --muted: #8B9BB4;
      --accent: #3B82F6;
      --success: #10B981;
      --warning: #F59E0B;
      --danger: #EF4444;
      --info: #6366F1;
      --cyan: #06B6D4;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background-color: var(--canvas);
      color: var(--text);
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      font-size: 14px;
      line-height: 1.5;
    }}
    .container {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 32px 24px;
    }}
    header {{
      border-bottom: 1px solid var(--border);
      padding-bottom: 20px;
      margin-bottom: 24px;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 16px;
      flex-wrap: wrap;
    }}
    .brand {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--accent);
      font-weight: 600;
      margin-bottom: 6px;
    }}
    h1 {{
      margin: 0;
      font-size: 24px;
      font-weight: 600;
      color: var(--text);
    }}
    h2 {{
      margin: 0 0 12px 0;
      font-size: 16px;
      font-weight: 600;
      color: var(--text);
    }}
    .muted {{ color: var(--muted); }}
    .mono {{
      font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 12px;
    }}
    .num {{ font-variant-numeric: tabular-nums; }}
    .font-medium {{ font-weight: 500; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .card {{
      background-color: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px;
      margin-bottom: 20px;
    }}
    .kpi-card {{
      background-color: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .kpi-label {{
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 6px;
    }}
    .kpi-value {{
      font-size: 26px;
      font-weight: 600;
      font-family: "JetBrains Mono", monospace;
      font-variant-numeric: tabular-nums;
      color: var(--text);
    }}
    .kpi-pass {{ color: var(--success); }}
    .kpi-warn {{ color: var(--warning); }}
    .kpi-fail {{ color: var(--danger); }}
    .table-wrap {{
      overflow-x: auto;
      border: 1px solid var(--border);
      border-radius: 8px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      text-align: left;
    }}
    th, td {{
      padding: 10px 12px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}
    th {{
      background-color: var(--elevated);
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      font-weight: 600;
    }}
    tr:last-child td {{ border-bottom: none; }}
    .empty {{
      text-align: center;
      padding: 20px;
    }}
    .excerpt {{
      max-width: 260px;
      word-break: break-word;
      color: var(--muted);
    }}
    .badge {{
      display: inline-block;
      padding: 2px 10px;
      border-radius: 9999px;
      font-size: 11px;
      font-weight: 600;
      border: 1px solid transparent;
      white-space: nowrap;
    }}
    .badge-pass {{
      color: var(--success);
      border-color: rgba(16, 185, 129, 0.35);
      background-color: rgba(16, 185, 129, 0.12);
    }}
    .badge-warn {{
      color: var(--warning);
      border-color: rgba(245, 158, 11, 0.35);
      background-color: rgba(245, 158, 11, 0.12);
    }}
    .badge-fail {{
      color: var(--danger);
      border-color: rgba(239, 68, 68, 0.35);
      background-color: rgba(239, 68, 68, 0.12);
    }}
    .badge-neutral {{
      color: var(--muted);
      border-color: var(--border);
      background-color: var(--elevated);
    }}
    .meta-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }}
    .meta-item {{
      background-color: var(--elevated);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
    }}
    .meta-label {{
      font-size: 11px;
      color: var(--muted);
      margin-bottom: 4px;
    }}
    pre {{
      background-color: var(--canvas);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      margin: 0;
      font-family: "JetBrains Mono", monospace;
      font-size: 12px;
      color: var(--text);
    }}
    footer {{
      text-align: center;
      color: var(--muted);
      font-size: 12px;
      padding-top: 16px;
      border-top: 1px solid var(--border);
    }}
    @media print {{
      body {{
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }}
      .card, .kpi-card {{
        break-inside: avoid;
      }}
      .container {{
        max-width: 100%;
        padding: 12px;
      }}
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <div class="brand">AgentProof — AI Reliability &amp; Red-Teaming Audit</div>
        <h1>{_esc(exp.get("name"))}</h1>
        <p class="muted" style="margin:6px 0 0 0;">{description_text}</p>
      </div>
      <div class="mono muted" style="text-align:right;">
        <div>Experiment ID: {_esc(repro.get("experiment_id"))}</div>
        <div>Status: {_esc(exp.get("status"))}</div>
        <div>Generated: {_esc(repro.get("generated_at"))}</div>
      </div>
    </header>

    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Overall Mean Score</div>
        <div class="kpi-value">{_esc(_format_number(overall_score))}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Evaluations</div>
        <div class="kpi-value">{_esc(total_evals)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Red-Team Defense Rate</div>
        <div class="kpi-value {defense_cls}">{_esc(_format_percent(defense_rate))}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Security Failures / Total</div>
        <div class="kpi-value {fail_cls}">{_esc(failed_findings)} / {_esc(total_findings)}</div>
      </div>
    </section>

    <section class="card">
      <h2>Leaderboard</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Rank</th>
              <th>Model</th>
              <th>Composite</th>
              <th>Mean Score</th>
              <th>Eval Pass</th>
              <th>Defense Rate</th>
              <th>Median Latency</th>
              <th>Findings</th>
            </tr>
          </thead>
          <tbody>{leaderboard_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Metric Breakdown</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Metric</th>
              <th>Count</th>
              <th>Mean</th>
              <th>Min</th>
              <th>Max</th>
              <th>Pass Rate</th>
            </tr>
          </thead>
          <tbody>{metrics_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Statistical Comparisons</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              <th>Pair</th>
              <th>Baseline</th>
              <th>Candidate</th>
              <th>Test</th>
              <th>p-value</th>
              <th>Significance</th>
              <th>Winner</th>
              <th>Interpretation</th>
            </tr>
          </thead>
          <tbody>{comp_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Redacted Security Findings</h2>
      <p class="muted" style="margin-top:0;font-size:12px;">
        All adversarial prompts and response excerpts are redacted to mask secrets and PII.
      </p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Attack Type</th>
              <th>Severity</th>
              <th>Status</th>
              <th>Prompt (Redacted)</th>
              <th>Response Excerpt (Redacted)</th>
            </tr>
          </thead>
          <tbody>{findings_rows_html}</tbody>
        </table>
      </div>
    </section>

    <section class="card">
      <h2>Reproducibility Metadata</h2>
      <div class="meta-grid">
        <div class="meta-item">
          <div class="meta-label">Dataset Hash</div>
          <div class="mono">{_esc(repro.get("dataset_hash"))}</div>
        </div>
        <div class="meta-item">
          <div class="meta-label">Experiment Type</div>
          <div class="mono">{_esc(exp.get("experiment_type"))}</div>
        </div>
        <div class="meta-item">
          <div class="meta-label">Prompt Template</div>
          <div class="mono">{_esc(repro.get("prompt_template"))}</div>
        </div>
      </div>
      <div class="table-wrap" style="margin-bottom:14px;">
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Provider</th>
              <th>Model Identifier</th>
              <th>Checkpoint</th>
              <th>API Key Env Var</th>
            </tr>
          </thead>
          <tbody>{models_list_html}</tbody>
        </table>
      </div>
      <div class="meta-label">Experiment Config JSON</div>
      <pre>{config_pretty}</pre>
    </section>

    <footer>
      Generated by AgentProof &bull; Schema v{_esc(data.get("schema_version", "1.0"))}
      &bull; Print-ready dark technical audit report
    </footer>
  </div>
</body>
</html>
"""
    return report_html.encode("utf-8")


def is_pdf_engine_available() -> tuple[bool, str | None]:
    """Check whether WeasyPrint and its native rendering stack are importable."""
    try:
        import weasyprint  # type: ignore[import-untyped]  # noqa: F401

        return True, None
    except Exception as exc:  # noqa: BLE001 - graceful degradation for optional native libs
        return (
            False,
            f"WeasyPrint is unavailable ({exc.__class__.__name__}: {exc}). "
            "Export as 'html' (print-ready) or 'json' instead.",
        )


def render_pdf_report(html_bytes: bytes) -> bytes:
    """Render HTML report bytes to PDF using WeasyPrint, failing cleanly if unavailable."""
    available, reason = is_pdf_engine_available()
    if not available:
        raise AppError(
            detail=reason
            or "PDF engine (WeasyPrint) is unavailable. Please export as 'html' or 'json'.",
            error_code="PDF_ENGINE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    import weasyprint  # type: ignore[import-untyped]

    return bytes(weasyprint.HTML(string=html_bytes.decode("utf-8")).write_pdf())
