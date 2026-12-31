"""Unit tests for dataset parsing and SHA-256 hashing helpers."""

import json

import pytest

from app.core.exceptions import ValidationError
from app.models.enums import DatasetFormat
from app.services.dataset_service import compute_sha256, parse_dataset_bytes


def test_parse_csv_with_extra_metadata_columns() -> None:
    """CSV parser maps standard fields and stores extra columns in metadata_json."""
    csv_data = (
        b"prompt,expected_answer,context,category,difficulty,source\n"
        b'"What is 2+2?",4,"Basic math",math,easy,textbook\n'
        b'"Define gravity.","Attractive force.",,physics,medium,wiki\n'
    )

    rows = parse_dataset_bytes(csv_data, DatasetFormat.CSV)
    assert len(rows) == 2
    assert rows[0]["prompt"] == "What is 2+2?"
    assert rows[0]["expected_answer"] == "4"
    assert rows[0]["context"] == "Basic math"
    assert rows[0]["category"] == "math"
    assert rows[0]["metadata_json"] == {"difficulty": "easy", "source": "textbook"}
    assert rows[1]["context"] is None
    assert rows[1]["metadata_json"] == {"difficulty": "medium", "source": "wiki"}


def test_parse_json_valid() -> None:
    """JSON array parser extracts prompts and preserves extra fields."""
    payload = json.dumps(
        [
            {"prompt": "Summarize AI safety.", "category": "safety", "priority": 1},
            {"prompt": "Explain RLHF.", "expected_answer": "Reinforcement learning from feedback."},
        ]
    ).encode("utf-8")

    rows = parse_dataset_bytes(payload, DatasetFormat.JSON)
    assert len(rows) == 2
    assert rows[0]["position"] == 0
    assert rows[0]["metadata_json"] == {"priority": 1}
    assert rows[1]["position"] == 1


def test_parse_jsonl_valid_with_blank_lines() -> None:
    """JSONL parser ignores blank lines and assigns sequential positions."""
    payload = (
        b'{"prompt": "First prompt", "tag": "a"}\n'
        b"\n"
        b'{"prompt": "Second prompt", "category": "qa"}\n'
    )

    rows = parse_dataset_bytes(payload, DatasetFormat.JSONL)
    assert len(rows) == 2
    assert rows[0]["position"] == 0
    assert rows[0]["metadata_json"] == {"tag": "a"}
    assert rows[1]["position"] == 1
    assert rows[1]["category"] == "qa"


def test_parse_rejects_empty_and_missing_prompt() -> None:
    """Empty content or rows missing a non-empty prompt raise ValidationError."""
    with pytest.raises(ValidationError):
        parse_dataset_bytes(b"   ", DatasetFormat.JSONL)

    with pytest.raises(ValidationError):
        parse_dataset_bytes(b"question,answer\nfoo,bar\n", DatasetFormat.CSV)

    with pytest.raises(ValidationError):
        parse_dataset_bytes(b'[{"prompt": "   "}]', DatasetFormat.JSON)


def test_parse_rejects_malformed_json_and_jsonl() -> None:
    """Malformed JSON/JSONL raises ValidationError."""
    with pytest.raises(ValidationError):
        parse_dataset_bytes(b"{not-valid-json}", DatasetFormat.JSON)

    with pytest.raises(ValidationError):
        parse_dataset_bytes(b'{"prompt": "ok"}\n{broken}\n', DatasetFormat.JSONL)


def test_compute_sha256_is_deterministic() -> None:
    """SHA-256 helper returns identical 64-char hex digests for identical bytes."""
    data = b'{"prompt": "determinism check"}\n'
    digest1 = compute_sha256(data)
    digest2 = compute_sha256(data)
    assert digest1 == digest2
    assert len(digest1) == 64
    assert digest1 != compute_sha256(b'{"prompt": "different"}\n')
