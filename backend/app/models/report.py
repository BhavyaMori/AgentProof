"""ORM model for generated evaluation and security audit reports."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin, utc_now
from app.models.enums import ReportFormat

if TYPE_CHECKING:
    from app.models.experiment import Experiment


class Report(UUIDMixin, TimestampMixin, Base):
    """Exported report metadata linked to an experiment."""

    __tablename__ = "reports"

    experiment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    format: Mapped[ReportFormat] = mapped_column(
        SAEnum(
            ReportFormat,
            name="report_format",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    experiment: Mapped["Experiment"] = relationship(back_populates="reports")
