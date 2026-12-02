"""M7: model output purification.

Tests that model_notes.prose strips code fences, rejects forbidden strings
(output.md, meta.json), and triggers a retry when detected.
"""

from __future__ import annotations

import pytest

from pipeline.model_notes import prose


class FakeLlm:
    """Minimal LLM mock for testing prose()."""

    def __init__(self, reply_text: str):
        self.reply_text = reply_text
        self.completed = False

    def complete(self, prompt, system=None, model_tier=None, max_tokens=None):
        self.completed = True
        return self.reply_text


class FakeSkill:
    """Minimal skill mock for testing prose()."""

    def __init__(self, purpose: str = "test purpose"):
        self.sections = {"Purpose": purpose}
        self.model_tier = "planner"


def test_strip_outermost_code_fence():
    """The outermost code fence is stripped from the model reply."""
    llm = FakeLlm("```\nChapter text.\n```")
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=[],
        max_tokens=2500,
    )
    assert result == "Chapter text.", f"Expected 'Chapter text.', got {result!r}"


def test_no_code_fence_pass_through():
    """Plain text without code fences passes through unchanged."""
    llm = FakeLlm("Chapter text without fences")
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=[],
        max_tokens=2500,
    )
    assert result == "Chapter text without fences", f"Expected plain text, got {result!r}"


def test_forbidden_output_md_triggers_retry():
    """Response containing 'output.md' triggers a note and empty string (retry)."""
    llm = FakeLlm("Here is the output: output.md")
    notes = []
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=notes,
        max_tokens=2500,
    )
    assert result == "", f"Expected empty string, got {result!r}"
    assert any("output.md" in n for n in notes), f"Expected note about output.md, got {notes}"


def test_forbidden_meta_json_triggers_retry():
    """Response containing 'meta.json' triggers a note and empty string (retry)."""
    llm = FakeLlm('The result is in meta.json')
    notes = []
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=notes,
        max_tokens=2500,
    )
    assert result == "", f"Expected empty string, got {result!r}"
    assert any("meta.json" in n for n in notes), f"Expected note about meta.json, got {notes}"


def test_nested_code_fence_not_stripped():
    """Nested code fences are not stripped (only the outermost)."""
    llm = FakeLlm("```\n```inner```\nChapter text.\n```")
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=[],
        max_tokens=2500,
    )
    # The regex only matches the outermost fence, so inner one stays
    assert "```inner```" in result, f"Expected inner fence to remain, got {result!r}"


def test_echo_adapter_returns_empty():
    """The echo adapter returns '' with a note."""
    llm = FakeLlm("echo")
    notes = []
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=notes,
        max_tokens=2500,
    )
    assert result == "", f"Expected empty string, got {result!r}"
    assert any("echo" in n.lower() for n in notes), f"Expected echo note, got {notes}"


def test_empty_reply_returns_empty():
    """Empty reply returns '' with a note."""
    llm = FakeLlm("")
    notes = []
    result = prose(
        llm, skill=FakeSkill(), prompt="test prompt", notes=notes,
        max_tokens=2500,
    )
    assert result == "", f"Expected empty string, got {result!r}"
    assert any("no prose" in n.lower() or "returned no prose" in n.lower() for n in notes), (
        f"Expected empty/retry note, got {notes}"
    )

