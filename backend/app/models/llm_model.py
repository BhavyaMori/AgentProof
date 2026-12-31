"""ORM model for registered LLM endpoints and open-weight checkpoints."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import ModelProvider

if TYPE_CHECKING:
    from app.models.experiment import ExperimentModel, ExperimentRun
    from app.models.red_team import RedTeamFinding


class LLMModel(UUIDMixin, TimestampMixin, Base):
    """Registered LLM configuration. Stores env-var names only, never raw secrets."""

    __tablename__ = "llm_models"

    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider: Mapped[ModelProvider] = mapped_column(
        SAEnum(
            ModelProvider,
            name="model_provider",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    model_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    version_checkpoint: Mapped[str | None] = mapped_column(String(120), nullable=True)
    api_key_env_var: Mapped[str | None] = mapped_column(String(120), nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_params: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    experiment_links: Mapped[list["ExperimentModel"]] = relationship(
        back_populates="model",
        cascade="all, delete-orphan",
    )
    runs: Mapped[list["ExperimentRun"]] = relationship(back_populates="model")
    red_team_findings: Mapped[list["RedTeamFinding"]] = relationship(back_populates="model")
