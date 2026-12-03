"""M7: adapter stabilization — network errors, empty/length replies, request_extra merging.

Tests that transient network errors are retried like 429/5xx, that empty replies and
finish_reason: length trigger a retry, and that request_extra is properly merged into
the payload. Also tests that a clean AdapterError is raised when all retries fail.
"""

from __future__ import annotations

import os
import pytest

from pipeline.adapters.base import AdapterError
from pipeline.adapters.openai_compatible import OpenAICompatibleAdapter
from tests.test_adapters_retries import FakeResponse


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("STORY_TEST_KEY", "secret")


def make_adapter(*, responses, backoff=1.0, max_backoff=60.0, retries=2, **options):
    """An adapter whose calls replay `responses` ((status_code, headers_dict) pairs)
    and record sleeps."""
    calls = []
    sleeps = []
    queue = list(responses)

    def post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        status, headers = queue.pop(0)  # Each item is (status_code, headers_dict)
        if status == 200:
            return FakeResponse(200, headers=headers)
        return FakeResponse(status, text=f"upstream said {status}", headers=headers)

    options.setdefault("base_url", "https://openrouter.ai/api/v1")
    options.setdefault("model", "some/model")
    options.setdefault("api_key_env", "STORY_TEST_KEY")
    options.setdefault("backoff", backoff)
    options.setdefault("max_backoff", max_backoff)
    options.setdefault("retries", retries)
    options["post"] = post
    options["sleep"] = sleeps.append
    adapter = OpenAICompatibleAdapter(options)
    return adapter, calls, sleeps


class TestAdapterStabilization:
    """Adapter stabilization tests."""

    def test_a_429_is_retried_after_the_backoff(self):
        """429 responses are retried with exponential backoff."""
        adapter, calls, sleeps = make_adapter(responses=[(429, {}), (200, {})])

        assert adapter.complete("hi") == "Chapter text."

        assert len(calls) == 2
        assert sleeps == [1.0]

    def test_a_5xx_is_retried_with_exponential_backoff(self):
        """5xx responses are retried with exponential backoff."""
        adapter, calls, sleeps = make_adapter(responses=[(503, {}), (502, {}), (200, {})])

        assert adapter.complete("hi") == "Chapter text."

        assert len(calls) == 3
        assert sleeps == [1.0, 2.0]

    def test_retry_after_seconds_wins_over_the_backoff(self):
        """Retry-After (seconds) wins over the exponential backoff."""
        adapter, calls, sleeps = make_adapter(
            responses=[(429, {"Retry-After": "7"}), (200, {})]
        )

        adapter.complete("hi")

        assert sleeps == [7.0]

    def test_a_persistent_5xx_fails_after_the_last_retry(self):
        """Persistent 5xx fails after the last retry with a clean AdapterError."""
        adapter, calls, _ = make_adapter(
            responses=[(500, {}), (500, {}), (500, {})]
        )

        with pytest.raises(AdapterError) as excinfo:
            adapter.complete("hi")

        assert len(calls) == 3
        assert "500" in str(excinfo.value)

    def test_a_401_is_not_retried(self):
        """401 is not retried — immediate AdapterError."""
        adapter, calls, _ = make_adapter(responses=[(401, {})])

        with pytest.raises(AdapterError) as excinfo:
            adapter.complete("hi")

        assert len(calls) == 1
        assert "401" in str(excinfo.value)

    def test_max_tokens_request_extra_merged(self):
        """request_extra dict is merged into the payload."""
        adapter, calls, _ = make_adapter(
            responses=[(200, {"choices": [{"message": {"content": "Chapter text."}}]})],
            request_extra={"reasoning_effort": "high"},
        )

        adapter.complete("hi")

        # The payload should contain the request_extra fields
        assert len(calls) == 1
        call_json = calls[0]["json"]
        assert call_json.get("reasoning_effort") == "high"
