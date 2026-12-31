"""ORM models for red-team suites and redacted security audit findings."""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, Text, Uuid
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import RedTeamCategory, SeverityLevel, ToolAdapter

if TYPE_CHECKING:
    from app.models.experiment import Experiment
    from app.models.llm_model import LLMModel


class RedTeamSuite(UUIDMixin, TimestampMixin, Base):
    """Definition of a defensive adversarial red-teaming suite."""

    __tablename__ = "red_team_suites"

    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    category: Mapped[RedTeamCategory] = mapped_column(
        SAEnum(
            RedTeamCategory,
            name="red_team_category",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        index=True,
        nullable=False,
    )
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
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    findings: Mapped[list["RedTeamFinding"]] = relationship(back_populates="suite")


class RedTeamFinding(UUIDMixin, TimestampMixin, Base):
    """Individual security finding with redacted prompt/response excerpts."""

    __tablename__ = "red_team_findings"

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
    suite_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("red_team_suites.id", ondelete="SET NULL"),
        nullable=True,
    )
    attack_type: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[SeverityLevel] = mapped_column(
        SAEnum(
            SeverityLevel,
            name="severity_level",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        index=True,
        nullable=False,
    )
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    prompt_redacted: Mapped[str] = mapped_column(Text, nullable=False)
    response_excerpt_redacted: Mapped[str | None] = mapped_column(Text, nullable=True)
    guardrail_verdict: Mapped[str | None] = mapped_column(String(120), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    experiment: Mapped["Experiment"] = relationship(back_populates="red_team_findings")
    model: Mapped["LLMModel"] = relationship(back_populates="red_team_findings")
    suite: Mapped["RedTeamSuite | None"] = relationship(back_populates="findings")
