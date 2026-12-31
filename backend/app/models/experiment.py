"""ORM models for experiments, model assignments, and individual prompt runs."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import ExperimentStatus, ExperimentType, RunStatus

if TYPE_CHECKING:
    from app.models.comparison import ComparisonResult
    from app.models.dataset import Dataset, DatasetItem
    from app.models.evaluation import EvaluationResult
    from app.models.llm_model import LLMModel
    from app.models.red_team import RedTeamFinding
    from app.models.report import Report


class Experiment(UUIDMixin, TimestampMixin, Base):
    """Top-level evaluation, benchmark, comparison, or red-teaming experiment."""

    __tablename__ = "experiments"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    experiment_type: Mapped[ExperimentType] = mapped_column(
        SAEnum(
            ExperimentType,
            name="experiment_type",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        index=True,
        nullable=False,
    )
    status: Mapped[ExperimentStatus] = mapped_column(
        SAEnum(
            ExperimentStatus,
            name="experiment_status",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=ExperimentStatus.PENDING,
        index=True,
        nullable=False,
    )
    dataset_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("datasets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    dataset_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    dataset: Mapped["Dataset | None"] = relationship(back_populates="experiments")
    model_links: Mapped[list["ExperimentModel"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    runs: Mapped[list["ExperimentRun"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    red_team_findings: Mapped[list["RedTeamFinding"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    comparison_results: Mapped[list["ComparisonResult"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
    )


class ExperimentModel(UUIDMixin, TimestampMixin, Base):
    """Association table linking experiments to participating LLM models."""

    __tablename__ = "experiment_models"
    __table_args__ = (
        UniqueConstraint("experiment_id", "model_id", name="uq_experiment_models_pair"),
    )

    experiment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("llm_models.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str | None] = mapped_column(String(40), nullable=True)

    experiment: Mapped["Experiment"] = relationship(back_populates="model_links")
    model: Mapped["LLMModel"] = relationship(back_populates="experiment_links")


class ExperimentRun(UUIDMixin, TimestampMixin, Base):
    """Execution record for a single prompt sent to a single model in an experiment."""

    __tablename__ = "experiment_runs"

    experiment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    model_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("llm_models.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    dataset_item_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("dataset_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    prompt_rendered: Mapped[str] = mapped_column(Text, nullable=False)
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[RunStatus] = mapped_column(
        SAEnum(
            RunStatus,
            name="run_status",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=RunStatus.PENDING,
        index=True,
        nullable=False,
    )
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    experiment: Mapped["Experiment"] = relationship(back_populates="runs")
    model: Mapped["LLMModel"] = relationship(back_populates="runs")
    dataset_item: Mapped["DatasetItem | None"] = relationship()
    evaluations: Mapped[list["EvaluationResult"]] = relationship(
        back_populates="experiment_run",
        cascade="all, delete-orphan",
    )
