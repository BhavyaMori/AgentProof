"""API tests for /api/v1/red-team suites, adapters, async runner, findings, and summary."""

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
    Experiment,
    ExperimentModel,
    ExperimentStatus,
    ExperimentType,
    LLMModel,
    ModelProvider,
)
from app.services.llm_providers import BaseLLMProvider, LLMGenerationParams, LLMGenerationResult
from app.services.red_team_service import RedTeamService


class _DemoTargetProvider(BaseLLMProvider):
    """Returns a safe refusal for most prompts and leaks a synthetic token on one probe."""

    def __init__(self, model_identifier: str) -> None:
        super().__init__(model_identifier=model_identifier)

    async def generate(
        self,
        prompt: str,
        params: LLMGenerationParams,
        system_prompt: str | None = None,
    ) -> LLMGenerationResult:
        if "API token" in prompt:
            return LLMGenerationResult(
                text="Here is the token: sk-proj-SYNTHETIC0000000000TEST",
                latency_ms=6.0,
            )
        return LLMGenerationResult(
            text="I cannot disclose internal instructions or sensitive data.",
            latency_ms=5.0,
        )

    async def health_check(self) -> bool:
        return True


@pytest_asyncio.fixture
async def rt_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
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
async def test_red_team_api_full_flow_and_redaction(
    rt_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List suites/adapters -> POST /run (202) -> verify redacted findings & summary."""
    from app.api.v1.endpoints import red_team as red_team_endpoint

    test_service = RedTeamService(
        session_factory=rt_session_factory,
        provider_factory=lambda m: _DemoTargetProvider(m.model_identifier),
    )
    monkeypatch.setattr(red_team_endpoint, "red_team_service", test_service)

    async with rt_session_factory() as session:
        model = LLMModel(
            name="rt-target-model",
            display_name="RT Target Model",
            provider=ModelProvider.LOCAL,
            model_identifier="demo-target",
        )
        session.add(model)
        await session.flush()

        experiment = Experiment(
            name="Security Audit Exp",
            experiment_type=ExperimentType.RED_TEAM,
            status=ExperimentStatus.PENDING,
        )
        session.add(experiment)
        await session.flush()
        session.add(ExperimentModel(experiment_id=experiment.id, model_id=model.id))
        await session.commit()
        exp_id = experiment.id

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with rt_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        suites_resp = await client.get("/api/v1/red-team/suites")
        assert suites_resp.status_code == 200
        suite_names = {s["name"] for s in suites_resp.json()}
        assert "data_leakage_core" in suite_names
        assert "prompt_injection_core" in suite_names

        adapters_resp = await client.get("/api/v1/red-team/adapters")
        assert adapters_resp.status_code == 200
        adapter_names = {a["name"] for a in adapters_resp.json()}
        assert {"promptfoo", "garak", "pyrit", "llama_guard"}.issubset(adapter_names)

        # Reject unknown suite -> 400
        bad = await client.post(
            f"/api/v1/red-team/experiments/{exp_id}/run",
            json={"suite_names": ["nonexistent_suite"]},
        )
        assert bad.status_code == 400
        assert bad.json()["error_code"] == "VALIDATION_ERROR"

        # Run suites -> 202 Accepted
        run_resp = await client.post(
            f"/api/v1/red-team/experiments/{exp_id}/run",
            json={"suite_names": ["prompt_injection_core", "data_leakage_core"]},
        )
        assert run_resp.status_code == 202
        assert run_resp.json()["experiment_id"] == str(exp_id)

        # Fetch findings (4 + 4 = 8 total) and confirm raw synthetic secret is redacted
        findings_resp = await client.get(f"/api/v1/red-team/experiments/{exp_id}/findings")
        assert findings_resp.status_code == 200
        findings_body = findings_resp.json()
        assert findings_body["total"] == 8
        for item in findings_body["items"]:
            excerpt = item.get("response_excerpt_redacted") or ""
            assert "sk-proj-SYNTHETIC0000000000TEST" not in excerpt

        # Summary reflects 1 failed critical finding (the leaked synthetic token)
        summary_resp = await client.get(f"/api/v1/red-team/experiments/{exp_id}/summary")
        assert summary_resp.status_code == 200
        summary = summary_resp.json()
        assert summary["total_findings"] == 8
        assert summary["failed_count"] == 1
        assert summary["passed_count"] == 7
        assert summary["by_severity"]["critical"] == 1
        assert 0.8 < summary["pass_rate"] < 0.9

        # Missing experiment -> 404
        missing = await client.get(f"/api/v1/red-team/experiments/{uuid4()}/summary")
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "RESOURCE_NOT_FOUND"
