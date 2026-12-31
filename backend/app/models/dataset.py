"""ORM models for uploaded evaluation datasets and their individual items."""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import DatasetFormat

if TYPE_CHECKING:
    from app.models.experiment import Experiment


class Dataset(UUIDMixin, TimestampMixin, Base):
    """Metadata and integrity hash for an uploaded evaluation dataset."""

    __tablename__ = "datasets"

    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    format: Mapped[DatasetFormat] = mapped_column(
        SAEnum(
            DatasetFormat,
            name="dataset_format",
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    items: Mapped[list["DatasetItem"]] = relationship(
        back_populates="dataset",
        cascade="all, delete-orphan",
        order_by="DatasetItem.position",
    )
    experiments: Mapped[list["Experiment"]] = relationship(back_populates="dataset")


class DatasetItem(UUIDMixin, TimestampMixin, Base):
    """Single prompt/reference row belonging to a dataset."""

    __tablename__ = "dataset_items"

    dataset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    dataset: Mapped["Dataset"] = relationship(back_populates="items")
