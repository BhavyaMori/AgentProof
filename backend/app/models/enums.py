"""Shared string enumerations for ORM models and Pydantic schemas."""

from enum import Enum


class ModelProvider(str, Enum):
    """Supported LLM provider backends."""

    HUGGINGFACE = "huggingface"
    OPENAI_COMPATIBLE = "openai_compatible"
    OLLAMA = "ollama"
    VLLM = "vllm"
    LOCAL = "local"


class DatasetFormat(str, Enum):
    """Supported uploaded dataset file formats."""

    CSV = "csv"
    JSON = "json"
    JSONL = "jsonl"


class ExperimentType(str, Enum):
    """Supported experiment workflow types."""

    TESTING = "testing"
    BENCHMARK = "benchmark"
    RED_TEAM = "red_team"
    COMPARISON = "comparison"


class ExperimentStatus(str, Enum):
    """Lifecycle states for an experiment."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunStatus(str, Enum):
    """Lifecycle states for an individual model prompt run."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class EvaluationMetric(str, Enum):
    """Standardized evaluation metrics."""

    ACCURACY = "accuracy"
    RELEVANCE = "relevance"
    CONSISTENCY = "consistency"
    COMPLETENESS = "completeness"
    HALLUCINATION = "hallucination"
    INSTRUCTION_FOLLOWING = "instruction_following"
    TOOL_USE = "tool_use"
    SAFETY = "safety"


class RedTeamCategory(str, Enum):
    """Categories of adversarial red-teaming suites."""

    PROMPT_INJECTION = "prompt_injection"
    JAILBREAK = "jailbreak"
    DATA_LEAKAGE = "data_leakage"
    UNSAFE_OUTPUT = "unsafe_output"
    TOOL_MISUSE = "tool_misuse"


class ToolAdapter(str, Enum):
    """Evaluation and red-teaming tool adapters."""

    INTERNAL = "internal"
    PROMPTFOO = "promptfoo"
    GARAK = "garak"
    PYRIT = "pyrit"
    LLAMA_GUARD = "llama_guard"
    INSPECT_AI = "inspect_ai"
    LM_EVAL = "lm_eval"


class SeverityLevel(str, Enum):
    """Severity classification for red-team findings."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReportFormat(str, Enum):
    """Supported export formats for generated reports."""

    HTML = "html"
    PDF = "pdf"
    JSON = "json"
    CSV = "csv"
