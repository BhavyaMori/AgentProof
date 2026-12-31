"""ORM model for statistical comparisons between baseline and candidate models."""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import EvaluationMetric

if TYPE_CHECKING:
    from app.models.experiment import Experiment
    from app.models.llm_model import LLMModel


class ComparisonResult(UUIDMixin, TimestampMixin, Base):
    """Statistical comparison metrics between two models on a shared experiment."""

    __tablename__ = "comparison_results"

    experiment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    baseline_model_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("llm_models.id", ondelete="CASCADE"),
        nullable=False,
    )
    candidate_model_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("llm_models.id", ondelete="CASCADE"),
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
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_mean: Mapped[float] = mapped_column(Float, nullable=False)
    candidate_mean: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_variance: Mapped[float | None] = mapped_column(Float, nullable=True)
    candidate_variance: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    stat_test_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    p_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_significant: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    experiment: Mapped["Experiment"] = relationship(back_populates="comparison_results")
    baseline_model: Mapped["LLMModel"] = relationship(foreign_keys=[baseline_model_id])
    candidate_model: Mapped["LLMModel"] = relationship(foreign_keys=[candidate_model_id])
