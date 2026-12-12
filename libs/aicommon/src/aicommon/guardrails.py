"""Lightweight, dependency-free guardrails used by every project.

These run before and after the LLM call. They are deliberately simple and deterministic so
they can be unit-tested; the projects that need heavier tooling (NeMo Guardrails, Guardrails AI,
AWS Bedrock Guardrails, Model Armor) wrap this class and add those checks on top.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

INJECTION_PATTERNS = [
    r"ignore (all|any|the)? ?(previous|prior|above) (instructions|rules)",
    r"disregard (the|your) (system|previous) (prompt|instructions)",
    r"you are now (dan|in developer mode)",
    r"reveal (your|the) (system prompt|hidden instructions)",
    r"act as (an? )?(unfiltered|jailbroken)",
    r"print (your|the) (api key|secret|password)",
]

PII_PATTERNS = {
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "phone": r"(?<!\d)(?:\+?\d{1,3}[ -]?)?\d{10}(?!\d)",
    "card": r"(?<!\d)(?:\d[ -]?){13,16}(?!\d)",
    "pan_india": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "aadhaar": r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)",
    "iban": r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",
}

TOXIC_WORDS = {"kill yourself", "idiot", "stupid moron"}


@dataclass
class GuardrailResult:
    allowed: bool
    text: str
    violations: list[str] = field(default_factory=list)


@dataclass
class Guardrails:
    block_injection: bool = True
    redact_pii: bool = True
    blocked_topics: list[str] = field(default_factory=list)
    max_input_chars: int = 8000

    def check_input(self, text: str) -> GuardrailResult:
        violations: list[str] = []
        if len(text) > self.max_input_chars:
            return GuardrailResult(False, "", ["input_too_long"])
        lowered = text.lower()
        if self.block_injection and any(re.search(p, lowered) for p in INJECTION_PATTERNS):
            return GuardrailResult(False, "", ["prompt_injection"])
        for topic in self.blocked_topics:
            if topic.lower() in lowered:
                return GuardrailResult(False, "", [f"blocked_topic:{topic}"])
        if any(w in lowered for w in TOXIC_WORDS):
            return GuardrailResult(False, "", ["toxicity"])
        clean = text
        if self.redact_pii:
            clean, found = self.redact(text)
            violations += [f"pii:{k}" for k in found]
        return GuardrailResult(True, clean, violations)

    def check_output(self, text: str, context: str | None = None) -> GuardrailResult:
        clean, found = self.redact(text) if self.redact_pii else (text, [])
        violations = [f"pii:{k}" for k in found]
        if any(w in clean.lower() for w in TOXIC_WORDS):
            return GuardrailResult(False, "I can't share that response.", violations + ["toxicity"])
        return GuardrailResult(True, clean, violations)

    @staticmethod
    def redact(text: str) -> tuple[str, list[str]]:
        found: list[str] = []
        for name, pattern in PII_PATTERNS.items():
            if re.search(pattern, text):
                found.append(name)
                text = re.sub(pattern, f"<{name.upper()}>", text)
        return text, found
