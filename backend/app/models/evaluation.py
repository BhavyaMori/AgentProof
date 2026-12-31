"""ORM model for metric-level evaluation scores attached to experiment runs."""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    String,
    Text,
    Uuid,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import EvaluationMetric, ToolAdapter

if TYPE_CHECKING:
    from app.models.experiment import ExperimentRun


class EvaluationResult(UUIDMixin, TimestampMixin, Base):
    """Metric score produced by an evaluator or judge for a single experiment run."""

    __tablename__ = "evaluation_results"
    __table_args__ = (
        CheckConstraint(
            "score IS NULL OR (score >= 0.0 AND score <= 1.0)",
            name="ck_evaluation_results_score_range",
        ),
    )

    experiment_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiment_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evaluator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    tool_adapter: Mapped[ToolAdapter] = mapped_column(
        SAEnum(
            ToolAdapter,
            name="tool_adapter",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=ToolAdapter.INTERNAL,
        nullable=False,
    )
    metric_name: Mapped[EvaluationMetric] = mapped_column(
        SAEnum(
            EvaluationMetric,
            name="evaluation_metric",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        index=True,
        nullable=False,
    )
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    experiment_run: Mapped["ExperimentRun"] = relationship(back_populates="evaluations")
