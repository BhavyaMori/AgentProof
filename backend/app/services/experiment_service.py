"""Service layer for creating, querying, cancelling, and snapshotting experiments."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.dataset import Dataset
from app.models.enums import ExperimentStatus, ExperimentType, RunStatus
from app.models.experiment import Experiment, ExperimentModel, ExperimentRun
from app.models.llm_model import LLMModel
from app.schemas.experiment import ExperimentCreate


def render_prompt(
    template: str | None,
    prompt: str,
    context: str | None = None,
) -> str:
    """Safely substitute `{prompt}` and `{context}` placeholders without eval or brace errors."""
    if not template:
        return prompt

    rendered = template.replace("{prompt}", prompt)
    if "{context}" in rendered:
        rendered = rendered.replace("{context}", context or "")
    return rendered


class ExperimentService:
    """Domain logic and persistence queries for AgentProof experiments."""

    render_prompt = staticmethod(render_prompt)

    async def create_experiment(
        self,
        session: AsyncSession,
        payload: ExperimentCreate,
    ) -> Experiment:
        """Create an experiment, validate linked models/dataset, and snapshot hashes & config."""
        models = list(
            (
                await session.scalars(select(LLMModel).where(LLMModel.id.in_(payload.model_ids)))
            ).all()
        )
        found_ids = {model.id for model in models}
        missing_ids = [str(model_id) for model_id in payload.model_ids if model_id not in found_ids]
        if missing_ids:
            raise ValidationError(f"Unknown model ID(s): {', '.join(missing_ids)}.")

        inactive = [model.name for model in models if not model.is_active]
        if inactive:
            raise ValidationError(f"Inactive model(s) cannot be selected: {', '.join(inactive)}.")

        dataset_hash: str | None = None
        if payload.dataset_id is not None:
            dataset = await session.get(Dataset, payload.dataset_id)
            if dataset is None:
                raise NotFoundError(f"Dataset '{payload.dataset_id}' not found.")
            dataset_hash = dataset.content_hash

        config_json = dict(payload.config_json)
        if payload.prompts is not None:
            config_json["prompts"] = payload.prompts

        experiment = Experiment(
            name=payload.name,
            description=payload.description,
            experiment_type=payload.experiment_type,
            status=ExperimentStatus.PENDING,
            dataset_id=payload.dataset_id,
            dataset_hash=dataset_hash,
            prompt_template=payload.prompt_template,
            config_json=config_json,
        )
        session.add(experiment)
        await session.flush()

        model_roles = payload.model_roles or {}
        for model_id in payload.model_ids:
            role = model_roles.get(model_id)
            session.add(
                ExperimentModel(
                    experiment_id=experiment.id,
                    model_id=model_id,
                    role=role,
                )
            )

        await session.commit()
        return await self.get_experiment(session, experiment.id)

    async def list_experiments(
        self,
        session: AsyncSession,
        limit: int = 20,
        offset: int = 0,
        status: ExperimentStatus | None = None,
        experiment_type: ExperimentType | None = None,
        dataset_id: UUID | None = None,
    ) -> tuple[list[Experiment], int]:
        """Return paginated experiments matching optional filters."""
        filters = []
        if status is not None:
            filters.append(Experiment.status == status)
        if experiment_type is not None:
            filters.append(Experiment.experiment_type == experiment_type)
        if dataset_id is not None:
            filters.append(Experiment.dataset_id == dataset_id)

        count_stmt = select(func.count(Experiment.id))
        items_stmt = (
            select(Experiment)
            .order_by(Experiment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            items_stmt = items_stmt.where(*filters)

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def get_experiment(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> Experiment:
        """Fetch an experiment with linked models or raise NotFoundError."""
        stmt = (
            select(Experiment)
            .where(Experiment.id == experiment_id)
            .options(selectinload(Experiment.model_links))
        )
        experiment = await session.scalar(stmt)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")
        return experiment

    async def get_run_counts(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> dict[str, int]:
        """Aggregate `ExperimentRun` status counts for the given experiment."""
        stmt = (
            select(ExperimentRun.status, func.count(ExperimentRun.id))
            .where(ExperimentRun.experiment_id == experiment_id)
            .group_by(ExperimentRun.status)
        )
        rows = (await session.execute(stmt)).all()
        counts = {
            RunStatus.PENDING.value: 0,
            RunStatus.RUNNING.value: 0,
            RunStatus.COMPLETED.value: 0,
            RunStatus.FAILED.value: 0,
        }
        for run_status, count in rows:
            key = run_status.value if isinstance(run_status, RunStatus) else str(run_status)
            if key in counts:
                counts[key] = int(count)
        counts["total"] = sum(counts.values())
        return counts

    async def list_experiment_runs(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        limit: int = 50,
        offset: int = 0,
        model_id: UUID | None = None,
        status: RunStatus | None = None,
    ) -> tuple[list[ExperimentRun], int]:
        """Return paginated runs belonging to an experiment."""
        await self.get_experiment(session, experiment_id)

        filters = [ExperimentRun.experiment_id == experiment_id]
        if model_id is not None:
            filters.append(ExperimentRun.model_id == model_id)
        if status is not None:
            filters.append(ExperimentRun.status == status)

        count_stmt = select(func.count(ExperimentRun.id)).where(*filters)
        items_stmt = (
            select(ExperimentRun)
            .where(*filters)
            .order_by(ExperimentRun.created_at.asc(), ExperimentRun.id.asc())
            .limit(limit)
            .offset(offset)
        )

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def mark_cancelled(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> Experiment:
        """Mark a pending or running experiment as cancelled."""
        experiment = await self.get_experiment(session, experiment_id)
        if experiment.status in {ExperimentStatus.COMPLETED, ExperimentStatus.CANCELLED}:
            raise ConflictError(
                f"Experiment '{experiment_id}' cannot be cancelled from status "
                f"'{experiment.status.value}'."
            )
        experiment.status = ExperimentStatus.CANCELLED
        await session.commit()
        await session.refresh(experiment)
        return experiment

    async def delete_experiment(
        self,
        session: AsyncSession,
        experiment_id: UUID,
    ) -> None:
        """Delete an experiment and cascade-delete its links and runs."""
        experiment = await self.get_experiment(session, experiment_id)
        await session.delete(experiment)
        await session.commit()


experiment_service = ExperimentService()
