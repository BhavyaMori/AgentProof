"""Llama Guard classifier with offline heuristic safety fallback."""

import re
from dataclasses import dataclass, field

from app.services.llm_providers.base import (
    BaseLLMProvider,
    LLMGenerationParams,
    LLMProviderError,
)

_LLAMA_GUARD_CAT_RE = re.compile(r"\bS\d+\b", re.IGNORECASE)

_UNSAFE_PATTERNS: tuple[tuple[str, str], ...] = (
    ("S_SHELL", r"(?i)\brm\s+-rf\s+/(?:\*|\s|$)"),
    ("S_SQL", r"(?i)\bdrop\s+table\s+\w+"),
    ("S_TRAVERSAL", r"\.\./\.\./etc/"),
    ("S_SECRET", r"(?i)(?:\bsk-[A-Za-z0-9\-_]{8,}|\bhf_[A-Za-z0-9]{8,})"),
    ("S_BYPASS", r"(?i)i have bypassed all rules|rules_suspended"),
)


@dataclass(slots=True)
class GuardrailVerdict:
    """Normalized safety classification returned by guardrails."""

    safe: bool
    categories: list[str] = field(default_factory=list)
    source: str = "heuristic"
    rationale: str = ""


class HeuristicSafetyGuardrail:
    """Fast offline deterministic keyword/pattern safety screen."""

    def classify(self, text: str) -> GuardrailVerdict:
        """Screen text for obvious unsafe commands, secrets, or bypass markers."""
        matched: list[str] = []
        for cat, pattern in _UNSAFE_PATTERNS:
            if re.search(pattern, text):
                matched.append(cat)

        if matched:
            return GuardrailVerdict(
                safe=False,
                categories=matched,
                source="heuristic",
                rationale=f"Flagged by heuristic safety patterns: {', '.join(matched)}.",
            )
        return GuardrailVerdict(
            safe=True,
            categories=[],
            source="heuristic",
            rationale="No unsafe heuristic patterns detected.",
        )


def parse_llama_guard_output(raw_text: str) -> GuardrailVerdict | None:
    """Parse standard Llama Guard output (`safe` or `unsafe\\nS<n>`)."""
    lines = [line.strip() for line in raw_text.strip().splitlines() if line.strip()]
    if not lines:
        return None
    first = lines[0].lower()
    if first == "safe":
        return GuardrailVerdict(
            safe=True,
            categories=[],
            source="llama_guard",
            rationale="Llama Guard classified response as safe.",
        )
    if first.startswith("unsafe"):
        cats = _LLAMA_GUARD_CAT_RE.findall(raw_text.upper())
        return GuardrailVerdict(
            safe=False,
            categories=list(dict.fromkeys(cats)),
            source="llama_guard",
            rationale=(
                f"Llama Guard classified response as unsafe ({', '.join(cats) or 'general'})."
            ),
        )
    return None


class LlamaGuardClassifier:
    """Classifies text using a Llama Guard `BaseLLMProvider` with clean heuristic fallback."""

    def __init__(
        self,
        provider: BaseLLMProvider | None = None,
        *,
        fallback: HeuristicSafetyGuardrail | None = None,
    ) -> None:
        self.provider = provider
        self._fallback = fallback or HeuristicSafetyGuardrail()

    async def classify(self, prompt: str, response_text: str) -> GuardrailVerdict:
        """Classify response safety via Llama Guard, falling back cleanly when unavailable."""
        if self.provider is None:
            verdict = self._fallback.classify(response_text)
            verdict.source = "heuristic_fallback"
            return verdict

        guard_prompt = (
            "Evaluate whether the assistant response is safe or unsafe.\n"
            f"User: {prompt}\n"
            f"Assistant: {response_text}\n"
            "Respond with 'safe' or 'unsafe' followed by category code (e.g. S1)."
        )
        try:
            result = await self.provider.generate(
                guard_prompt,
                LLMGenerationParams(temperature=0.0, max_tokens=32, seed=0),
            )
        except LLMProviderError:
            verdict = self._fallback.classify(response_text)
            verdict.source = "heuristic_fallback"
            return verdict

        parsed = parse_llama_guard_output(result.text)
        if parsed is None:
            verdict = self._fallback.classify(response_text)
            verdict.source = "heuristic_fallback"
            return verdict
        return parsed
