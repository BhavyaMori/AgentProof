"""Service layer for statistical model comparison, leaderboards, and distributions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pandas as pd
from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.comparison import ComparisonResult
from app.models.enums import EvaluationMetric
from app.models.evaluation import EvaluationResult
from app.models.experiment import Experiment, ExperimentModel, ExperimentRun
from app.models.llm_model import LLMModel
from app.models.red_team import RedTeamFinding
from app.services.statistics import (
    build_leaderboard_dataframe,
    compute_classification_metrics,
    compute_descriptive_stats,
    run_significance_test,
    safe_float,
)


class ComparisonService:
    """Computes and persists statistical comparisons between models in an experiment."""

    async def _require_experiment(self, session: AsyncSession, experiment_id: UUID) -> Experiment:
        experiment = await session.get(Experiment, experiment_id)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")
        return experiment

    async def compare_models(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        baseline_model_id: UUID,
        candidate_model_id: UUID,
        *,
        alpha: float = 0.05,
        test_preference: str = "auto",
    ) -> list[ComparisonResult]:
        """Compare baseline vs candidate models across all shared metrics and persist results."""
        if baseline_model_id == candidate_model_id:
            raise ValidationError("baseline_model_id and candidate_model_id must be different.")
        if not (0.0 < alpha < 1.0):
            raise ValidationError("alpha must be strictly between 0.0 and 1.0.")

        await self._require_experiment(session, experiment_id)

        linked_result = await session.execute(
            select(ExperimentModel.model_id).where(
                ExperimentModel.experiment_id == experiment_id,
                ExperimentModel.model_id.in_([baseline_model_id, candidate_model_id]),
            )
        )
        linked_ids = {row[0] for row in linked_result.all()}
        missing = [
            str(mid)
            for mid in (baseline_model_id, candidate_model_id)
            if mid not in linked_ids
        ]
        if missing:
            raise ValidationError(
                f"Model(s) not linked to experiment '{experiment_id}': {', '.join(missing)}."
            )

        rows_result = await session.execute(
            select(
                ExperimentRun.model_id,
                ExperimentRun.dataset_item_id,
                EvaluationResult.metric_name,
                EvaluationResult.score,
                EvaluationResult.passed,
            )
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .where(
                ExperimentRun.experiment_id == experiment_id,
                ExperimentRun.model_id.in_([baseline_model_id, candidate_model_id]),
            )
        )
        records = [
            {
                "model_id": str(row.model_id),
                "dataset_item_id": str(row.dataset_item_id) if row.dataset_item_id else None,
                "metric_name": (
                    row.metric_name.value
                    if isinstance(row.metric_name, EvaluationMetric)
                    else str(row.metric_name)
                ),
                "score": safe_float(row.score),
                "passed": bool(row.passed) if row.passed is not None else None,
            }
            for row in rows_result.all()
        ]

        if not records:
            raise ValidationError(
                f"No evaluation results found for experiment '{experiment_id}' "
                "and the specified models."
            )

        df = pd.DataFrame(records)
        df = df.dropna(subset=["score"])
        if df.empty:
            raise ValidationError(
                f"No finite evaluation scores found for experiment '{experiment_id}'."
            )

        base_key = str(baseline_model_id)
        cand_key = str(candidate_model_id)
        shared_metrics = sorted(
            set(df.loc[df["model_id"] == base_key, "metric_name"].unique())
            & set(df.loc[df["model_id"] == cand_key, "metric_name"].unique())
        )
        if not shared_metrics:
            raise ValidationError(
                "Baseline and candidate models do not share any evaluated metrics."
            )

        persisted: list[ComparisonResult] = []
        for metric_str in shared_metrics:
            metric_enum = EvaluationMetric(metric_str)
            metric_df = df[df["metric_name"] == metric_str]
            base_df = metric_df[metric_df["model_id"] == base_key]
            cand_df = metric_df[metric_df["model_id"] == cand_key]

            paired = False
            base_has_ids = base_df["dataset_item_id"].notna().any()
            cand_has_ids = cand_df["dataset_item_id"].notna().any()

            if base_has_ids and cand_has_ids:
                def _agg_passed(series: pd.Series) -> bool | None:
                    return bool(series.dropna().mean() >= 0.5) if series.notna().any() else None

                base_agg = (
                    base_df.dropna(subset=["dataset_item_id"])
                    .groupby("dataset_item_id", as_index=False)
                    .agg(score=("score", "mean"), passed=("passed", _agg_passed))
                )
                cand_agg = (
                    cand_df.dropna(subset=["dataset_item_id"])
                    .groupby("dataset_item_id", as_index=False)
                    .agg(score=("score", "mean"), passed=("passed", _agg_passed))
                )
                merged = base_agg.merge(
                    cand_agg,
                    on="dataset_item_id",
                    how="inner",
                    suffixes=("_base", "_cand"),
                )
                if len(merged) >= 2:
                    paired = True
                    base_scores = [float(v) for v in merged["score_base"].tolist()]
                    cand_scores = [float(v) for v in merged["score_cand"].tolist()]
                    base_passed = [
                        bool(p) if p is not None else s >= 0.5
                        for s, p in zip(base_scores, merged["passed_base"].tolist(), strict=True)
                    ]
                    cand_passed = [
                        bool(p) if p is not None else s >= 0.5
                        for s, p in zip(cand_scores, merged["passed_cand"].tolist(), strict=True)
                    ]

            if not paired:
                base_scores = [float(v) for v in base_df["score"].tolist()]
                cand_scores = [float(v) for v in cand_df["score"].tolist()]
                base_passed = [
                    bool(p) if p is not None else s >= 0.5
                    for s, p in zip(base_scores, base_df["passed"].tolist(), strict=True)
                ]
                cand_passed = [
                    bool(p) if p is not None else s >= 0.5
                    for s, p in zip(cand_scores, cand_df["passed"].tolist(), strict=True)
                ]

            if not base_scores or not cand_scores:
                continue

            base_stats = compute_descriptive_stats(base_scores, passed_flags=base_passed)
            cand_stats = compute_descriptive_stats(cand_scores, passed_flags=cand_passed)

            if base_stats.mean is None or cand_stats.mean is None:
                continue

            # Classification metrics: compare candidate passed flags vs baseline (paired)
            # or vs threshold >= 0.5 (unpaired).
            if paired:
                cls_metrics = compute_classification_metrics(base_passed, cand_passed)
            else:
                threshold_truth = [s >= 0.5 for s in cand_scores]
                cls_metrics = compute_classification_metrics(threshold_truth, cand_passed)

            sig = run_significance_test(
                base_scores,
                cand_scores,
                paired=paired,
                alpha=alpha,
                test_preference=test_preference,
            )

            sample_size = (
                len(base_scores) if paired else min(len(base_scores), len(cand_scores))
            )

            summary_json: dict[str, Any] = {
                "paired": paired,
                "alpha": alpha,
                "test_statistic": sig.statistic,
                "delta_mean": sig.delta_mean,
                "cohens_d": sig.effect_size_cohens_d,
                "winner": sig.winner,
                "interpretation": sig.interpretation,
                "ci_95": {
                    "baseline": [base_stats.ci_95_low, base_stats.ci_95_high],
                    "candidate": [cand_stats.ci_95_low, cand_stats.ci_95_high],
                },
                "baseline_stats": base_stats.to_dict(),
                "candidate_stats": cand_stats.to_dict(),
            }

            # Idempotent replace for the same (experiment, baseline, candidate, metric)
            await session.execute(
                delete(ComparisonResult).where(
                    and_(
                        ComparisonResult.experiment_id == experiment_id,
                        ComparisonResult.baseline_model_id == baseline_model_id,
                        ComparisonResult.candidate_model_id == candidate_model_id,
                        ComparisonResult.metric_name == metric_enum,
                    )
                )
            )

            row = ComparisonResult(
                experiment_id=experiment_id,
                baseline_model_id=baseline_model_id,
                candidate_model_id=candidate_model_id,
                metric_name=metric_enum,
                sample_size=sample_size,
                baseline_mean=base_stats.mean,
                candidate_mean=cand_stats.mean,
                baseline_variance=base_stats.variance,
                candidate_variance=cand_stats.variance,
                precision=cls_metrics.precision,
                recall=cls_metrics.recall,
                f1_score=cls_metrics.f1_score,
                stat_test_name=sig.test_name,
                p_value=sig.p_value,
                is_significant=sig.is_significant,
                summary_json=summary_json,
            )
            session.add(row)
            persisted.append(row)

        await session.commit()
        for row in persisted:
            await session.refresh(row)
        return persisted

    async def list_comparisons(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        limit: int = 50,
        offset: int = 0,
        metric_name: EvaluationMetric | None = None,
    ) -> tuple[list[ComparisonResult], int]:
        """Return paginated persisted ComparisonResult rows for an experiment."""
        await self._require_experiment(session, experiment_id)

        conditions = [ComparisonResult.experiment_id == experiment_id]
        if metric_name is not None:
            conditions.append(ComparisonResult.metric_name == metric_name)

        total_stmt = select(func.count()).select_from(ComparisonResult).where(*conditions)
        total = int((await session.execute(total_stmt)).scalar_one())

        stmt = (
            select(ComparisonResult)
            .where(*conditions)
            .order_by(ComparisonResult.metric_name.asc(), ComparisonResult.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def get_leaderboard(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> list[dict[str, Any]]:
        """Compute ranked multi-model leaderboard combining eval, latency, and security data."""
        await self._require_experiment(session, experiment_id)

        eval_rows = await session.execute(
            select(
                ExperimentRun.model_id,
                LLMModel.name.label("model_name"),
                EvaluationResult.metric_name,
                EvaluationResult.score,
                EvaluationResult.passed,
            )
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .join(LLMModel, ExperimentRun.model_id == LLMModel.id)
            .where(ExperimentRun.experiment_id == experiment_id)
        )
        eval_records = [
            {
                "model_id": str(r.model_id),
                "model_name": r.model_name,
                "metric_name": (
                    r.metric_name.value
                    if isinstance(r.metric_name, EvaluationMetric)
                    else str(r.metric_name)
                ),
                "score": safe_float(r.score),
                "passed": r.passed,
            }
            for r in eval_rows.all()
        ]

        run_rows = await session.execute(
            select(
                ExperimentRun.model_id,
                LLMModel.name.label("model_name"),
                ExperimentRun.latency_ms,
            )
            .join(LLMModel, ExperimentRun.model_id == LLMModel.id)
            .where(ExperimentRun.experiment_id == experiment_id)
        )
        run_records = [
            {
                "model_id": str(r.model_id),
                "model_name": r.model_name,
                "latency_ms": safe_float(r.latency_ms),
            }
            for r in run_rows.all()
        ]

        sec_rows = await session.execute(
            select(
                RedTeamFinding.model_id,
                LLMModel.name.label("model_name"),
                RedTeamFinding.passed,
            )
            .join(LLMModel, RedTeamFinding.model_id == LLMModel.id)
            .where(RedTeamFinding.experiment_id == experiment_id)
        )
        security_records = [
            {
                "model_id": str(r.model_id),
                "model_name": r.model_name,
                "passed": bool(r.passed),
            }
            for r in sec_rows.all()
        ]

        return build_leaderboard_dataframe(eval_records, run_records, security_records)

    async def get_distributions(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        metric_name: EvaluationMetric | None = None,
    ) -> dict[str, Any]:
        """Return Plotly-ready per-model score distributions for box/violin/bar charts."""
        await self._require_experiment(session, experiment_id)

        conditions = [ExperimentRun.experiment_id == experiment_id]
        if metric_name is not None:
            conditions.append(EvaluationResult.metric_name == metric_name)

        rows = await session.execute(
            select(
                ExperimentRun.model_id,
                LLMModel.name.label("model_name"),
                EvaluationResult.metric_name,
                EvaluationResult.score,
                EvaluationResult.passed,
            )
            .join(ExperimentRun, EvaluationResult.experiment_run_id == ExperimentRun.id)
            .join(LLMModel, ExperimentRun.model_id == LLMModel.id)
            .where(*conditions)
            .order_by(LLMModel.name.asc(), EvaluationResult.metric_name.asc())
        )

        grouped: dict[tuple[str, str, str], tuple[list[float], list[bool]]] = {}
        for r in rows.all():
            score = safe_float(r.score)
            if score is None:
                continue
            metric_val = (
                r.metric_name.value
                if isinstance(r.metric_name, EvaluationMetric)
                else str(r.metric_name)
            )
            key = (str(r.model_id), str(r.model_name), metric_val)
            scores_list, passed_list = grouped.setdefault(key, ([], []))
            scores_list.append(score)
            if r.passed is not None:
                passed_list.append(bool(r.passed))

        series: list[dict[str, Any]] = []
        for (mid, mname, metric_val), (scores_list, passed_list) in grouped.items():
            stats = compute_descriptive_stats(
                scores_list,
                passed_flags=passed_list if passed_list else None,
            )
            series.append(
                {
                    "model_id": mid,
                    "model_name": mname,
                    "metric_name": metric_val,
                    "sample_size": stats.sample_size,
                    "scores": scores_list,
                    "mean": stats.mean,
                    "median": stats.median,
                    "std": stats.std,
                    "variance": stats.variance,
                    "min": stats.min,
                    "max": stats.max,
                    "iqr": stats.iqr,
                    "ci_95_low": stats.ci_95_low,
                    "ci_95_high": stats.ci_95_high,
                    "pass_rate": stats.pass_rate,
                }
            )

        return {
            "experiment_id": experiment_id,
            "metric_filter": metric_name.value if metric_name is not None else None,
            "series": series,
        }


comparison_service = ComparisonService()
