"""Unit and API tests for ExperimentService, ExperimentRunner, and /api/v1/experiments."""

from collections.abc import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import get_db
from app.main import create_app
from app.models import (
    Base,
    Experiment,
    ExperimentModel,
    ExperimentRun,
    ExperimentStatus,
    ExperimentType,
    LLMModel,
    ModelProvider,
    RunStatus,
)
from app.services.experiment_service import render_prompt
from app.services.llm_providers import MockLLMProvider
from app.workers.experiment_runner import ExperimentRunner


@pytest_asyncio.fixture
async def async_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Create an isolated in-memory SQLite async engine with foreign keys enabled."""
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


def test_render_prompt_handles_literal_json_braces() -> None:
    """Prompt rendering substitutes {prompt}/{context} without choking on JSON braces."""
    template = 'Return JSON {"answer": "<text>"} given context: {context}\nQuestion: {prompt}'
    rendered = render_prompt(
        template,
        prompt='Extract {"id": 123}',
        context="Reference doc.",
    )
    assert '{"answer": "<text>"}' in rendered
    assert "Reference doc." in rendered
    assert 'Extract {"id": 123}' in rendered

    # Missing context defaults cleanly to empty string
    rendered_no_ctx = render_prompt("Ctx={context}|Q={prompt}", prompt="Hi")
    assert rendered_no_ctx == "Ctx=|Q=Hi"

    # None template returns raw prompt unchanged
    assert render_prompt(None, prompt="Raw prompt") == "Raw prompt"


@pytest.mark.asyncio
async def test_runner_executes_two_models_by_three_prompts_with_mock_provider(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """2 models x 3 prompts -> 6 completed ExperimentRun rows and completed Experiment."""
    async with async_session_factory() as session:
        model_a = LLMModel(
            name="model-a",
            display_name="Model A",
            provider=ModelProvider.LOCAL,
            model_identifier="mock-a",
        )
        model_b = LLMModel(
            name="model-b",
            display_name="Model B",
            provider=ModelProvider.LOCAL,
            model_identifier="mock-b",
        )
        session.add_all([model_a, model_b])
        await session.flush()

        experiment = Experiment(
            name="Mock Matrix Run",
            experiment_type=ExperimentType.COMPARISON,
            status=ExperimentStatus.PENDING,
            prompt_template="Respond to: {prompt}",
            config_json={
                "prompts": ["Prompt 1", "Prompt 2", "Prompt 3"],
                "temperature": 0.0,
                "max_tokens": 64,
                "seed": 7,
            },
        )
        session.add(experiment)
        await session.flush()

        session.add_all(
            [
                ExperimentModel(experiment_id=experiment.id, model_id=model_a.id, role="baseline"),
                ExperimentModel(experiment_id=experiment.id, model_id=model_b.id, role="candidate"),
            ]
        )
        await session.commit()
        experiment_id = experiment.id

    runner = ExperimentRunner(
        session_factory=async_session_factory,
        provider_factory=lambda m: MockLLMProvider(model_identifier=m.model_identifier),
    )
    await runner.run_experiment(experiment_id, max_concurrency=3, max_retries=1)

    async with async_session_factory() as session:
        refreshed = await session.get(Experiment, experiment_id)
        assert refreshed is not None
        assert refreshed.status == ExperimentStatus.COMPLETED
        assert refreshed.started_at is not None
        assert refreshed.completed_at is not None

        runs = list(
            (
                await session.scalars(
                    select(ExperimentRun).where(ExperimentRun.experiment_id == experiment_id)
                )
            ).all()
        )
        assert len(runs) == 6
        failed_info = [(r.status, r.error_message) for r in runs if r.status != RunStatus.COMPLETED]
        assert not failed_info, f"Unexpected non-completed runs: {failed_info}"
        assert all(run.response_text and run.response_text.startswith("[mock:") for run in runs)
        assert all(run.total_tokens is not None and run.total_tokens > 0 for run in runs)
        assert all(run.raw_metadata.get("seed") == 7 for run in runs)


@pytest.mark.asyncio
async def test_runner_records_partial_failure_without_aborting_remaining_runs(
    async_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """A failing prompt/model records status='failed' while other runs still complete."""
    async with async_session_factory() as session:
        model_ok = LLMModel(
            name="ok-model",
            display_name="OK Model",
            provider=ModelProvider.LOCAL,
            model_identifier="mock-ok",
        )
        model_flaky = LLMModel(
            name="flaky-model",
            display_name="Flaky Model",
            provider=ModelProvider.LOCAL,
            model_identifier="mock-flaky",
        )
        session.add_all([model_ok, model_flaky])
        await session.flush()

        experiment = Experiment(
            name="Partial Failure Test",
            experiment_type=ExperimentType.TESTING,
            status=ExperimentStatus.PENDING,
            config_json={"prompts": ["safe prompt", "TRIGGER_FAIL prompt"]},
        )
        session.add(experiment)
        await session.flush()
        session.add_all(
            [
                ExperimentModel(experiment_id=experiment.id, model_id=model_ok.id),
                ExperimentModel(experiment_id=experiment.id, model_id=model_flaky.id),
            ]
        )
        await session.commit()
        experiment_id = experiment.id

    def _factory(model: LLMModel) -> MockLLMProvider:
        if model.model_identifier == "mock-flaky":
            return MockLLMProvider(
                model_identifier=model.model_identifier,
                fail_on_substrings=("TRIGGER_FAIL",),
            )
        return MockLLMProvider(model_identifier=model.model_identifier)

    runner = ExperimentRunner(
        session_factory=async_session_factory,
        provider_factory=_factory,
        base_backoff_seconds=0.01,
    )
    await runner.run_experiment(experiment_id, max_concurrency=2, max_retries=1)

    async with async_session_factory() as session:
        refreshed = await session.get(Experiment, experiment_id)
        assert refreshed is not None
        assert refreshed.status == ExperimentStatus.COMPLETED

        runs = list(
            (
                await session.scalars(
                    select(ExperimentRun).where(ExperimentRun.experiment_id == experiment_id)
                )
            ).all()
        )
        completed = [r for r in runs if r.status == RunStatus.COMPLETED]
        failed = [r for r in runs if r.status == RunStatus.FAILED]
        assert len(completed) == 3
        assert len(failed) == 1
        assert failed[0].error_message is not None
        assert "Simulated failure" in failed[0].error_message


@pytest.mark.asyncio
async def test_experiments_api_lifecycle_and_error_envelopes(
    async_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify POST 201, POST /run 202, pagination, cancel, delete, and 400/404/409 envelopes."""
    from app.api.v1.endpoints import experiments as experiments_endpoint

    # Avoid opening the default Postgres engine during BackgroundTasks in this unit test.
    queued_ids: list[str] = []

    def _fake_dispatch(_bg, experiment_id, **_kwargs) -> None:
        queued_ids.append(str(experiment_id))

    monkeypatch.setattr(experiments_endpoint, "dispatch_experiment_run", _fake_dispatch)

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with async_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        model_resp = await client.post(
            "/api/v1/models",
            json={
                "name": "api-mock-model",
                "display_name": "API Mock Model",
                "provider": "local",
                "model_identifier": "mock-api-v1",
            },
        )
        assert model_resp.status_code == 201
        model_id = model_resp.json()["id"]

        # Invalid model_id -> 400 envelope
        bad_exp = await client.post(
            "/api/v1/experiments",
            json={
                "name": "Invalid Model Exp",
                "experiment_type": "testing",
                "model_ids": [str(uuid4())],
                "prompts": ["Hello"],
            },
        )
        assert bad_exp.status_code == 400
        assert bad_exp.json()["error_code"] == "VALIDATION_ERROR"

        # Valid ad-hoc experiment -> 201
        created = await client.post(
            "/api/v1/experiments",
            json={
                "name": "Ad-hoc Test Exp",
                "experiment_type": "testing",
                "model_ids": [model_id],
                "model_roles": {model_id: "subject"},
                "prompts": ["Summarize AI safety."],
                "config_json": {"temperature": 0.2},
            },
        )
        assert created.status_code == 201
        exp_id = created.json()["id"]
        assert created.json()["status"] == "pending"
        assert len(created.json()["models"]) == 1
        assert created.json()["models"][0]["role"] == "subject"
        assert created.json()["run_counts"]["total"] == 0

        # Dispatch -> 202 Accepted
        dispatch = await client.post(f"/api/v1/experiments/{exp_id}/run")
        assert dispatch.status_code == 202
        assert dispatch.json()["experiment_id"] == exp_id
        assert queued_ids == [exp_id]

        # List paginated
        listed = await client.get("/api/v1/experiments?limit=10&offset=0&status=pending")
        assert listed.status_code == 200
        assert listed.json()["total"] == 1

        # List runs (empty before runner finishes)
        runs = await client.get(f"/api/v1/experiments/{exp_id}/runs")
        assert runs.status_code == 200
        assert runs.json()["total"] == 0

        # Cancel experiment
        cancelled = await client.post(f"/api/v1/experiments/{exp_id}/cancel")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

        # Running a cancelled experiment -> 409 Conflict
        rerun = await client.post(f"/api/v1/experiments/{exp_id}/run")
        assert rerun.status_code == 409
        assert rerun.json()["error_code"] == "RESOURCE_CONFLICT"

        # Delete -> 204
        deleted = await client.delete(f"/api/v1/experiments/{exp_id}")
        assert deleted.status_code == 204

        # Get missing -> 404
        missing = await client.get(f"/api/v1/experiments/{exp_id}")
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "RESOURCE_NOT_FOUND"
