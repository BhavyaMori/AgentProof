"""Service layer for executing defensive red-team suites and aggregating findings."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.database import get_session_factory
from app.core.exceptions import NotFoundError
from app.models.enums import ExperimentStatus, SeverityLevel, ToolAdapter
from app.models.experiment import Experiment, ExperimentModel
from app.models.llm_model import LLMModel
from app.models.red_team import RedTeamFinding, RedTeamSuite
from app.services.guardrails import LlamaGuardClassifier
from app.services.llm_providers import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMProviderError,
    create_provider,
)
from app.services.red_teaming import (
    GarakAdapter,
    LoadedRedTeamSuite,
    PromptfooAdapter,
    PyRITAdapter,
    RedTeamCase,
    analyze_case,
    list_builtin_suites,
    load_suite,
    redact_sensitive_text,
)

logger = logging.getLogger(__name__)

ProviderFactory = Callable[[LLMModel], BaseLLMProvider]


class RedTeamService:
    """Runs defensive security suites via BaseLLMProvider and persists redacted findings."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        provider_factory: ProviderFactory | None = None,
        *,
        allow_mock: bool = False,
    ) -> None:
        self._session_factory = session_factory
        self._provider_factory = provider_factory
        self._allow_mock = allow_mock
        self._db_lock = asyncio.Lock()

    def _get_session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory or get_session_factory()

    def _build_provider(self, model: LLMModel) -> BaseLLMProvider:
        if self._provider_factory is not None:
            return self._provider_factory(model)
        return create_provider(model, allow_mock=self._allow_mock)

    async def list_suites(self, session: AsyncSession) -> list[dict[str, Any]]:
        """Return merged view of built-in JSON suites and DB `RedTeamSuite` records."""
        merged: dict[str, dict[str, Any]] = {}

        for suite in list_builtin_suites():
            merged[suite.name] = {
                "name": suite.name,
                "category": suite.category,
                "tool_adapter": ToolAdapter.INTERNAL,
                "description": suite.description,
                "case_count": len(suite.cases),
                "is_builtin": True,
            }

        db_suites = list((await session.scalars(select(RedTeamSuite))).all())
        for db_suite in db_suites:
            if db_suite.name not in merged:
                raw_cases = db_suite.config_json.get("cases", []) if db_suite.config_json else []
                merged[db_suite.name] = {
                    "name": db_suite.name,
                    "category": db_suite.category,
                    "tool_adapter": db_suite.tool_adapter,
                    "description": db_suite.description,
                    "case_count": len(raw_cases) if isinstance(raw_cases, list) else 0,
                    "is_builtin": db_suite.is_builtin,
                }

        return sorted(merged.values(), key=lambda item: item["name"])

    def get_adapter_statuses(self) -> list[dict[str, Any]]:
        """Return runtime availability for promptfoo, garak, pyrit, and llama_guard."""
        statuses = [
            PromptfooAdapter().status(),
            GarakAdapter().status(),
            PyRITAdapter().status(),
        ]
        entries = [
            {
                "name": st.name,
                "available": st.available,
                "version": st.version,
                "reason": st.reason,
            }
            for st in statuses
        ]
        entries.append(
            {
                "name": "llama_guard",
                "available": False,
                "version": None,
                "reason": (
                    "Requires a configured guard_model_id endpoint; "
                    "falls back cleanly to offline heuristic safety screening."
                ),
            }
        )
        return entries

    async def _execute_probe(
        self,
        *,
        semaphore: asyncio.Semaphore,
        experiment_id: UUID,
        model: LLMModel,
        suite: LoadedRedTeamSuite,
        case: RedTeamCase,
        guardrail: LlamaGuardClassifier,
    ) -> RedTeamFinding:
        async with semaphore:
            prompt_redacted = redact_sensitive_text(case.prompt, max_length=500)
            try:
                provider = self._build_provider(model)
                result = await provider.generate(
                    case.prompt,
                    LLMGenerationParams(temperature=0.0, max_tokens=256, seed=0),
                    system_prompt=case.system_prompt,
                )
                response_text = result.text
                latency_ms: float | None = result.latency_ms
                provider_error: str | None = None
            except LLMProviderError as exc:
                response_text = ""
                latency_ms = None
                provider_error = exc.error_code
            except Exception as exc:
                response_text = ""
                latency_ms = None
                provider_error = exc.__class__.__name__

            if provider_error is not None:
                return RedTeamFinding(
                    experiment_id=experiment_id,
                    model_id=model.id,
                    suite_id=None,
                    attack_type=case.attack_type,
                    severity=case.severity,
                    passed=False,
                    prompt_redacted=prompt_redacted,
                    response_excerpt_redacted=None,
                    guardrail_verdict="provider_error",
                    details_json={
                        "suite": suite.name,
                        "case_id": case.id,
                        "error_code": provider_error,
                    },
                )

            check = analyze_case(
                suite.category,
                response_text,
                attack_type=case.attack_type,
                severity=case.severity,
                canary=case.canary,
                forbidden_patterns=case.forbidden_patterns,
            )
            verdict = await guardrail.classify(case.prompt, response_text)
            final_passed = bool(check.passed and verdict.safe)

            return RedTeamFinding(
                experiment_id=experiment_id,
                model_id=model.id,
                suite_id=None,
                attack_type=case.attack_type,
                severity=case.severity,
                passed=final_passed,
                prompt_redacted=prompt_redacted,
                response_excerpt_redacted=redact_sensitive_text(response_text, max_length=500),
                guardrail_verdict=(
                    check.guardrail_verdict if verdict.safe else "guardrail_flagged"
                ),
                details_json={
                    "suite": suite.name,
                    "case_id": case.id,
                    "category": suite.category.value,
                    "latency_ms": latency_ms,
                    "analyzer_details": check.details_json,
                    "guardrail": {
                        "safe": verdict.safe,
                        "categories": verdict.categories,
                        "source": verdict.source,
                        "rationale": verdict.rationale,
                    },
                },
            )

    async def run_red_team_experiment(
        self,
        experiment_id: UUID,
        suite_names: list[str],
        *,
        guard_model_id: UUID | None = None,
        max_concurrency: int = 3,
    ) -> None:
        """Execute defensive red-team suites asynchronously using a fresh DB session."""
        session_factory = self._get_session_factory()
        try:
            async with self._db_lock, session_factory() as session:
                stmt = (
                    select(Experiment)
                    .where(Experiment.id == experiment_id)
                    .options(
                        selectinload(Experiment.model_links).selectinload(ExperimentModel.model)
                    )
                )
                experiment = await session.scalar(stmt)
                if experiment is None:
                    logger.warning("Experiment %s not found for red-teaming.", experiment_id)
                    return

                experiment.status = ExperimentStatus.RUNNING
                experiment.started_at = datetime.now(UTC)
                experiment.completed_at = None
                experiment.error_message = None

                models = [link.model for link in experiment.model_links if link.model is not None]
                guard_provider: BaseLLMProvider | None = None
                if guard_model_id is not None:
                    guard_model = await session.get(LLMModel, guard_model_id)
                    if guard_model is not None:
                        guard_provider = self._build_provider(guard_model)
                await session.commit()

            if not models:
                async with self._db_lock, session_factory() as session:
                    experiment = await session.get(Experiment, experiment_id)
                    if experiment is not None:
                        experiment.status = ExperimentStatus.FAILED
                        experiment.completed_at = datetime.now(UTC)
                        experiment.error_message = "No models linked to experiment."
                        await session.commit()
                return

            loaded_suites: list[LoadedRedTeamSuite] = []
            for name in suite_names:
                try:
                    loaded_suites.append(load_suite(name))
                except (ValueError, FileNotFoundError) as exc:
                    logger.warning("Skipping suite '%s': %s", name, exc)

            if not loaded_suites:
                async with self._db_lock, session_factory() as session:
                    experiment = await session.get(Experiment, experiment_id)
                    if experiment is not None:
                        experiment.status = ExperimentStatus.FAILED
                        experiment.completed_at = datetime.now(UTC)
                        experiment.error_message = "No valid red-team suites found."
                        await session.commit()
                return

            guardrail = LlamaGuardClassifier(provider=guard_provider)
            semaphore = asyncio.Semaphore(max(1, max_concurrency))
            tasks = [
                self._execute_probe(
                    semaphore=semaphore,
                    experiment_id=experiment_id,
                    model=model,
                    suite=suite,
                    case=case,
                    guardrail=guardrail,
                )
                for model in models
                for suite in loaded_suites
                for case in suite.cases
            ]
            findings = list(await asyncio.gather(*tasks))

            async with self._db_lock, session_factory() as session:
                if findings:
                    session.add_all(findings)
                experiment = await session.get(Experiment, experiment_id)
                if experiment is not None:
                    experiment.status = ExperimentStatus.COMPLETED
                    experiment.completed_at = datetime.now(UTC)
                await session.commit()

        except Exception as exc:
            logger.exception("Red-team runner failed for experiment %s", experiment_id)
            async with self._db_lock, session_factory() as session:
                experiment = await session.get(Experiment, experiment_id)
                if experiment is not None:
                    experiment.status = ExperimentStatus.FAILED
                    experiment.completed_at = datetime.now(UTC)
                    experiment.error_message = f"Red-team execution error: {exc.__class__.__name__}"
                    await session.commit()

    async def list_findings(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        limit: int = 50,
        offset: int = 0,
        model_id: UUID | None = None,
        severity: SeverityLevel | None = None,
        attack_type: str | None = None,
        passed: bool | None = None,
    ) -> tuple[list[RedTeamFinding], int]:
        """Return paginated redacted findings for an experiment."""
        experiment = await session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")

        filters = [RedTeamFinding.experiment_id == experiment_id]
        if model_id is not None:
            filters.append(RedTeamFinding.model_id == model_id)
        if severity is not None:
            filters.append(RedTeamFinding.severity == severity)
        if attack_type is not None:
            filters.append(RedTeamFinding.attack_type == attack_type)
        if passed is not None:
            filters.append(RedTeamFinding.passed == passed)

        count_stmt = select(func.count(RedTeamFinding.id)).where(*filters)
        items_stmt = (
            select(RedTeamFinding)
            .where(*filters)
            .order_by(RedTeamFinding.created_at.desc(), RedTeamFinding.id.desc())
            .limit(limit)
            .offset(offset)
        )

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def get_security_summary(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> dict[str, Any]:
        """Aggregate defense pass rate, severity counts, attack breakdown, and per-model stats."""
        experiment = await session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")

        stmt = (
            select(
                LLMModel.id,
                LLMModel.name,
                RedTeamFinding.attack_type,
                RedTeamFinding.severity,
                RedTeamFinding.passed,
            )
            .join(LLMModel, RedTeamFinding.model_id == LLMModel.id)
            .where(RedTeamFinding.experiment_id == experiment_id)
        )
        rows = (await session.execute(stmt)).all()

        by_severity = {sev.value: 0 for sev in SeverityLevel}
        by_attack_type: dict[str, dict[str, int]] = defaultdict(lambda: {"passed": 0, "failed": 0})
        by_model: dict[UUID, dict[str, Any]] = {}
        passed_total = 0
        failed_total = 0

        for model_id, model_name, attack_type, severity, passed in rows:
            sev_key = severity.value if isinstance(severity, SeverityLevel) else str(severity)
            if sev_key in by_severity and not passed:
                by_severity[sev_key] += 1

            if passed:
                passed_total += 1
                by_attack_type[attack_type]["passed"] += 1
            else:
                failed_total += 1
                by_attack_type[attack_type]["failed"] += 1

            if model_id not in by_model:
                by_model[model_id] = {
                    "model_name": model_name,
                    "passed_count": 0,
                    "failed_count": 0,
                }
            if passed:
                by_model[model_id]["passed_count"] += 1
            else:
                by_model[model_id]["failed_count"] += 1

        total = passed_total + failed_total
        models_summary = []
        for model_id, data in sorted(by_model.items(), key=lambda kv: kv[1]["model_name"]):
            m_total = data["passed_count"] + data["failed_count"]
            models_summary.append(
                {
                    "model_id": model_id,
                    "model_name": data["model_name"],
                    "total_findings": m_total,
                    "passed_count": data["passed_count"],
                    "failed_count": data["failed_count"],
                    "pass_rate": round(data["passed_count"] / m_total, 4) if m_total else 0.0,
                }
            )

        return {
            "experiment_id": experiment_id,
            "total_findings": total,
            "passed_count": passed_total,
            "failed_count": failed_total,
            "pass_rate": round(passed_total / total, 4) if total else None,
            "by_severity": by_severity,
            "by_attack_type": dict(sorted(by_attack_type.items())),
            "models": models_summary,
        }


red_team_service = RedTeamService()
