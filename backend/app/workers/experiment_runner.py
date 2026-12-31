"""Asynchronous experiment execution runner with bounded concurrency and retries."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.database import get_session_factory
from app.models.dataset import DatasetItem
from app.models.enums import ExperimentStatus, RunStatus
from app.models.experiment import Experiment, ExperimentModel, ExperimentRun
from app.models.llm_model import LLMModel
from app.services.experiment_service import render_prompt
from app.services.llm_providers import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMProviderError,
    create_provider,
    sanitize_error_message,
)

logger = logging.getLogger(__name__)

ProviderFactory = Callable[[LLMModel], BaseLLMProvider]


@dataclass(slots=True)
class _PromptTask:
    dataset_item_id: UUID | None
    prompt_text: str
    context: str | None


class ExperimentRunner:
    """Executes all `(model, prompt)` pairs for an experiment in the background."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        provider_factory: ProviderFactory | None = None,
        *,
        allow_mock: bool = False,
        base_backoff_seconds: float = 0.25,
    ) -> None:
        self._session_factory = session_factory
        self._provider_factory = provider_factory
        self._allow_mock = allow_mock
        self._base_backoff_seconds = base_backoff_seconds
        self._db_lock = asyncio.Lock()

    def _get_session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory or get_session_factory()

    def _build_provider(self, model: LLMModel) -> BaseLLMProvider:
        if self._provider_factory is not None:
            return self._provider_factory(model)
        return create_provider(model, allow_mock=self._allow_mock)

    @staticmethod
    def _build_generation_params(
        model: LLMModel,
        config_json: dict[str, Any],
    ) -> LLMGenerationParams:
        merged: dict[str, Any] = {}
        if isinstance(model.default_params, dict):
            merged.update(model.default_params)
        for key in ("temperature", "max_tokens", "top_p", "seed", "timeout_seconds"):
            if key in config_json and config_json[key] is not None:
                merged[key] = config_json[key]
        filtered = {
            k: v
            for k, v in merged.items()
            if k in {"temperature", "max_tokens", "top_p", "seed", "timeout_seconds"}
        }
        return LLMGenerationParams(**filtered)

    async def _is_cancelled(self, experiment_id: UUID) -> bool:
        session_factory = self._get_session_factory()
        async with self._db_lock, session_factory() as session:
            status = await session.scalar(
                select(Experiment.status).where(Experiment.id == experiment_id)
            )
            return status == ExperimentStatus.CANCELLED

    async def _execute_single_run(
        self,
        *,
        semaphore: asyncio.Semaphore,
        experiment_id: UUID,
        run_id: UUID,
        model: LLMModel,
        prompt_rendered: str,
        params: LLMGenerationParams,
        system_prompt: str | None,
        max_retries: int,
    ) -> bool:
        """Execute one `(model, prompt)` run and return True on success, False otherwise."""
        async with semaphore:
            if await self._is_cancelled(experiment_id):
                return False

            session_factory = self._get_session_factory()
            async with self._db_lock, session_factory() as session:
                run = await session.get(ExperimentRun, run_id)
                if run is None:
                    return False
                run.status = RunStatus.RUNNING
                await session.commit()

            snapshot_metadata: dict[str, Any] = {
                "model_identifier": model.model_identifier,
                "version_checkpoint": model.version_checkpoint,
                "temperature": params.temperature,
                "max_tokens": params.max_tokens,
                "top_p": params.top_p,
                "seed": params.seed,
            }

            try:
                provider = self._build_provider(model)
            except LLMProviderError as exc:
                await self._mark_run_failed(
                    run_id=run_id,
                    error_message=exc.message,
                    metadata={**snapshot_metadata, "error_code": exc.error_code},
                )
                return False
            except Exception as exc:
                await self._mark_run_failed(
                    run_id=run_id,
                    error_message=sanitize_error_message(
                        f"Failed to initialize provider: {exc.__class__.__name__}"
                    ),
                    metadata={**snapshot_metadata, "error_code": "PROVIDER_INIT_ERROR"},
                )
                return False

            attempt = 0
            while True:
                if await self._is_cancelled(experiment_id):
                    return False
                try:
                    result = await provider.generate(
                        prompt_rendered,
                        params,
                        system_prompt=system_prompt,
                    )
                    async with self._db_lock, session_factory() as session:
                        run = await session.get(ExperimentRun, run_id)
                        if run is not None:
                            run.response_text = result.text
                            run.latency_ms = result.latency_ms
                            run.prompt_tokens = result.prompt_tokens
                            run.completion_tokens = result.completion_tokens
                            run.total_tokens = result.total_tokens
                            run.status = RunStatus.COMPLETED
                            run.error_message = None
                            run.raw_metadata = {
                                **snapshot_metadata,
                                **result.raw_metadata,
                                "attempts": attempt + 1,
                            }
                            await session.commit()
                    return True
                except LLMProviderError as exc:
                    if exc.retryable and attempt < max_retries:
                        attempt += 1
                        backoff = self._base_backoff_seconds * (2 ** (attempt - 1))
                        await asyncio.sleep(backoff)
                        continue
                    await self._mark_run_failed(
                        run_id=run_id,
                        error_message=exc.message,
                        metadata={
                            **snapshot_metadata,
                            "error_code": exc.error_code,
                            "attempts": attempt + 1,
                        },
                    )
                    return False
                except Exception as exc:
                    await self._mark_run_failed(
                        run_id=run_id,
                        error_message=sanitize_error_message(
                            f"Unexpected error during generation: {exc.__class__.__name__}"
                        ),
                        metadata={
                            **snapshot_metadata,
                            "error_code": "UNEXPECTED_ERROR",
                            "attempts": attempt + 1,
                        },
                    )
                    return False

    async def _mark_run_failed(
        self,
        *,
        run_id: UUID,
        error_message: str,
        metadata: dict[str, Any],
    ) -> None:
        session_factory = self._get_session_factory()
        async with self._db_lock, session_factory() as session:
            run = await session.get(ExperimentRun, run_id)
            if run is not None:
                run.status = RunStatus.FAILED
                run.error_message = sanitize_error_message(error_message)
                run.raw_metadata = metadata
                await session.commit()

    async def run_experiment(
        self,
        experiment_id: UUID,
        *,
        max_concurrency: int = 4,
        max_retries: int = 2,
    ) -> None:
        """Execute an experiment using a fresh DB session with bounded concurrency."""
        session_factory = self._get_session_factory()
        try:
            async with session_factory() as session:
                stmt = (
                    select(Experiment)
                    .where(Experiment.id == experiment_id)
                    .options(
                        selectinload(Experiment.model_links).selectinload(ExperimentModel.model)
                    )
                )
                experiment = await session.scalar(stmt)
                if experiment is None:
                    logger.warning("Experiment %s not found for runner.", experiment_id)
                    return
                if experiment.status == ExperimentStatus.CANCELLED:
                    return

                experiment.status = ExperimentStatus.RUNNING
                experiment.started_at = datetime.now(UTC)
                experiment.completed_at = None
                experiment.error_message = None

                config_json = dict(experiment.config_json or {})
                prompt_template = experiment.prompt_template
                system_prompt = config_json.get("system_prompt")
                if not isinstance(system_prompt, str):
                    system_prompt = None

                models = [link.model for link in experiment.model_links if link.model is not None]
                if not models:
                    experiment.status = ExperimentStatus.FAILED
                    experiment.completed_at = datetime.now(UTC)
                    experiment.error_message = "No models linked to experiment."
                    await session.commit()
                    return

                prompt_tasks: list[_PromptTask] = []
                if experiment.dataset_id is not None:
                    items = list(
                        (
                            await session.scalars(
                                select(DatasetItem)
                                .where(DatasetItem.dataset_id == experiment.dataset_id)
                                .order_by(DatasetItem.position.asc())
                            )
                        ).all()
                    )
                    prompt_tasks = [
                        _PromptTask(
                            dataset_item_id=item.id,
                            prompt_text=item.prompt,
                            context=item.context,
                        )
                        for item in items
                    ]
                else:
                    raw_prompts = config_json.get("prompts", [])
                    if isinstance(raw_prompts, list):
                        prompt_tasks = [
                            _PromptTask(
                                dataset_item_id=None,
                                prompt_text=prompt,
                                context=None,
                            )
                            for prompt in raw_prompts
                            if isinstance(prompt, str) and prompt.strip()
                        ]

                if not prompt_tasks:
                    experiment.status = ExperimentStatus.FAILED
                    experiment.completed_at = datetime.now(UTC)
                    experiment.error_message = "No prompts or dataset items found to execute."
                    await session.commit()
                    return

                scheduled_runs: list[tuple[UUID, LLMModel, str, LLMGenerationParams]] = []
                for model in models:
                    params = self._build_generation_params(model, config_json)
                    for task in prompt_tasks:
                        rendered = render_prompt(prompt_template, task.prompt_text, task.context)
                        run = ExperimentRun(
                            experiment_id=experiment.id,
                            model_id=model.id,
                            dataset_item_id=task.dataset_item_id,
                            prompt_rendered=rendered,
                            status=RunStatus.PENDING,
                            raw_metadata={
                                "model_identifier": model.model_identifier,
                                "version_checkpoint": model.version_checkpoint,
                                "temperature": params.temperature,
                                "max_tokens": params.max_tokens,
                                "seed": params.seed,
                            },
                        )
                        session.add(run)
                        await session.flush()
                        scheduled_runs.append((run.id, model, rendered, params))

                await session.commit()

            semaphore = asyncio.Semaphore(max(1, max_concurrency))
            outcomes = await asyncio.gather(
                *[
                    self._execute_single_run(
                        semaphore=semaphore,
                        experiment_id=experiment_id,
                        run_id=run_id,
                        model=model,
                        prompt_rendered=rendered,
                        params=params,
                        system_prompt=system_prompt,
                        max_retries=max(0, max_retries),
                    )
                    for run_id, model, rendered, params in scheduled_runs
                ]
            )

            cancelled = await self._is_cancelled(experiment_id)
            async with session_factory() as session:
                experiment = await session.get(Experiment, experiment_id)
                if experiment is None:
                    return
                if cancelled or experiment.status == ExperimentStatus.CANCELLED:
                    experiment.status = ExperimentStatus.CANCELLED
                elif outcomes and not any(outcomes):
                    experiment.status = ExperimentStatus.FAILED
                    experiment.error_message = "All experiment runs failed."
                else:
                    experiment.status = ExperimentStatus.COMPLETED
                experiment.completed_at = datetime.now(UTC)
                await session.commit()

        except Exception as exc:
            logger.exception("Experiment runner failed unexpectedly for %s", experiment_id)
            async with session_factory() as session:
                error_text = sanitize_error_message(
                    f"Runner setup failure: {exc.__class__.__name__}"
                )
                experiment = await session.get(Experiment, experiment_id)
                if experiment is not None and experiment.status != ExperimentStatus.CANCELLED:
                    experiment.status = ExperimentStatus.FAILED
                    experiment.completed_at = datetime.now(UTC)
                    experiment.error_message = error_text
                    stale_runs = list(
                        (
                            await session.scalars(
                                select(ExperimentRun).where(
                                    ExperimentRun.experiment_id == experiment_id,
                                    ExperimentRun.status.in_(
                                        [RunStatus.PENDING, RunStatus.RUNNING]
                                    ),
                                )
                            )
                        ).all()
                    )
                    for run in stale_runs:
                        run.status = RunStatus.FAILED
                        run.error_message = error_text
                    await session.commit()


def dispatch_experiment_run(
    background_tasks: BackgroundTasks,
    experiment_id: UUID,
    *,
    runner: ExperimentRunner | None = None,
    max_concurrency: int = 4,
    max_retries: int = 2,
) -> None:
    """Queue an experiment run via FastAPI BackgroundTasks (swappable for Celery/Arq later)."""
    active_runner = runner or ExperimentRunner()
    background_tasks.add_task(
        active_runner.run_experiment,
        experiment_id,
        max_concurrency=max_concurrency,
        max_retries=max_retries,
    )
