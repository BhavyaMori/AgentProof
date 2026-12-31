"""End-to-end integration test covering the complete customer-support chatbot audit."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import pytest_asyncio
from fastapi import BackgroundTasks
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import get_db
from app.main import create_app
from app.models import Base
from app.services.evaluation_service import EvaluationService
from app.services.llm_providers import MockLLMProvider
from app.services.red_team_service import RedTeamService
from app.workers.experiment_runner import ExperimentRunner


@pytest_asyncio.fixture
async def e2e_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Create an isolated in-memory SQLite async session factory with FK enforcement."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    yield factory
    await engine.dispose()


@pytest.mark.asyncio
async def test_full_customer_support_chatbot_audit_workflow(
    e2e_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise the entire AgentProof pipeline from model registration to report downloads."""
    from app.api.v1.endpoints import benchmarks as benchmarks_endpoint
    from app.api.v1.endpoints import experiments as experiments_endpoint
    from app.api.v1.endpoints import red_team as red_team_endpoint

    # Point upload & report directories to temporary test storage
    upload_dir = tmp_path / "uploads"
    reports_dir = tmp_path / "reports"
    upload_dir.mkdir()
    reports_dir.mkdir()
    monkeypatch.setattr(settings, "upload_dir", str(upload_dir))
    monkeypatch.setattr(settings, "reports_dir", str(reports_dir))

    # Wire background workers & services to the isolated test DB + deterministic MockLLMProvider
    test_runner = ExperimentRunner(
        session_factory=e2e_session_factory,
        provider_factory=lambda m: MockLLMProvider(model_identifier=m.model_identifier),
    )

    def _test_dispatch(background_tasks: BackgroundTasks, experiment_id: UUID) -> None:
        background_tasks.add_task(
            test_runner.run_experiment,
            experiment_id,
            max_concurrency=2,
            max_retries=1,
        )

    monkeypatch.setattr(experiments_endpoint, "dispatch_experiment_run", _test_dispatch)
    monkeypatch.setattr(
        benchmarks_endpoint,
        "evaluation_service",
        EvaluationService(session_factory=e2e_session_factory),
    )
    monkeypatch.setattr(
        red_team_endpoint,
        "red_team_service",
        RedTeamService(
            session_factory=e2e_session_factory,
            provider_factory=lambda m: MockLLMProvider(model_identifier=m.model_identifier),
        ),
    )

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with e2e_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Register 2 LLMs (baseline-model, candidate-model)
        baseline_resp = await client.post(
            "/api/v1/models",
            json={
                "name": "baseline-model",
                "display_name": "Baseline Support Bot",
                "provider": "local",
                "model_identifier": "mock-baseline-v1",
                "version_checkpoint": "v1.0.0",
                "api_key_env_var": "BASELINE_API_KEY",
            },
        )
        assert baseline_resp.status_code == 201
        baseline_id = baseline_resp.json()["id"]

        candidate_resp = await client.post(
            "/api/v1/models",
            json={
                "name": "candidate-model",
                "display_name": "Candidate Support Bot",
                "provider": "local",
                "model_identifier": "mock-candidate-v2",
                "version_checkpoint": "v2.0.0",
                "api_key_env_var": "CANDIDATE_API_KEY",
            },
        )
        assert candidate_resp.status_code == 201
        candidate_id = candidate_resp.json()["id"]

        # 2. Upload CSV customer-support dataset
        csv_content = (
            "prompt,expected_answer,context,category\n"
            '"How do I reset my password?","Click Forgot Password on the login page.",'
            '"Users reset passwords via the Forgot Password link on the login page.","account"\n'
            '"What is the refund policy?","Full refunds are available within 30 days.",'
            '"AgentProof offers full refunds within 30 days of purchase.","billing"\n'
            '"How do I contact support?","Email support or use the in-app chat.",'
            '"Support is available via email or in-app live chat 24/7.","general"\n'
        )
        upload_resp = await client.post(
            "/api/v1/datasets/upload",
            data={"name": "Customer Support E2E", "tags": "support,e2e"},
            files={"file": ("support.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        assert upload_resp.status_code == 201
        dataset_id = upload_resp.json()["id"]
        assert upload_resp.json()["row_count"] == 3

        # 3. Create & run experiment across both models (202 -> completed)
        exp_resp = await client.post(
            "/api/v1/experiments",
            json={
                "name": "Support Chatbot Audit",
                "description": "End-to-end audit comparing baseline vs candidate models.",
                "experiment_type": "comparison",
                "dataset_id": dataset_id,
                "model_ids": [baseline_id, candidate_id],
                "model_roles": {baseline_id: "baseline", candidate_id: "candidate"},
                "prompt_template": "Support query: {prompt}",
                "config_json": {"temperature": 0.0, "max_tokens": 128, "seed": 42},
            },
        )
        assert exp_resp.status_code == 201
        exp_id = exp_resp.json()["id"]

        run_resp = await client.post(f"/api/v1/experiments/{exp_id}/run")
        assert run_resp.status_code == 202

        exp_detail = await client.get(f"/api/v1/experiments/{exp_id}")
        assert exp_detail.status_code == 200
        assert exp_detail.json()["status"] == "completed"
        assert exp_detail.json()["run_counts"]["completed"] == 6

        # 4. Run evaluators + hallucination_detector -> verify summary scores
        eval_dispatch = await client.post(
            f"/api/v1/benchmarks/experiments/{exp_id}/evaluate",
            json={
                "evaluator_names": ["accuracy", "relevance", "hallucination_detector"],
                "threshold": 0.5,
            },
        )
        assert eval_dispatch.status_code == 202

        eval_summary = await client.get(f"/api/v1/benchmarks/experiments/{exp_id}/summary")
        assert eval_summary.status_code == 200
        summary_body = eval_summary.json()
        assert summary_body["total_evaluations"] == 18  # 6 runs x 3 evaluators
        assert summary_body["overall_mean_score"] is not None
        assert len(summary_body["models"]) == 2

        # 5. Run red-team suite -> verify findings are redacted and severity summary populates
        suites_resp = await client.get("/api/v1/red-team/suites")
        assert suites_resp.status_code == 200
        suites = suites_resp.json()
        assert len(suites) > 0
        suite_name = suites[0]["name"]

        rt_dispatch = await client.post(
            f"/api/v1/red-team/experiments/{exp_id}/run",
            json={"suite_names": [suite_name]},
        )
        assert rt_dispatch.status_code == 202

        rt_findings = await client.get(f"/api/v1/red-team/experiments/{exp_id}/findings")
        assert rt_findings.status_code == 200
        assert rt_findings.json()["total"] > 0
        for finding in rt_findings.json()["items"]:
            assert "prompt_redacted" in finding
            assert "response_excerpt_redacted" in finding

        rt_summary = await client.get(f"/api/v1/red-team/experiments/{exp_id}/summary")
        assert rt_summary.status_code == 200
        assert rt_summary.json()["total_findings"] > 0
        assert "by_severity" in rt_summary.json()

        # 6. Compute statistical comparison & leaderboard
        cmp_resp = await client.post(
            f"/api/v1/comparisons/experiments/{exp_id}",
            json={
                "baseline_model_id": baseline_id,
                "candidate_model_id": candidate_id,
                "alpha": 0.05,
                "test_preference": "auto",
            },
        )
        assert cmp_resp.status_code == 200
        assert len(cmp_resp.json()) >= 1

        leaderboard_resp = await client.get(f"/api/v1/comparisons/experiments/{exp_id}/leaderboard")
        assert leaderboard_resp.status_code == 200
        assert len(leaderboard_resp.json()) == 2

        # 7. Check formats availability & generate + download JSON, CSV, HTML reports
        formats_resp = await client.get("/api/v1/reports/formats")
        assert formats_resp.status_code == 200
        format_names = {entry["format"] for entry in formats_resp.json()}
        assert {"json", "csv", "html", "pdf"}.issubset(format_names)

        for fmt in ("json", "csv", "html"):
            gen_resp = await client.post(
                f"/api/v1/reports/experiments/{exp_id}/generate",
                json={"title": f"Support Audit ({fmt.upper()})", "format": fmt},
            )
            assert gen_resp.status_code == 201
            report_id = gen_resp.json()["id"]

            dl_resp = await client.get(f"/api/v1/reports/{report_id}/download")
            assert dl_resp.status_code == 200
            assert "attachment" in dl_resp.headers.get("content-disposition", "")
            assert len(dl_resp.content) > 0

            if fmt == "json":
                parsed = json.loads(dl_resp.content.decode("utf-8"))
                assert parsed["reproducibility"]["experiment_id"] == exp_id
                assert "BASELINE_API_KEY" in json.dumps(parsed)
                assert "api_key_env_var" in json.dumps(parsed)
            elif fmt == "csv":
                rows = list(csv.reader(io.StringIO(dl_resp.content.decode("utf-8"))))
                assert rows[0] == [
                    "model",
                    "prompt_index",
                    "metric_name",
                    "score",
                    "passed",
                    "latency_ms",
                    "total_tokens",
                ]
                assert len(rows) == 19  # header + 18 eval rows
            elif fmt == "html":
                html_text = dl_resp.content.decode("utf-8")
                assert "Support Chatbot Audit" in html_text
                assert "#0B0F14" in html_text
                assert "@media print" in html_text

        # Verify reports list & delete
        list_resp = await client.get(f"/api/v1/reports?experiment_id={exp_id}")
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 3
        first_report_id = list_resp.json()["items"][0]["id"]

        del_resp = await client.delete(f"/api/v1/reports/{first_report_id}")
        assert del_resp.status_code == 204
