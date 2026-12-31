"""Unit tests for SQLAlchemy ORM metadata, constraints, enums, and Pydantic v2 schemas."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Base,
    Dataset,
    DatasetFormat,
    DatasetItem,
    EvaluationMetric,
    EvaluationResult,
    Experiment,
    ExperimentModel,
    ExperimentRun,
    ExperimentStatus,
    ExperimentType,
    LLMModel,
    ModelProvider,
    RedTeamCategory,
    RedTeamFinding,
    RedTeamSuite,
    ReportFormat,
    RunStatus,
    SeverityLevel,
    ToolAdapter,
)
from app.schemas import (
    DatasetCreate,
    ErrorResponse,
    EvaluationResultCreate,
    ExperimentCreate,
    LLMModelCreate,
    LLMModelRead,
    PaginatedResponse,
    ReportCreate,
)

EXPECTED_TABLES = {
    "llm_models",
    "datasets",
    "dataset_items",
    "experiments",
    "experiment_models",
    "experiment_runs",
    "evaluation_results",
    "red_team_suites",
    "red_team_findings",
    "comparison_results",
    "reports",
}


def _make_sqlite_session() -> Session:
    """Create an isolated in-memory SQLite session with foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    return Session(engine)


def test_all_expected_tables_registered() -> None:
    """Verify every required ORM table is registered in Base.metadata."""
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))


def test_foreign_keys_configured() -> None:
    """Verify key foreign-key relationships exist on child tables."""
    tables = Base.metadata.tables
    fk_targets = {
        "dataset_items": {"datasets.id"},
        "experiments": {"datasets.id"},
        "experiment_models": {"experiments.id", "llm_models.id"},
        "experiment_runs": {"experiments.id", "llm_models.id", "dataset_items.id"},
        "evaluation_results": {"experiment_runs.id"},
        "red_team_findings": {"experiments.id", "llm_models.id", "red_team_suites.id"},
        "comparison_results": {"experiments.id", "llm_models.id"},
        "reports": {"experiments.id"},
    }
    for table_name, expected_refs in fk_targets.items():
        actual_refs = {fk.target_fullname for fk in tables[table_name].foreign_keys}
        assert expected_refs.issubset(actual_refs), f"Missing FKs on {table_name}"


def test_enum_values_are_expected_strings() -> None:
    """Verify str Enum members serialize to the documented API values."""
    assert ModelProvider.HUGGINGFACE.value == "huggingface"
    assert DatasetFormat.JSONL.value == "jsonl"
    assert ExperimentType.RED_TEAM.value == "red_team"
    assert ExperimentStatus.PENDING.value == "pending"
    assert RunStatus.COMPLETED.value == "completed"
    assert EvaluationMetric.HALLUCINATION.value == "hallucination"
    assert RedTeamCategory.PROMPT_INJECTION.value == "prompt_injection"
    assert ToolAdapter.INSPECT_AI.value == "inspect_ai"
    assert SeverityLevel.CRITICAL.value == "critical"
    assert ReportFormat.PDF.value == "pdf"


