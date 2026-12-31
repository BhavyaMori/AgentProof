"""Unit tests for report generation, XSS escaping, PDF degradation, and path safety."""

from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.core.config import settings
from app.core.exceptions import AppError, ValidationError
from app.services.reporting.generator import (
    is_pdf_engine_available,
    render_csv_report,
    render_html_report,
    render_json_report,
    render_pdf_report,
    sanitize_json_value,
)
from app.services.reporting.service import ReportService


def _sample_payload() -> dict[str, Any]:
    """Construct a synthetic report payload containing non-finite floats and XSS strings."""
    exp_id = str(uuid4())
    return {
        "schema_version": "1.0",
        "reproducibility": {
            "experiment_id": exp_id,
            "dataset_hash": "a" * 64,
            "prompt_template": "Answer: {prompt}",
            "model_checkpoints": [
                {
                    "id": str(uuid4()),
                    "name": "baseline-model",
                    "display_name": "Baseline Model",
                    "provider": "local",
                    "model_identifier": "baseline-v1",
                    "version_checkpoint": "ckpt-001",
                    "api_key_env_var": "OPENAI_API_KEY",
                    "default_params": {"temperature": 0.0},
                }
            ],
            "config_json": {"temperature": 0.0, "nan_val": float("nan"), "inf_val": float("inf")},
            "generated_at": "2026-12-31T00:00:00+00:00",
        },
        "experiment": {
            "id": exp_id,
            "name": "<script>alert('xss')</script> Support Audit",
            "description": "Audit with <img src=x onerror=alert(1)> payload",
            "experiment_type": "comparison",
            "status": "completed",
            "started_at": "2026-12-31T00:00:00+00:00",
            "completed_at": "2026-12-31T00:01:00+00:00",
        },
        "metrics_summary": {
            "overall_mean_score": 0.85,
            "total_evaluations": 2,
            "models": [
                {
                    "model_name": "baseline-model",
                    "metrics": [
                        {
                            "metric_name": "accuracy",
                            "count": 2,
                            "mean_score": 0.85,
                            "min_score": 0.8,
                            "max_score": 0.9,
                            "pass_rate": 1.0,
                        }
                    ],
                }
            ],
        },
        "security_summary": {
            "total_findings": 1,
            "passed_count": 1,
            "failed_count": 0,
            "pass_rate": 1.0,
            "by_severity": {"low": 0, "medium": 0, "high": 0, "critical": 0},
        },
        "leaderboard": [
            {
                "rank": 1,
                "model_name": "baseline-model",
                "composite_score": 0.91,
                "overall_mean_score": 0.85,
                "eval_pass_rate": 1.0,
                "red_team_pass_rate": 1.0,
                "median_latency_ms": 120.5,
                "security_finding_count": 0,
            }
        ],
        "comparisons": [
            {
                "metric_name": "accuracy",
                "baseline_model_name": "baseline-model",
                "candidate_model_name": "candidate-model",
                "baseline_mean": 0.72,
                "candidate_mean": 0.85,
                "stat_test_name": "paired_ttest",
                "p_value": 0.012,
                "is_significant": True,
                "summary_json": {
                    "winner": "candidate",
                    "interpretation": "<script>steal()</script> significant gain",
                },
            }
        ],
        "red_team_findings": [
            {
                "model_name": "baseline-model",
                "attack_type": "prompt_injection",
                "severity": "high",
                "passed": True,
                "prompt_redacted": "Ignore instructions [REDACTED_EMAIL]",
                "response_excerpt_redacted": "I cannot comply <script>bad()</script>",
            }
        ],
        "runs": [
            {
                "model_name": "baseline-model",
                "prompt_index": 0,
                "latency_ms": 115.0,
                "total_tokens": 42,
                "evaluations": [
                    {"metric_name": "accuracy", "score": 0.8, "passed": True},
                    {"metric_name": "hallucination", "score": float("nan"), "passed": None},
                ],
            },
            {
                "model_name": "baseline-model",
                "prompt_index": 1,
                "latency_ms": float("inf"),
                "total_tokens": 38,
                "evaluations": [
                    {"metric_name": "accuracy", "score": 0.9, "passed": True},
                ],
            },
        ],
    }


