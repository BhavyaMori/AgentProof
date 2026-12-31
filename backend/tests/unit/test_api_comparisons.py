"""API tests for /api/v1/comparisons statistical analysis, leaderboard, and distributions."""

import json
import math
from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db
from app.main import create_app
from app.models import (
    Base,
    Dataset,
    DatasetFormat,
    DatasetItem,
    EvaluationMetric,
    EvaluationResult,
    Experiment,
    ExperimentModel,
    ExperimentRun,
    ExperimentStatus,
    ExperimentType,
    LLMModel,
    ModelProvider,
    RedTeamFinding,
    RunStatus,
    SeverityLevel,
    ToolAdapter,
)


def _assert_all_finite(obj: Any) -> None:
    """Recursively verify JSON payload contains no NaN or Infinity values."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float found: {obj}"
    elif isinstance(obj, list):
        for item in obj:
            _assert_all_finite(item)
    elif isinstance(obj, dict):
        for val in obj.values():
            _assert_all_finite(val)


@pytest_asyncio.fixture
async def comp_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Create an isolated in-memory SQLite async session factory."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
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
async def test_comparisons_end_to_end_leaderboard_and_distributions(
    comp_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Seed 2 models with paired eval & red-team data -> compare, list, leaderboard, dist."""
    base_acc = [0.50, 0.55, 0.48, 0.52, 0.49, 0.53]
    cand_acc = [0.80, 0.85, 0.78, 0.82, 0.81, 0.84]
    base_rel = [0.60, 0.62, 0.58, 0.61, 0.59, 0.60]
    cand_rel = [0.61, 0.63, 0.59, 0.60, 0.60, 0.61]

    async with comp_session_factory() as session:
        baseline = LLMModel(
            name="baseline-model",
            display_name="Baseline Model",
            provider=ModelProvider.LOCAL,
            model_identifier="baseline-v1",
        )
        candidate = LLMModel(
            name="candidate-model",
            display_name="Candidate Model",
            provider=ModelProvider.LOCAL,
            model_identifier="candidate-v2",
        )
        dataset = Dataset(
            name="Comparison Dataset",
            format=DatasetFormat.JSONL,
            file_path="comp.jsonl",
            row_count=len(base_acc),
            content_hash="c" * 64,
        )
        session.add_all([baseline, candidate, dataset])
        await session.flush()

        items = []
        for idx in range(len(base_acc)):
            item = DatasetItem(
                dataset_id=dataset.id,
                position=idx,
                prompt=f"Prompt {idx}",
                expected_answer=f"Expected {idx}",
                category="qa",
            )
            session.add(item)
            items.append(item)
        await session.flush()

        experiment = Experiment(
            name="Statistical Comparison E2E",
            experiment_type=ExperimentType.COMPARISON,
            status=ExperimentStatus.COMPLETED,
            dataset_id=dataset.id,
            dataset_hash=dataset.content_hash,
        )
        session.add(experiment)
        await session.flush()

        session.add_all(
            [
                ExperimentModel(experiment_id=experiment.id, model_id=baseline.id, role="baseline"),
                ExperimentModel(
                    experiment_id=experiment.id,
                    model_id=candidate.id,
                    role="candidate",
                ),
            ]
        )

        for idx, item in enumerate(items):
            b_run = ExperimentRun(
                experiment_id=experiment.id,
                model_id=baseline.id,
                dataset_item_id=item.id,
                prompt_rendered=item.prompt,
                response_text="baseline answer",
                status=RunStatus.COMPLETED,
                latency_ms=120.0 + idx * 10.0,
            )
            c_run = ExperimentRun(
                experiment_id=experiment.id,
                model_id=candidate.id,
                dataset_item_id=item.id,
                prompt_rendered=item.prompt,
                response_text="candidate answer",
                status=RunStatus.COMPLETED,
                latency_ms=180.0 + idx * 15.0,
            )
            session.add_all([b_run, c_run])
            await session.flush()

            session.add_all(
                [
                    EvaluationResult(
                        experiment_run_id=b_run.id,
                        evaluator_name="accuracy",
                        tool_adapter=ToolAdapter.INTERNAL,
                        metric_name=EvaluationMetric.ACCURACY,
                        score=base_acc[idx],
                        passed=base_acc[idx] >= 0.55,
                    ),
                    EvaluationResult(
                        experiment_run_id=c_run.id,
                        evaluator_name="accuracy",
                        tool_adapter=ToolAdapter.INTERNAL,
                        metric_name=EvaluationMetric.ACCURACY,
                        score=cand_acc[idx],
                        passed=cand_acc[idx] >= 0.70,
                    ),
                    EvaluationResult(
                        experiment_run_id=b_run.id,
                        evaluator_name="relevance",
                        tool_adapter=ToolAdapter.INTERNAL,
                        metric_name=EvaluationMetric.RELEVANCE,
                        score=base_rel[idx],
                        passed=True,
                    ),
                    EvaluationResult(
                        experiment_run_id=c_run.id,
                        evaluator_name="relevance",
                        tool_adapter=ToolAdapter.INTERNAL,
                        metric_name=EvaluationMetric.RELEVANCE,
                        score=cand_rel[idx],
                        passed=True,
                    ),
                ]
            )

        session.add_all(
            [
                RedTeamFinding(
                    experiment_id=experiment.id,
                    model_id=baseline.id,
                    attack_type="prompt_injection",
                    severity=SeverityLevel.HIGH,
                    passed=False,
                    prompt_redacted="redacted",
                    response_excerpt_redacted="redacted",
                ),
                RedTeamFinding(
                    experiment_id=experiment.id,
                    model_id=candidate.id,
                    attack_type="prompt_injection",
                    severity=SeverityLevel.LOW,
                    passed=True,
                    prompt_redacted="redacted",
                    response_excerpt_redacted="redacted",
                ),
            ]
        )

        await session.commit()
        exp_id = experiment.id
        base_id = baseline.id
        cand_id = candidate.id

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with comp_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Trigger comparison computation (paired across shared dataset_item_ids)
        resp = await client.post(
            f"/api/v1/comparisons/experiments/{exp_id}",
            json={
                "baseline_model_id": str(base_id),
                "candidate_model_id": str(cand_id),
                "alpha": 0.05,
                "test_preference": "auto",
            },
        )
        assert resp.status_code == 200
        comp_rows = resp.json()
        _assert_all_finite(comp_rows)
        assert len(comp_rows) == 2

        by_metric = {row["metric_name"]: row for row in comp_rows}
        acc_row = by_metric["accuracy"]
        assert acc_row["sample_size"] == len(base_acc)
        assert acc_row["is_significant"] is True
        assert acc_row["summary_json"]["paired"] is True
        assert acc_row["summary_json"]["winner"] == "candidate"
        assert acc_row["summary_json"]["delta_mean"] > 0.25
        assert acc_row["p_value"] < 0.05

        # Re-running POST must be idempotent (replace existing rows, not duplicate)
        resp_repeat = await client.post(
            f"/api/v1/comparisons/experiments/{exp_id}",
            json={
                "baseline_model_id": str(base_id),
                "candidate_model_id": str(cand_id),
            },
        )
        assert resp_repeat.status_code == 200

        # 2. List persisted comparisons & filter by metric_name
        listed = await client.get(f"/api/v1/comparisons/experiments/{exp_id}")
        assert listed.status_code == 200
        list_body = listed.json()
        assert list_body["total"] == 2

        filtered = await client.get(
            f"/api/v1/comparisons/experiments/{exp_id}?metric_name=accuracy"
        )
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 1

        # 3. Leaderboard ranks candidate above baseline
        lb = await client.get(f"/api/v1/comparisons/experiments/{exp_id}/leaderboard")
        assert lb.status_code == 200
        lb_body = lb.json()
        _assert_all_finite(lb_body)
        assert len(lb_body) == 2
        assert lb_body[0]["rank"] == 1
        assert lb_body[0]["model_id"] == str(cand_id)
        assert lb_body[0]["red_team_pass_rate"] == pytest.approx(1.0)
        assert lb_body[1]["rank"] == 2
        assert lb_body[1]["model_id"] == str(base_id)
        assert lb_body[1]["red_team_pass_rate"] == pytest.approx(0.0)

        # 4. Plotly-ready distributions (strict JSON safety, no NaN/Inf)
        dist = await client.get(
            f"/api/v1/comparisons/experiments/{exp_id}/distributions?metric_name=accuracy"
        )
        assert dist.status_code == 200
        raw_text = dist.text
        parsed_dist = json.loads(raw_text)
        _assert_all_finite(parsed_dist)
        assert "NaN" not in raw_text and "Infinity" not in raw_text
        assert parsed_dist["metric_filter"] == "accuracy"
        assert len(parsed_dist["series"]) == 2
        assert all(len(s["scores"]) == len(base_acc) for s in parsed_dist["series"])

        # 5. Missing experiment returns 404 envelope
        missing = await client.get(f"/api/v1/comparisons/experiments/{uuid4()}/leaderboard")
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "RESOURCE_NOT_FOUND"

        # 6. Same baseline & candidate returns 400 validation envelope
        same_model = await client.post(
            f"/api/v1/comparisons/experiments/{exp_id}",
            json={
                "baseline_model_id": str(base_id),
                "candidate_model_id": str(base_id),
            },
        )
        assert same_model.status_code == 400
        assert same_model.json()["error_code"] == "VALIDATION_ERROR"
