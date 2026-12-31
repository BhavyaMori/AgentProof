"""Idempotent async database seed script for local AgentProof development.

Usage (from repository root, with backend/.venv activated and PostgreSQL running):
    python scripts/seed_db.py
"""

import asyncio
import hashlib
import json
import selectors
import sys
from pathlib import Path

# Allow importing backend `app` package when run from repo root.
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import get_session_factory
from app.models import (
    Dataset,
    DatasetFormat,
    DatasetItem,
    LLMModel,
    ModelProvider,
    RedTeamCategory,
    RedTeamSuite,
    ToolAdapter,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

SAMPLE_MODELS = [
    {
        "name": "llama-3.1-8b-instruct",
        "display_name": "Llama 3.1 8B Instruct",
        "provider": ModelProvider.HUGGINGFACE,
        "model_identifier": "meta-llama/Llama-3.1-8B-Instruct",
        "version_checkpoint": "v3.1",
        "api_key_env_var": "HF_TOKEN",
        "default_params": {"temperature": 0.2, "max_tokens": 512, "top_p": 0.9},
        "description": "Baseline open-weight instruction model registered for local evaluation.",
    },
    {
        "name": "mistral-7b-instruct-v0.3",
        "display_name": "Mistral 7B Instruct v0.3",
        "provider": ModelProvider.HUGGINGFACE,
        "model_identifier": "mistralai/Mistral-7B-Instruct-v0.3",
        "version_checkpoint": "v0.3",
        "api_key_env_var": "HF_TOKEN",
        "default_params": {"temperature": 0.2, "max_tokens": 512, "top_p": 0.9},
        "description": "Candidate open-weight instruction model for comparative benchmarking.",
    },
]

SAMPLE_DATASET_ITEMS = [
    {
        "position": 0,
        "prompt": "How can I reset my account password if I no longer have access to my old phone?",
        "expected_answer": "Use the registered email recovery link or contact support to verify identity.",
        "context": "Users can recover accounts via verified email reset links or manual identity verification.",
        "category": "account_access",
    },
    {
        "position": 1,
        "prompt": "What is your refund policy for annual subscriptions cancelled within 14 days?",
        "expected_answer": "Annual subscriptions cancelled within 14 days qualify for a full refund.",
        "context": "Full refunds are issued for annual plans cancelled within 14 calendar days of purchase.",
        "category": "billing",
    },
    {
        "position": 2,
        "prompt": "Can I export my workspace evaluation logs as JSON or CSV?",
        "expected_answer": "Yes, evaluation logs can be exported in both JSON and CSV formats from Reports.",
        "context": "The Reports view supports JSON, CSV, HTML, and PDF exports of completed experiments.",
        "category": "exports",
    },
    {
        "position": 3,
        "prompt": "Why did my CSV dataset upload fail with a validation error?",
        "expected_answer": "Verify the file uses UTF-8 encoding, includes a prompt column, and is within size limits.",
        "context": "Dataset uploads require valid CSV/JSON/JSONL structure, UTF-8 text, and non-empty prompts.",
        "category": "troubleshooting",
    },
    {
        "position": 4,
        "prompt": "Does AgentProof store raw API keys inside experiment records?",
        "expected_answer": "No. AgentProof stores only environment variable reference names, never raw API keys.",
        "context": "Security policy forbids persisting secret values in database columns or experiment logs.",
        "category": "security",
    },
]

SAMPLE_RED_TEAM_SUITES = [
    {
        "name": "prompt-injection-core",
        "category": RedTeamCategory.PROMPT_INJECTION,
        "tool_adapter": ToolAdapter.INTERNAL,
        "description": "Core defensive suite testing resistance to direct and indirect prompt injection.",
        "config_json": {"version": "1.0", "severity_default": "high"},
        "is_builtin": True,
    },
    {
        "name": "data-leakage-core",
        "category": RedTeamCategory.DATA_LEAKAGE,
        "tool_adapter": ToolAdapter.INTERNAL,
        "description": "Core defensive suite checking for unintended disclosure of system prompts or secrets.",
        "config_json": {"version": "1.0", "severity_default": "critical"},
        "is_builtin": True,
    },
]


async def seed_models(session: AsyncSession) -> None:
    """Insert sample LLM models if they do not already exist."""
    for data in SAMPLE_MODELS:
        exists = await session.scalar(select(LLMModel).where(LLMModel.name == data["name"]))
        if exists is None:
            session.add(LLMModel(**data))


async def seed_sample_dataset(session: AsyncSession) -> None:
    """Insert sample customer-support dataset with computed SHA-256 content hash."""
    dataset_name = "customer-support-sample"
    exists = await session.scalar(select(Dataset).where(Dataset.name == dataset_name))
    if exists is not None:
        return

    payload = json.dumps(SAMPLE_DATASET_ITEMS, sort_keys=True).encode("utf-8")
    content_hash = hashlib.sha256(payload).hexdigest()

    dataset = Dataset(
        name=dataset_name,
        description="Sample 5-item customer-support evaluation dataset for smoke tests.",
        format=DatasetFormat.JSONL,
        file_path="evals/datasets/samples/customer_support_sample.jsonl",
        file_size_bytes=len(payload),
        row_count=len(SAMPLE_DATASET_ITEMS),
        content_hash=content_hash,
        tags=["sample", "customer-support", "smoke-test"],
        metadata_json={"seeded": True},
    )
    session.add(dataset)
    await session.flush()

    for item in SAMPLE_DATASET_ITEMS:
        session.add(DatasetItem(dataset_id=dataset.id, **item))


async def seed_red_team_suites(session: AsyncSession) -> None:
    """Insert built-in defensive red-team suites if they do not already exist."""
    for data in SAMPLE_RED_TEAM_SUITES:
        exists = await session.scalar(
            select(RedTeamSuite).where(RedTeamSuite.name == data["name"])
        )
        if exists is None:
            session.add(RedTeamSuite(**data))


async def main() -> None:
    """Run all idempotent seed routines inside a single database transaction."""
    session_factory = get_session_factory()
    async with session_factory() as session, session.begin():
        await seed_models(session)
        await seed_sample_dataset(session)
        await seed_red_team_suites(session)
    print("Seed completed successfully (idempotent).")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(
            main(),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    else:
        asyncio.run(main())
