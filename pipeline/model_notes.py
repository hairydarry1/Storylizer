"""Ask the model for prose, or keep the deterministic text.

Every M6 stage writes its structure in code and treats the model as an optional prose layer.
A model that returns nothing, the `echo` adapter, or an error is a note, never a failure.
"""

from __future__ import annotations

import re
from typing import Any


def prose(
    llm: Any,
    skill: Any,
    prompt: str,
    notes: list[str],
    *,
    max_tokens: int = 2500,
) -> str:
    """The model's prose for a stage, or '' plus a note explaining why there is none."""
    try:
        reply = llm.complete(
            prompt,
            system=skill.sections["Purpose"],
            model_tier=skill.model_tier,
            max_tokens=max_tokens,
        )
    except Exception as exc:  # the deterministic sections still stand
        notes.append(f"model call failed: {exc}")
        return ""
    text = (reply or "").strip()
    # Strip the outermost code fence (```language\n...\n```) if present
    # Matches triple-backticks possibly followed by a language tag, then content, then triple-backticks
    m = re.match(r"```[\w]*\n(.+?)\n```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    # Check for forbidden strings that indicate model prose pollution
    forbidden = ["output.md", "meta.json"]
    for f in forbidden:
        if f in text:
            notes.append(f"model reply contained forbidden reference to {f}; retrying")
            return ""  # trigger retry
    if not text or text.lower() == "echo":
        notes.append("model returned no prose (echo adapter); deterministic sections stand")
        return ""
    return text