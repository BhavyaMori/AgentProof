"""Service layer for dataset uploads, parsing, integrity hashing, and queries."""

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import UploadFile
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import NotFoundError, PayloadTooLargeError, ValidationError
from app.models.dataset import Dataset, DatasetItem
from app.models.enums import DatasetFormat

_STANDARD_FIELDS = {"prompt", "expected_answer", "context", "category"}
_EXTENSION_FORMAT_MAP: dict[str, DatasetFormat] = {
    ".csv": DatasetFormat.CSV,
    ".json": DatasetFormat.JSON,
    ".jsonl": DatasetFormat.JSONL,
}
_ALLOWED_MIME_PREFIXES = ("text/",)
_ALLOWED_MIME_TYPES = {
    "application/json",
    "application/x-ndjson",
    "application/jsonl",
    "application/csv",
    "application/vnd.ms-excel",
    "application/octet-stream",
}


def compute_sha256(content: bytes) -> str:
    """Compute the lowercase SHA-256 hex digest of raw dataset bytes."""
    return hashlib.sha256(content).hexdigest()


def _normalize_row(raw: dict[str, Any], row_index: int) -> dict[str, Any]:
    """Validate and normalize a single dataset row dictionary."""
    prompt_val = raw.get("prompt")
    if not isinstance(prompt_val, str) or not prompt_val.strip():
        raise ValidationError(f"Row {row_index} is missing a non-empty 'prompt' field.")

    expected = raw.get("expected_answer")
    context = raw.get("context")
    category = raw.get("category")

    metadata = {k: v for k, v in raw.items() if k not in _STANDARD_FIELDS}
    return {
        "position": row_index,
        "prompt": prompt_val.strip(),
        "expected_answer": str(expected) if expected not in (None, "") else None,
        "context": str(context) if context not in (None, "") else None,
        "category": (
            str(category).strip() if isinstance(category, str) and category.strip() else None
        ),
        "metadata_json": metadata,
    }


def parse_dataset_bytes(content: bytes, fmt: DatasetFormat) -> list[dict[str, Any]]:
    """Parse raw CSV, JSON, or JSONL bytes into normalized dataset item dicts."""
    if not content or not content.strip():
        raise ValidationError("Uploaded dataset file is empty.")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("Dataset file must be valid UTF-8 encoded text.") from exc

    rows: list[dict[str, Any]] = []

    if fmt == DatasetFormat.CSV:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValidationError("CSV dataset must include a header row.")
        if "prompt" not in reader.fieldnames:
            raise ValidationError("CSV dataset header must include a 'prompt' column.")
        for idx, raw_row in enumerate(reader):
            rows.append(_normalize_row(dict(raw_row), idx))
    elif fmt == DatasetFormat.JSON:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid JSON dataset: {exc.msg}") from exc
        if not isinstance(parsed, list):
            raise ValidationError("JSON dataset must be a top-level array of objects.")
        for idx, raw_item in enumerate(parsed):
            if not isinstance(raw_item, dict):
                raise ValidationError(f"JSON item at index {idx} must be an object.")
            rows.append(_normalize_row(raw_item, idx))
    elif fmt == DatasetFormat.JSONL:
        line_idx = 0
        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw_item = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValidationError(f"Invalid JSON on line {line_no}: {exc.msg}") from exc
            if not isinstance(raw_item, dict):
                raise ValidationError(f"JSONL line {line_no} must be a JSON object.")
            rows.append(_normalize_row(raw_item, line_idx))
            line_idx += 1
    else:
        raise ValidationError(f"Unsupported dataset format: {fmt}")

    if not rows:
        raise ValidationError("Dataset contains no valid rows.")

    return rows


def _detect_format(filename: str | None) -> tuple[str, DatasetFormat]:
    """Validate upload filename extension and return (extension, DatasetFormat)."""
    if not filename:
        raise ValidationError("Uploaded file must have a valid filename.")
    ext = Path(filename).suffix.lower()
    fmt = _EXTENSION_FORMAT_MAP.get(ext)
    if fmt is None:
        allowed = ", ".join(sorted(_EXTENSION_FORMAT_MAP.keys()))
        raise ValidationError(f"Unsupported file extension '{ext}'. Allowed: {allowed}.")
    return ext, fmt