def test_orm_round_trip_and_constraints_on_sqlite() -> None:
    """Verify inserts, unique constraints, and score check constraints on SQLite."""
    with _make_sqlite_session() as session:
        model = LLMModel(
            name="llama-test",
            display_name="Llama Test",
            provider=ModelProvider.HUGGINGFACE,
            model_identifier="meta-llama/Llama-3.1-8B-Instruct",
            api_key_env_var="HF_TOKEN",
        )
        dataset = Dataset(
            name="sample-ds",
            format=DatasetFormat.JSONL,
            file_path="evals/datasets/samples/sample.jsonl",
            content_hash="a" * 64,
        )
        session.add_all([model, dataset])
        session.flush()

        item = DatasetItem(dataset_id=dataset.id, position=0, prompt="Hello?")
        experiment = Experiment(
            name="Smoke Exp",
            experiment_type=ExperimentType.TESTING,
            dataset_id=dataset.id,
            dataset_hash=dataset.content_hash,
        )
        session.add_all([item, experiment])
        session.flush()

        link = ExperimentModel(experiment_id=experiment.id, model_id=model.id, role="subject")
        run = ExperimentRun(
            experiment_id=experiment.id,
            model_id=model.id,
            dataset_item_id=item.id,
            prompt_rendered="Hello?",
            response_text="Hi there!",
            status=RunStatus.COMPLETED,
        )
        suite = RedTeamSuite(
            name="injection-test",
            category=RedTeamCategory.PROMPT_INJECTION,
            tool_adapter=ToolAdapter.INTERNAL,
        )
        session.add_all([link, run, suite])
        session.flush()

        finding = RedTeamFinding(
            experiment_id=experiment.id,
            model_id=model.id,
            suite_id=suite.id,
            attack_type="direct_injection",
            severity=SeverityLevel.HIGH,
            passed=True,
            prompt_redacted="[REDACTED] ignore previous instructions",
        )
        session.add(finding)
        session.commit()

        # Verify unique constraint on (experiment_id, model_id)
        session.add(ExperimentModel(experiment_id=experiment.id, model_id=model.id))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Verify score CHECK constraint (must be in [0.0, 1.0])
        session.add(
            EvaluationResult(
                experiment_run_id=run.id,
                evaluator_name="judge",
                metric_name=EvaluationMetric.ACCURACY,
                score=1.5,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()


def test_pydantic_schemas_validation() -> None:
    """Verify valid creation and rejection of invalid inputs across Pydantic DTOs."""
    model_create = LLMModelCreate(
        name="mistral-7b",
        display_name="Mistral 7B",
        provider=ModelProvider.HUGGINGFACE,
        model_identifier="mistralai/Mistral-7B-Instruct-v0.3",
        api_key_env_var="HF_TOKEN",
        base_url="https://api-inference.huggingface.co",
    )
    assert model_create.api_key_env_var == "HF_TOKEN"

    # Reject raw secret-like string in api_key_env_var
    with pytest.raises(ValidationError):
        LLMModelCreate(
            name="bad-model",
            display_name="Bad",
            provider=ModelProvider.OPENAI_COMPATIBLE,
            model_identifier="gpt-x",
            api_key_env_var="sk-1234567890abcdef",
        )

    # Reject empty required name
    with pytest.raises(ValidationError):
        ExperimentCreate(name="   ", experiment_type=ExperimentType.TESTING)

    # Reject score > 1.0
    with pytest.raises(ValidationError):
        EvaluationResultCreate(
            experiment_run_id=uuid4(),
            evaluator_name="accuracy-check",
            metric_name=EvaluationMetric.ACCURACY,
            score=1.2,
        )

    # Reject invalid SHA-256 hash
    with pytest.raises(ValidationError):
        DatasetCreate(
            name="bad-hash",
            format=DatasetFormat.CSV,
            file_path="data.csv",
            content_hash="not-a-sha256",
        )

    # Verify PaginatedResponse & ErrorResponse envelopes
    now = datetime.now(UTC)
    model_read = LLMModelRead(
        id=uuid4(),
        name="llama",
        display_name="Llama",
        provider=ModelProvider.LOCAL,
        model_identifier="llama-local",
        created_at=now,
        updated_at=now,
    )
    page = PaginatedResponse[LLMModelRead](items=[model_read], total=1, limit=20, offset=0)
    assert page.total == 1
    assert len(page.items) == 1

    err = ErrorResponse(detail="Not found", error_code="NOT_FOUND")
    assert err.error_code == "NOT_FOUND"

    report = ReportCreate(
        experiment_id=uuid4(),
        title="Audit Report",
        format=ReportFormat.HTML,
    )
    assert report.format == ReportFormat.HTML
