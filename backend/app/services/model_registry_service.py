"""Service layer for managing registered LLM models."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import ModelProvider
from app.models.experiment import ExperimentModel, ExperimentRun
from app.models.llm_model import LLMModel
from app.schemas.llm_model import LLMModelCreate, LLMModelUpdate


class ModelRegistryService:
    """Domain logic and persistence queries for registered LLM models."""

    async def list_models(
        self,
        session: AsyncSession,
        limit: int = 20,
        offset: int = 0,
        provider: ModelProvider | None = None,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[list[LLMModel], int]:
        """Return paginated LLM models and total matching count."""
        filters = []
        if provider is not None:
            filters.append(LLMModel.provider == provider)
        if is_active is not None:
            filters.append(LLMModel.is_active == is_active)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    LLMModel.name.ilike(pattern),
                    LLMModel.display_name.ilike(pattern),
                    LLMModel.model_identifier.ilike(pattern),
                )
            )

        count_stmt = select(func.count(LLMModel.id))
        items_stmt = (
            select(LLMModel)
            .order_by(LLMModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            items_stmt = items_stmt.where(*filters)

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def get_model(self, session: AsyncSession, model_id: UUID) -> LLMModel:
        """Fetch a single registered model by UUID or raise NotFoundError."""
        model = await session.get(LLMModel, model_id)
        if model is None:
            raise NotFoundError(f"Model '{model_id}' not found.")
        return model

    async def create_model(
        self,
        session: AsyncSession,
        payload: LLMModelCreate,
    ) -> LLMModel:
        """Register a new LLM model after verifying unique name."""
        existing = await session.scalar(
            select(LLMModel.id).where(LLMModel.name == payload.name)
        )
        if existing is not None:
            raise ConflictError(f"A model named '{payload.name}' already exists.")

        model = LLMModel(**payload.model_dump())
        session.add(model)
        await session.commit()
        await session.refresh(model)
        return model

    async def update_model(
        self,
        session: AsyncSession,
        model_id: UUID,
        payload: LLMModelUpdate,
    ) -> LLMModel:
        """Apply partial updates to an existing registered LLM model."""
        model = await self.get_model(session, model_id)
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(model, field, value)

        await session.commit()
        await session.refresh(model)
        return model

    async def delete_model(self, session: AsyncSession, model_id: UUID) -> None:
        """Delete a model if it is not referenced by existing experiments or runs."""
        model = await self.get_model(session, model_id)

        linked_exp = await session.scalar(
            select(ExperimentModel.id).where(ExperimentModel.model_id == model_id).limit(1)
        )
        linked_run = await session.scalar(
            select(ExperimentRun.id).where(ExperimentRun.model_id == model_id).limit(1)
        )
        if linked_exp is not None or linked_run is not None:
            raise ConflictError(
                f"Model '{model.name}' cannot be deleted because it is referenced by experiments."
            )

        await session.delete(model)
        await session.commit()


model_registry_service = ModelRegistryService()
