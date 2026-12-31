"""Service layer for running response evaluators and aggregating benchmark metrics."""

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.database import get_session_factory
from app.core.exceptions import NotFoundError
from app.models.enums import EvaluationMetric, RunStatus
from app.models.evaluation import EvaluationResult
from app.models.experiment import Experiment, ExperimentRun
from app.models.llm_model import LLMModel
from app.services.evaluation import (
    BaseEvaluator,
    EvaluationInput,
    build_evaluator,
    clamp_score,
)
from app.services.llm_providers import BaseLLMProvider, create_provider

logger = logging.getLogger(__name__)

ProviderFactory = Callable[[LLMModel], BaseLLMProvider]


class EvaluationService:
    """Runs evaluators against completed ExperimentRuns and summarizes persisted scores."""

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

    def _get_session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory or get_session_factory()

    def _build_judge_provider(self, judge_model: LLMModel) -> BaseLLMProvider:
        if self._provider_factory is not None:
            return self._provider_factory(judge_model)
        return create_provider(judge_model, allow_mock=self._allow_mock)

    async def evaluate_experiment_runs(
        self,
        experiment_id: UUID,
        evaluator_names: list[str],
        *,
        judge_model_id: UUID | None = None,
        threshold: float = 0.7,
    ) -> int:
        """Evaluate all completed runs in an experiment using a fresh async DB session."""
        session_factory = self._get_session_factory()
        created_count = 0

        async with session_factory() as session:
            judge_provider: BaseLLMProvider | None = None
            if judge_model_id is not None:
                judge_model = await session.get(LLMModel, judge_model_id)
                if judge_model is None:
                    logger.warning(
                        "Judge model %s not found for experiment %s.",
                        judge_model_id,
                        experiment_id,
                    )
                else:
                    judge_provider = self._build_judge_provider(judge_model)

            evaluators: list[BaseEvaluator] = []
            for name in evaluator_names:
                try:
                    evaluators.append(build_evaluator(name, judge_provider=judge_provider))
                except ValueError as exc:
                    logger.warning("Skipping evaluator '%s': %s", name, exc)

            if not evaluators:
                logger.warning("No valid evaluators constructed for experiment %s.", experiment_id)
                return 0

            stmt = (
                select(ExperimentRun)
                .where(
                    ExperimentRun.experiment_id == experiment_id,
                    ExperimentRun.status == RunStatus.COMPLETED,
                )
                .options(selectinload(ExperimentRun.dataset_item))
            )
            runs = list((await session.scalars(stmt)).all())

            results_to_add: list[EvaluationResult] = []
            for run in runs:
                dataset_item = run.dataset_item
                eval_input = EvaluationInput(
                    prompt=run.prompt_rendered,
                    response_text=run.response_text or "",
                    expected_answer=dataset_item.expected_answer if dataset_item else None,
                    context=dataset_item.context if dataset_item else None,
                    category=dataset_item.category if dataset_item else None,
                    metadata=(
                        dict(dataset_item.metadata_json)
                        if dataset_item and isinstance(dataset_item.metadata_json, dict)
                        else {}
                    ),
                )

                for evaluator in evaluators:
                    try:
                        output = await evaluator.evaluate(eval_input, threshold=threshold)
                        results_to_add.append(
                            EvaluationResult(
                                experiment_run_id=run.id,
                                evaluator_name=output.evaluator_name,
                                tool_adapter=output.tool_adapter,
                                metric_name=output.metric_name,
                                score=output.score,
                                passed=output.passed,
                                rationale=output.rationale,
                                evidence_json=output.evidence_json,
                            )
                        )
                    except Exception as exc:
                        logger.warning(
                            "Evaluator '%s' failed on run %s: %s",
                            evaluator.name,
                            run.id,
                            exc.__class__.__name__,
                        )

            if results_to_add:
                session.add_all(results_to_add)
                await session.commit()
                created_count = len(results_to_add)

        return created_count

    async def list_evaluations(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        limit: int = 50,
        offset: int = 0,
        model_id: UUID | None = None,
        metric_name: EvaluationMetric | None = None,
        passed: bool | None = None,
    ) -> tuple[list[EvaluationResult], int]:
        """Return paginated EvaluationResult rows for an experiment with optional filters."""
        experiment = await session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")

        filters = [ExperimentRun.experiment_id == experiment_id]
        if model_id is not None:
            filters.append(ExperimentRun.model_id == model_id)
        if metric_name is not None:
            filters.append(EvaluationResult.metric_name == metric_name)
        if passed is not None:
            filters.append(EvaluationResult.passed == passed)

        count_stmt = (
            select(func.count(EvaluationResult.id))
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .where(*filters)
        )
        items_stmt = (
            select(EvaluationResult)
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .where(*filters)
            .order_by(EvaluationResult.created_at.desc(), EvaluationResult.id.desc())
            .limit(limit)
            .offset(offset)
        )

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def get_metrics_summary(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> dict[str, Any]:
        """Aggregate per-model and per-metric statistics (0.0-1.0, higher is better)."""
        experiment = await session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")

        stmt = (
            select(
                LLMModel.id,
                LLMModel.name,
                EvaluationResult.metric_name,
                EvaluationResult.score,
                EvaluationResult.passed,
            )
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .join(LLMModel, ExperimentRun.model_id == LLMModel.id)
            .where(
                ExperimentRun.experiment_id == experiment_id,
                EvaluationResult.score.is_not(None),
            )
        )
        rows = (await session.execute(stmt)).all()

        grouped: dict[UUID, dict[str, Any]] = {}
        all_scores: list[float] = []

        for model_id, model_name, metric_name, score, passed in rows:
            score_val = float(score)
            all_scores.append(score_val)
            metric_key = (
                metric_name.value if isinstance(metric_name, EvaluationMetric) else str(metric_name)
            )
            if model_id not in grouped:
                grouped[model_id] = {
                    "model_name": model_name,
                    "all_scores": [],
                    "metrics": defaultdict(lambda: {"scores": [], "passes": 0}),
                }
            grouped[model_id]["all_scores"].append(score_val)
            bucket = grouped[model_id]["metrics"][metric_key]
            bucket["scores"].append(score_val)
            if passed:
                bucket["passes"] += 1

        model_summaries: list[dict[str, Any]] = []
        for model_id, data in sorted(grouped.items(), key=lambda kv: kv[1]["model_name"]):
            metric_items: list[dict[str, Any]] = []
            for metric_key, bucket in sorted(data["metrics"].items()):
                scores: list[float] = bucket["scores"]
                count = len(scores)
                metric_items.append(
                    {
                        "metric_name": metric_key,
                        "count": count,
                        "mean_score": clamp_score(sum(scores) / count),
                        "min_score": clamp_score(min(scores)),
                        "max_score": clamp_score(max(scores)),
                        "pass_rate": clamp_score(bucket["passes"] / count),
                    }
                )
            model_scores: list[float] = data["all_scores"]
            model_summaries.append(
                {
                    "model_id": model_id,
                    "model_name": data["model_name"],
                    "overall_mean_score": clamp_score(sum(model_scores) / len(model_scores)),
                    "total_evaluations": len(model_scores),
                    "metrics": metric_items,
                }
            )

        return {
            "experiment_id": experiment_id,
            "metric_direction": "higher_is_better_0_to_1",
            "total_evaluations": len(all_scores),
            "overall_mean_score": (
                clamp_score(sum(all_scores) / len(all_scores)) if all_scores else None
            ),
            "models": model_summaries,
        }


evaluation_service = EvaluationService()
