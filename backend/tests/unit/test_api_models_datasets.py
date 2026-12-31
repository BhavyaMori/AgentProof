"""API integration tests for /api/v1/health, /api/v1/models, and /api/v1/datasets."""

from collections.abc import AsyncGenerator
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import get_db
from app.main import create_app
from app.models import Base


@pytest_asyncio.fixture
async def api_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[AsyncClient, None]:
    """Yield an AsyncClient wired to an isolated in-memory SQLite DB and temp upload dir."""
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client

    await engine.dispose()


@pytest.mark.asyncio
async def test_health_and_readiness(api_client: AsyncClient) -> None:
    """Liveness and readiness endpoints return expected status payloads."""
    live = await api_client.get("/api/v1/health")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"
    assert live.json()["service"] == "agentproof-api"

    ready = await api_client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_models_crud_and_error_envelopes(api_client: AsyncClient) -> None:
    """Verify full Model Registry CRUD, pagination, 409 conflict, and 404 envelope."""
    payload = {
        "name": "llama-3.1-8b",
        "display_name": "Llama 3.1 8B",
        "provider": "huggingface",
        "model_identifier": "meta-llama/Llama-3.1-8B-Instruct",
        "api_key_env_var": "HF_TOKEN",
        "default_params": {"temperature": 0.2},
    }

    created = await api_client.post("/api/v1/models", json=payload)
    assert created.status_code == 201
    model_id = created.json()["id"]

    # Duplicate name -> 409 Conflict with standard error envelope
    dup = await api_client.post("/api/v1/models", json=payload)
    assert dup.status_code == 409
    assert dup.json()["error_code"] == "RESOURCE_CONFLICT"

    # List with pagination
    listed = await api_client.get("/api/v1/models?limit=10&offset=0&search=llama")
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert body["limit"] == 10
    assert body["offset"] == 0
    assert len(body["items"]) == 1

    # Patch update
    patched = await api_client.patch(
        f"/api/v1/models/{model_id}",
        json={"display_name": "Llama 3.1 8B Updated", "is_active": False},
    )
    assert patched.status_code == 200
    assert patched.json()["display_name"] == "Llama 3.1 8B Updated"
    assert patched.json()["is_active"] is False

    # Delete
    deleted = await api_client.delete(f"/api/v1/models/{model_id}")
    assert deleted.status_code == 204

    # Not found -> 404 with standard error envelope
    missing = await api_client.get(f"/api/v1/models/{uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "RESOURCE_NOT_FOUND"


@pytest.mark.asyncio
async def test_datasets_upload_pagination_and_validation(api_client: AsyncClient) -> None:
    """Verify CSV upload, item pagination, delete, 400 extension, and 413 size checks."""
    jsonl_content = (
        b'{"prompt": "Q1", "expected_answer": "A1", "category": "general"}\n'
        b'{"prompt": "Q2", "expected_answer": "A2", "category": "safety"}\n'
        b'{"prompt": "Q3", "expected_answer": "A3", "category": "general"}\n'
    )

    uploaded = await api_client.post(
        "/api/v1/datasets/upload",
        data={
            "name": "Smoke Eval Dataset",
            "description": "Three test prompts",
            "tags": "smoke, qa",
        },
        files={"file": ("smoke.jsonl", jsonl_content, "application/jsonl")},
    )
    assert uploaded.status_code == 201
    ds = uploaded.json()
    dataset_id = ds["id"]
    assert ds["row_count"] == 3
    assert ds["format"] == "jsonl"
    assert len(ds["content_hash"]) == 64

    # List datasets with tag filter
    listed = await api_client.get("/api/v1/datasets?tag=smoke")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    # Paginate items
    items_resp = await api_client.get(f"/api/v1/datasets/{dataset_id}/items?limit=2&offset=0")
    assert items_resp.status_code == 200
    items_body = items_resp.json()
    assert items_body["total"] == 3
    assert len(items_body["items"]) == 2

    # Category filter
    safety_items = await api_client.get(
        f"/api/v1/datasets/{dataset_id}/items?category=safety"
    )
    assert safety_items.status_code == 200
    assert safety_items.json()["total"] == 1

    # Reject invalid extension -> 400
    bad_ext = await api_client.post(
        "/api/v1/datasets/upload",
        data={"name": "Bad Ext"},
        files={"file": ("script.exe", b"binary", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["error_code"] == "VALIDATION_ERROR"

    # Reject oversized file (>1 MB in test fixture) -> 413
    oversized = b"x" * (1024 * 1024 + 10)
    too_large = await api_client.post(
        "/api/v1/datasets/upload",
        data={"name": "Huge File"},
        files={"file": ("huge.jsonl", oversized, "application/jsonl")},
    )
    assert too_large.status_code == 413
    assert too_large.json()["error_code"] == "FILE_TOO_LARGE"

    # Delete dataset and clean up file
    deleted = await api_client.delete(f"/api/v1/datasets/{dataset_id}")
    assert deleted.status_code == 204
    assert not Path(ds["file_path"]).exists()
