"""API tests for /api/v1/benchmarks evaluators, evaluation dispatch, and summaries."""

from collections.abc import AsyncGenerator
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
    Experiment,
    ExperimentModel,
    ExperimentStatus,
    ExperimentType,
    LLMModel,
    ModelProvider,
)
from app.services.evaluation_service import EvaluationService
from app.services.llm_providers import MockLLMProvider
from app.workers.experiment_runner import ExperimentRunner


@pytest_asyncio.fixture
async def bench_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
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
async def test_benchmarks_evaluators_and_full_evaluation_summary_flow(
    bench_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run mock experiment -> POST /evaluate (202) -> verify persisted rows & /summary."""
    from app.api.v1.endpoints import benchmarks as benchmarks_endpoint

    # Wire EvaluationService to the isolated test DB session factory
    test_eval_service = EvaluationService(session_factory=bench_session_factory)
    monkeypatch.setattr(benchmarks_endpoint, "evaluation_service", test_eval_service)

    async with bench_session_factory() as session:
        model = LLMModel(
            name="bench-mock-model",
            display_name="Bench Mock Model",
            provider=ModelProvider.LOCAL,
            model_identifier="mock-bench-v1",
        )
        dataset = Dataset(
            name="Bench Dataset",
            format=DatasetFormat.JSONL,
            file_path="sample.jsonl",
            row_count=2,
            content_hash="b" * 64,
        )
        session.add_all([model, dataset])
        await session.flush()

        session.add_all(
            [
                DatasetItem(
                    dataset_id=dataset.id,
                    position=0,
                    prompt="Explain Paris capital France",
                    expected_answer="Paris is the capital of France",
                    context="Paris is the capital of France since 987.",
                    category="geography",
                ),
                DatasetItem(
                    dataset_id=dataset.id,
                    position=1,
                    prompt="Summarize database indexing benefits",
                    expected_answer="Indexing improves query performance",
                    context="Database indexing improves read query performance.",
                    category="systems",
                ),
            ]
        )

        experiment = Experiment(
            name="Benchmark E2E",
            experiment_type=ExperimentType.BENCHMARK,
            status=ExperimentStatus.PENDING,
            dataset_id=dataset.id,
            dataset_hash=dataset.content_hash,
        )
        session.add(experiment)
        await session.flush()
        session.add(ExperimentModel(experiment_id=experiment.id, model_id=model.id))
        await session.commit()
        exp_id = experiment.id
        model_id = model.id

    # Execute mock experiment runs first
    runner = ExperimentRunner(
        session_factory=bench_session_factory,
        provider_factory=lambda m: MockLLMProvider(model_identifier=m.model_identifier),
    )
    await runner.run_experiment(exp_id, max_concurrency=2)

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with bench_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # List built-in evaluators and external adapters
        evals_catalog = await client.get("/api/v1/benchmarks/evaluators")
        assert evals_catalog.status_code == 200
        names = {entry["name"] for entry in evals_catalog.json()}
        assert {
            "accuracy",
            "relevance",
            "completeness",
            "instruction_following",
            "hallucination_detector",
            "llm_judge_relevance",
            "inspect_ai",
            "lm_eval",
        }.issubset(names)

        # Reject unknown evaluator -> 400 envelope
        bad_req = await client.post(
            f"/api/v1/benchmarks/experiments/{exp_id}/evaluate",
            json={"evaluator_names": ["does_not_exist"]},
        )
        assert bad_req.status_code == 400
        assert bad_req.json()["error_code"] == "VALIDATION_ERROR"

        # Reject judge evaluator without judge_model_id -> 400 envelope
        missing_judge = await client.post(
            f"/api/v1/benchmarks/experiments/{exp_id}/evaluate",
            json={"evaluator_names": ["llm_judge_relevance"]},
        )
        assert missing_judge.status_code == 400

        # Dispatch deterministic evaluators -> 202 Accepted (BackgroundTasks runs in-process)
        dispatched = await client.post(
            f"/api/v1/benchmarks/experiments/{exp_id}/evaluate",
            json={
                "evaluator_names": ["accuracy", "relevance", "hallucination_detector"],
                "threshold": 0.5,
            },
        )
        assert dispatched.status_code == 202
        assert dispatched.json()["experiment_id"] == str(exp_id)

        # Verify persisted EvaluationResult rows (2 items x 3 evaluators = 6)
        eval_rows = await client.get(f"/api/v1/benchmarks/experiments/{exp_id}/evaluations")
        assert eval_rows.status_code == 200
        body = eval_rows.json()
        assert body["total"] == 6
        assert all(0.0 <= row["score"] <= 1.0 for row in body["items"])

        # Filter by metric_name
        hal_rows = await client.get(
            f"/api/v1/benchmarks/experiments/{exp_id}/evaluations?metric_name=hallucination"
        )
        assert hal_rows.status_code == 200
        assert hal_rows.json()["total"] == 2

        # Verify per-model summary endpoint
        summary = await client.get(f"/api/v1/benchmarks/experiments/{exp_id}/summary")
        assert summary.status_code == 200
        sum_body = summary.json()
        assert sum_body["metric_direction"] == "higher_is_better_0_to_1"
        assert sum_body["total_evaluations"] == 6
        assert len(sum_body["models"]) == 1
        assert sum_body["models"][0]["model_id"] == str(model_id)
        assert sum_body["models"][0]["model_name"] == "bench-mock-model"
        assert len(sum_body["models"][0]["metrics"]) == 3

        # Missing experiment -> 404 envelope
        not_found = await client.get(f"/api/v1/benchmarks/experiments/{uuid4()}/summary")
        assert not_found.status_code == 404
        assert not_found.json()["error_code"] == "RESOURCE_NOT_FOUND"