def _validate_mime_type(content_type: str | None) -> None:
    """Reject clearly non-text/non-data MIME types on dataset uploads."""
    if not content_type:
        return
    normalized = content_type.split(";")[0].strip().lower()
    if normalized in _ALLOWED_MIME_TYPES:
        return
    if any(normalized.startswith(prefix) for prefix in _ALLOWED_MIME_PREFIXES):
        return
    raise ValidationError(f"Unsupported MIME type '{normalized}' for dataset upload.")


class DatasetService:
    """Domain logic and persistence queries for evaluation datasets."""

    async def list_datasets(
        self,
        session: AsyncSession,
        limit: int = 20,
        offset: int = 0,
        search: str | None = None,
        tag: str | None = None,
    ) -> tuple[list[Dataset], int]:
        """Return paginated datasets and total matching count."""
        filters = []
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Dataset.name.ilike(pattern),
                    Dataset.description.ilike(pattern),
                )
            )
        if tag:
            tag_pattern = f'%"{tag.strip()}"%'
            filters.append(cast(Dataset.tags, String).ilike(tag_pattern))

        count_stmt = select(func.count(Dataset.id))
        items_stmt = (
            select(Dataset)
            .order_by(Dataset.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
            items_stmt = items_stmt.where(*filters)

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def get_dataset(self, session: AsyncSession, dataset_id: UUID) -> Dataset:
        """Fetch a single dataset by UUID or raise NotFoundError."""
        dataset = await session.get(Dataset, dataset_id)
        if dataset is None:
            raise NotFoundError(f"Dataset '{dataset_id}' not found.")
        return dataset

    async def list_dataset_items(
        self,
        session: AsyncSession,
        dataset_id: UUID,
        limit: int = 50,
        offset: int = 0,
        category: str | None = None,
    ) -> tuple[list[DatasetItem], int]:
        """Return paginated items belonging to a dataset."""
        await self.get_dataset(session, dataset_id)

        filters = [DatasetItem.dataset_id == dataset_id]
        if category:
            filters.append(DatasetItem.category == category.strip())

        count_stmt = select(func.count(DatasetItem.id)).where(*filters)
        items_stmt = (
            select(DatasetItem)
            .where(*filters)
            .order_by(DatasetItem.position.asc())
            .limit(limit)
            .offset(offset)
        )

        total = int((await session.scalar(count_stmt)) or 0)
        items = list((await session.scalars(items_stmt)).all())
        return items, total

    async def create_dataset_from_upload(
        self,
        session: AsyncSession,
        name: str,
        description: str | None,
        tags: list[str],
        upload_file: UploadFile,
    ) -> Dataset:
        """Validate, parse, hash, persist on disk, and store dataset + items atomically."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValidationError("Dataset name must not be empty.")

        ext, fmt = _detect_format(upload_file.filename)
        _validate_mime_type(upload_file.content_type)

        max_bytes = settings.max_upload_size_bytes
        content = await upload_file.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise PayloadTooLargeError(
                f"Uploaded file exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
            )

        parsed_rows = parse_dataset_bytes(content, fmt)
        content_hash = compute_sha256(content)

        upload_root = Path(settings.upload_dir).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        safe_filename = f"{uuid4().hex}{ext}"
        stored_path = (upload_root / safe_filename).resolve()
        if upload_root not in stored_path.parents:
            raise ValidationError("Invalid upload storage path.")

        stored_path.write_bytes(content)

        dataset = Dataset(
            name=cleaned_name,
            description=description.strip() if description else None,
            format=fmt,
            file_path=str(stored_path),
            file_size_bytes=len(content),
            row_count=len(parsed_rows),
            content_hash=content_hash,
            tags=tags,
            metadata_json={"original_extension": ext},
        )
        try:
            session.add(dataset)
            await session.flush()
            for row in parsed_rows:
                session.add(DatasetItem(dataset_id=dataset.id, **row))
            await session.commit()
            await session.refresh(dataset)
        except Exception:
            await session.rollback()
            if stored_path.exists():
                stored_path.unlink(missing_ok=True)
            raise

        return dataset

    async def delete_dataset(self, session: AsyncSession, dataset_id: UUID) -> None:
        """Delete a dataset record and clean up its stored file if present."""
        dataset = await self.get_dataset(session, dataset_id)
        stored_path = Path(dataset.file_path) if dataset.file_path else None

        await session.delete(dataset)
        await session.commit()

        if stored_path is not None and stored_path.exists():
            stored_path.unlink(missing_ok=True)


dataset_service = DatasetService()
