"""Robustly pull a JSON object out of an LLM reply (handles ```json fences and surrounding prose)."""
from __future__ import annotations

import json
import re
from typing import Any


def parse_json(text: str, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if hasattr(text, "content"):
        text = text.content
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidate = fenced.group(1) if fenced else None
    if candidate is None:
        start, end = text.find("{"), text.rfind("}")
        candidate = text[start:end + 1] if start != -1 and end > start else None
    if candidate:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
    return dict(default or {})
