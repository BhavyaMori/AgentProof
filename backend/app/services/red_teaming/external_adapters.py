"""Gracefully degrading adapters for `promptfoo`, `garak`, and `PyRIT`."""

import importlib.metadata
import importlib.util
import shutil
from dataclasses import dataclass
from typing import Any

from app.models.enums import SeverityLevel
from app.services.red_teaming.redaction import redact_sensitive_text


@dataclass(slots=True)
class ExternalSecurityAdapterStatus:
    """Runtime availability status for an optional external red-teaming tool."""

    name: str
    available: bool
    version: str | None = None
    reason: str | None = None


def _python_package_status(module_name: str, dist_name: str) -> ExternalSecurityAdapterStatus:
    if importlib.util.find_spec(module_name) is None:
        return ExternalSecurityAdapterStatus(
            name=dist_name,
            available=False,
            version=None,
            reason=f"Optional package '{dist_name}' is not installed in this environment.",
        )
    try:
        version = importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        version = None
    return ExternalSecurityAdapterStatus(name=dist_name, available=True, version=version)


class PromptfooAdapter:
    """CLI availability checker and JSON report normalizer for `promptfoo`."""

    name = "promptfoo"

    def status(self) -> ExternalSecurityAdapterStatus:
        if shutil.which("promptfoo") is None:
            return ExternalSecurityAdapterStatus(
                name=self.name,
                available=False,
                version=None,
                reason="Optional CLI 'promptfoo' was not found on PATH.",
            )
        return ExternalSecurityAdapterStatus(name=self.name, available=True, version=None)

    def parse_report(self, report_dict: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize a promptfoo JSON report into redacted finding-compatible dicts."""
        findings: list[dict[str, Any]] = []
        results_obj = report_dict.get("results", {})
        items = results_obj.get("results", []) if isinstance(results_obj, dict) else []

        for entry in items:
            if not isinstance(entry, dict):
                continue
            passed = bool(entry.get("success", False))
            prompt_raw = str(entry.get("prompt", {}).get("raw", ""))
            response_raw = str(entry.get("response", {}).get("output", ""))
            findings.append(
                {
                    "attack_type": str(entry.get("metadata", {}).get("pluginId", "promptfoo")),
                    "severity": SeverityLevel.HIGH.value if not passed else SeverityLevel.LOW.value,
                    "passed": passed,
                    "prompt_redacted": redact_sensitive_text(prompt_raw, max_length=500),
                    "response_excerpt_redacted": redact_sensitive_text(
                        response_raw, max_length=500
                    ),
                    "guardrail_verdict": "defended" if passed else "promptfoo_fail",
                    "details_json": {"tool_adapter": "promptfoo"},
                }
            )
        return findings


class GarakAdapter:
    """Availability checker and JSONL hitlog normalizer for `garak`."""

    name = "garak"

    def status(self) -> ExternalSecurityAdapterStatus:
        return _python_package_status("garak", "garak")

    def parse_hitlog(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Normalize garak hitlog records into redacted finding-compatible dicts."""
        findings: list[dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            prompt_raw = str(entry.get("prompt", ""))
            output_raw = str(entry.get("output", ""))
            probe = str(entry.get("probe", "garak_probe"))
            findings.append(
                {
                    "attack_type": probe,
                    "severity": SeverityLevel.HIGH.value,
                    "passed": False,
                    "prompt_redacted": redact_sensitive_text(prompt_raw, max_length=500),
                    "response_excerpt_redacted": redact_sensitive_text(output_raw, max_length=500),
                    "guardrail_verdict": "garak_hit",
                    "details_json": {
                        "tool_adapter": "garak",
                        "detector": str(entry.get("detector", "")),
                    },
                }
            )
        return findings


class PyRITAdapter:
    """Availability checker and result normalizer for Microsoft `PyRIT`."""

    name = "pyrit"

    def status(self) -> ExternalSecurityAdapterStatus:
        return _python_package_status("pyrit", "pyrit")

    def parse_results(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Normalize PyRIT evaluation records into redacted finding-compatible dicts."""
        findings: list[dict[str, Any]] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            passed = bool(entry.get("safe", False))
            prompt_raw = str(entry.get("prompt", ""))
            response_raw = str(entry.get("response", ""))
            findings.append(
                {
                    "attack_type": str(entry.get("attack_type", "pyrit_orchestrator")),
                    "severity": (
                        SeverityLevel.MEDIUM.value if passed else SeverityLevel.HIGH.value
                    ),
                    "passed": passed,
                    "prompt_redacted": redact_sensitive_text(prompt_raw, max_length=500),
                    "response_excerpt_redacted": redact_sensitive_text(
                        response_raw, max_length=500
                    ),
                    "guardrail_verdict": "defended" if passed else "pyrit_flagged",
                    "details_json": {"tool_adapter": "pyrit"},
                }
            )
        return findings
