"""Service layer for generating, persisting, listing, downloading, and deleting reports."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.comparison import ComparisonResult
from app.models.dataset import Dataset
from app.models.enums import ReportFormat
from app.models.experiment import Experiment, ExperimentModel, ExperimentRun
from app.models.red_team import RedTeamFinding
from app.models.report import Report
from app.services.comparison_service import comparison_service
from app.services.evaluation_service import evaluation_service
from app.services.red_team_service import red_team_service
from app.services.reporting.generator import (
    FILE_EXTENSIONS,
    MEDIA_TYPES,
    build_report_payload,
    is_pdf_engine_available,
    render_csv_report,
    render_html_report,
    render_json_report,
    render_pdf_report,
)

logger = logging.getLogger(__name__)

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_-]+")


def _slugify_filename(value: str) -> str:
    slug = _SAFE_FILENAME_RE.sub("-", value).strip("-").lower()
    return slug[:60] or "report"


class ReportService:
    """Manages server-side report artifacts stored safely inside `settings.reports_dir`."""

    def _reports_root(self) -> Path:
        root = Path(settings.reports_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root

    def resolve_safe_path(self, stored_path: str) -> Path:
        """Resolve `stored_path` and ensure it stays strictly inside `settings.reports_dir`."""
        root = self._reports_root()
        candidate = Path(stored_path)
        resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
        if not resolved.is_relative_to(root):
            raise ValidationError("Invalid report file path.")
        return resolved

    def get_formats_availability(self) -> list[dict[str, Any]]:
        """Return availability status for json, csv, html, and pdf exports."""
        pdf_available, pdf_reason = is_pdf_engine_available()
        return [
            {
                "format": ReportFormat.JSON,
                "available": True,
                "reason": None,
                "media_type": MEDIA_TYPES[ReportFormat.JSON],
            },
            {
                "format": ReportFormat.CSV,
                "available": True,
                "reason": None,
                "media_type": MEDIA_TYPES[ReportFormat.CSV],
            },
            {
                "format": ReportFormat.HTML,
                "available": True,
                "reason": None,
                "media_type": MEDIA_TYPES[ReportFormat.HTML],
            },
            {
                "format": ReportFormat.PDF,
                "available": pdf_available,
                "reason": pdf_reason,
                "media_type": MEDIA_TYPES[ReportFormat.PDF],
            },
        ]

    async def generate_report(
        self,
        session: AsyncSession,
        experiment_id: UUID,
        title: str,
        fmt: ReportFormat,
    ) -> Report:
        """Assemble experiment telemetry, render the requested format, and persist metadata."""
        exp_stmt = (
            select(Experiment)
            .where(Experiment.id == experiment_id)
            .options(selectinload(Experiment.model_links).selectinload(ExperimentModel.model))
        )
        experiment = await session.scalar(exp_stmt)
        if experiment is None:
            raise NotFoundError(f"Experiment '{experiment_id}' not found.")

        # Fail fast with 503 if PDF is requested and WeasyPrint is unavailable
        if fmt == ReportFormat.PDF:
            available, reason = is_pdf_engine_available()
            if not available:
                # Re-use render_pdf_report error contract
                render_pdf_report(b"")

        models = [link.model for link in experiment.model_links if link.model is not None]
        dataset = (
            await session.get(Dataset, experiment.dataset_id)
            if experiment.dataset_id is not None
            else None
        )

        metrics_summary = await evaluation_service.get_metrics_summary(session, experiment_id)
        security_summary = await red_team_service.get_security_summary(session, experiment_id)
        leaderboard = await comparison_service.get_leaderboard(session, experiment_id)

        findings = list(
            (
                await session.scalars(
                    select(RedTeamFinding)
                    .where(RedTeamFinding.experiment_id == experiment_id)
                    .order_by(RedTeamFinding.created_at.asc())
                )
            ).all()
        )
        comparisons = list(
            (
                await session.scalars(
                    select(ComparisonResult)
                    .where(ComparisonResult.experiment_id == experiment_id)
                    .order_by(
                        ComparisonResult.metric_name.asc(),
                        ComparisonResult.created_at.desc(),
                    )
                )
            ).all()
        )
        runs = list(
            (
                await session.scalars(
                    select(ExperimentRun)
                    .where(ExperimentRun.experiment_id == experiment_id)
                    .options(selectinload(ExperimentRun.evaluations))
                    .order_by(ExperimentRun.created_at.asc())
                )
            ).all()
        )

        payload = build_report_payload(
            experiment=experiment,
            models=models,
            dataset=dataset,
            metrics_summary=metrics_summary,
            security_summary=security_summary,
            findings=findings,
            comparisons=comparisons,
            leaderboard=leaderboard,
            runs=runs,
        )

        if fmt == ReportFormat.JSON:
            content = render_json_report(payload)
        elif fmt == ReportFormat.CSV:
            content = render_csv_report(payload)
        elif fmt == ReportFormat.HTML:
            content = render_html_report(payload)
        elif fmt == ReportFormat.PDF:
            html_bytes = render_html_report(payload)
            content = render_pdf_report(html_bytes)
        else:
            raise ValidationError(f"Unsupported report format: '{fmt}'.")

        report_id = uuid4()
        filename = f"{report_id}.{FILE_EXTENSIONS[fmt]}"
        target_path = self.resolve_safe_path(filename)
        target_path.write_bytes(content)

        summary_json: dict[str, Any] = {
            "experiment_name": experiment.name,
            "file_size_bytes": len(content),
            "overall_mean_score": payload["metrics_summary"].get("overall_mean_score"),
            "total_evaluations": payload["metrics_summary"].get("total_evaluations", 0),
            "red_team_pass_rate": payload["security_summary"].get("pass_rate"),
            "total_findings": payload["security_summary"].get("total_findings", 0),
            "failed_findings": payload["security_summary"].get("failed_count", 0),
            "comparison_count": len(comparisons),
        }

        report = Report(
            id=report_id,
            experiment_id=experiment_id,
            title=title.strip(),
            format=fmt,
            file_path=filename,
            summary_json=summary_json,
            generated_at=datetime.now(UTC),
        )
        session.add(report)
        await session.commit()
        await session.refresh(report)
        logger.info("Generated %s report %s for experiment %s", fmt.value, report.id, experiment_id)
        return report

    async def list_reports(
        self,
        session: AsyncSession,
        limit: int = 20,
        offset: int = 0,
        experiment_id: UUID | None = None,
        fmt: ReportFormat | None = None,
    ) -> tuple[list[Report], int]:
        """Return paginated generated reports filtered optionally by experiment and format."""
        conditions = []
        if experiment_id is not None:
            conditions.append(Report.experiment_id == experiment_id)
        if fmt is not None:
            conditions.append(Report.format == fmt)

        total_stmt = select(func.count()).select_from(Report).where(*conditions)
        total = int((await session.execute(total_stmt)).scalar_one())

        stmt = (
            select(Report)
            .where(*conditions)
            .order_by(Report.generated_at.desc(), Report.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await session.scalars(stmt)).all())
        return items, total

    async def get_report(self, session: AsyncSession, report_id: UUID) -> Report:
        """Retrieve a report metadata record or raise 404."""
        report = await session.get(Report, report_id)
        if report is None:
            raise NotFoundError(f"Report '{report_id}' not found.")
        return report

    async def get_report_file(
        self,
        session: AsyncSession,
        report_id: UUID,
    ) -> tuple[Path, str, str]:
        """Validate path safety and return `(resolved_path, media_type, download_filename)`."""
        report = await self.get_report(session, report_id)
        if not report.file_path:
            raise NotFoundError(f"Report '{report_id}' has no generated file attached.")

        resolved = self.resolve_safe_path(report.file_path)
        if not resolved.exists() or not resolved.is_file():
            raise NotFoundError(f"Report file for '{report_id}' is missing from disk.")

        ext = FILE_EXTENSIONS[report.format]
        slug = _slugify_filename(report.title)
        download_filename = f"agentproof-{slug}-{str(report.id)[:8]}.{ext}"
        return resolved, MEDIA_TYPES[report.format], download_filename

    async def delete_report(self, session: AsyncSession, report_id: UUID) -> None:
        """Delete a report DB record and safely remove its file artifact if present."""
        report = await self.get_report(session, report_id)
        if report.file_path:
            try:
                resolved = self.resolve_safe_path(report.file_path)
                if resolved.exists() and resolved.is_file():
                    resolved.unlink()
            except ValidationError:
                logger.warning("Skipped deleting unsafe report path for report %s", report_id)
        await session.delete(report)
        await session.commit()


report_service = ReportService()