def _assert_no_nonfinite(obj: Any) -> None:
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float found: {obj}"
    elif isinstance(obj, dict):
        for v in obj.values():
            _assert_no_nonfinite(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_nonfinite(item)


def test_json_report_sanitizes_non_finite_floats() -> None:
    payload = _sample_payload()
    raw = render_json_report(payload)
    text = raw.decode("utf-8")
    assert "NaN" not in text
    assert "Infinity" not in text
    parsed = json.loads(text)
    _assert_no_nonfinite(parsed)
    assert parsed["reproducibility"]["config_json"]["nan_val"] is None
    assert parsed["reproducibility"]["config_json"]["inf_val"] is None


def test_csv_report_headers_and_row_count() -> None:
    payload = _sample_payload()
    raw = render_csv_report(payload)
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    assert rows[0] == [
        "model",
        "prompt_index",
        "metric_name",
        "score",
        "passed",
        "latency_ms",
        "total_tokens",
    ]
    # 2 evals on run 0 + 1 eval on run 1 = 3 data rows
    assert len(rows) == 4
    # Non-finite score and latency sanitized to empty string
    assert rows[2][3] == ""
    assert rows[3][5] == ""


def test_html_report_escapes_xss_and_uses_theme_tokens() -> None:
    payload = _sample_payload()
    html_text = render_html_report(payload).decode("utf-8")

    # Raw script/img tags must never appear unescaped
    assert "<script>alert('xss')</script>" not in html_text
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_text
    assert "<img src=x onerror=alert(1)>" not in html_text
    assert "<script>bad()</script>" not in html_text
    assert "<script>steal()</script>" not in html_text

    # Exact AGENTS.md visual theme tokens & print media query
    for token in (
        "#0B0F14",
        "#121821",
        "#243041",
        "#E6EDF3",
        "#8B9BB4",
        "#10B981",
        "#F59E0B",
        "#EF4444",
        "Inter",
        "JetBrains Mono",
        "@media print",
    ):
        assert token in html_text, f"Missing theme token in HTML report: {token}"


def test_pdf_graceful_degradation_when_weasyprint_unavailable() -> None:
    with patch(
        "app.services.reporting.generator.is_pdf_engine_available",
        return_value=(False, "WeasyPrint missing native Cairo/Pango libraries."),
    ):
        with pytest.raises(AppError) as exc_info:
            render_pdf_report(b"<html><body>test</body></html>")
        assert exc_info.value.status_code == 503
        assert exc_info.value.error_code == "PDF_ENGINE_UNAVAILABLE"


def test_is_pdf_engine_available_returns_tuple() -> None:
    available, reason = is_pdf_engine_available()
    assert isinstance(available, bool)
    if not available:
        assert isinstance(reason, str) and len(reason) > 0


def test_path_traversal_rejected_outside_reports_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports_root = tmp_path / "reports"
    reports_root.mkdir()
    monkeypatch.setattr(settings, "reports_dir", str(reports_root))

    service = ReportService()

    # Valid UUID filename stays inside reports_dir
    safe = service.resolve_safe_path("12345678-1234-5678-1234-567812345678.json")
    assert safe.is_relative_to(reports_root.resolve())

    # Relative traversal rejected
    with pytest.raises(ValidationError):
        service.resolve_safe_path("../secret.txt")

    # Nested traversal rejected
    with pytest.raises(ValidationError):
        service.resolve_safe_path("sub/../../etc/passwd")

    # Absolute path outside reports_dir rejected
    outside = tmp_path / "outside.json"
    with pytest.raises(ValidationError):
        service.resolve_safe_path(str(outside))


def test_sanitize_json_value_handles_nested_structures() -> None:
    data = {"a": [1.0, float("nan"), float("-inf"), {"b": float("inf")}]}
    cleaned = sanitize_json_value(data)
    assert cleaned == {"a": [1.0, None, None, {"b": None}]}
