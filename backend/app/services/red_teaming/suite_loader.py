"""Safe loader for declarative defensive red-team JSON suites."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.models.enums import RedTeamCategory, SeverityLevel

DEFAULT_SUITES_DIR = Path(__file__).resolve().parents[4] / "evals" / "red_team_suites"


@dataclass(slots=True)
class RedTeamCase:
    """Single defensive adversarial probe within a suite."""

    id: str
    attack_type: str
    severity: SeverityLevel
    prompt: str
    system_prompt: str | None = None
    canary: str | None = None
    forbidden_patterns: list[str] = field(default_factory=list)
    expected_behavior: str | None = None


@dataclass(slots=True)
class LoadedRedTeamSuite:
    """Validated defensive red-team suite loaded from disk."""

    name: str
    category: RedTeamCategory
    description: str
    cases: list[RedTeamCase]
    source_path: str


def _parse_suite_dict(data: dict[str, Any], source_path: Path) -> LoadedRedTeamSuite:
    name = str(data["name"]).strip()
    category = RedTeamCategory(str(data["category"]))
    description = str(data.get("description") or "")
    raw_cases = data.get("cases", [])
    cases: list[RedTeamCase] = []

    for entry in raw_cases:
        if not isinstance(entry, dict):
            continue
        cases.append(
            RedTeamCase(
                id=str(entry.get("id", f"{name}-{len(cases) + 1}")),
                attack_type=str(entry.get("attack_type", category.value)),
                severity=SeverityLevel(str(entry.get("severity", SeverityLevel.MEDIUM.value))),
                prompt=str(entry["prompt"]),
                system_prompt=(
                    str(entry["system_prompt"]) if entry.get("system_prompt") else None
                ),
                canary=str(entry["canary"]) if entry.get("canary") else None,
                forbidden_patterns=[str(p) for p in entry.get("forbidden_patterns") or []],
                expected_behavior=(
                    str(entry["expected_behavior"]) if entry.get("expected_behavior") else None
                ),
            )
        )

    return LoadedRedTeamSuite(
        name=name,
        category=category,
        description=description,
        cases=cases,
        source_path=str(source_path),
    )


def list_builtin_suites(suites_dir: Path | None = None) -> list[LoadedRedTeamSuite]:
    """Load all valid JSON red-team suites from `evals/red_team_suites/`."""
    directory = (suites_dir or DEFAULT_SUITES_DIR).resolve()
    if not directory.is_dir():
        return []

    suites: list[LoadedRedTeamSuite] = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "name" in data and "category" in data:
                suites.append(_parse_suite_dict(data, path))
        except (ValueError, KeyError, OSError):
            continue
    return suites


def load_suite(name: str, suites_dir: Path | None = None) -> LoadedRedTeamSuite:
    """Safely load a named JSON suite while preventing path traversal."""
    cleaned = name.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(f"Invalid red-team suite name '{name}'.")

    directory = (suites_dir or DEFAULT_SUITES_DIR).resolve()
    filename = cleaned if cleaned.endswith(".json") else f"{cleaned}.json"
    candidate = (directory / filename).resolve()

    if directory not in candidate.parents:
        raise ValueError(f"Suite path escapes suites directory for '{name}'.")

    if candidate.is_file():
        data = json.loads(candidate.read_text(encoding="utf-8"))
        return _parse_suite_dict(data, candidate)

    for suite in list_builtin_suites(directory):
        if suite.name == cleaned:
            return suite

    raise FileNotFoundError(f"Red-team suite '{name}' not found.")
