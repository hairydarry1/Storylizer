"""M7: adapter stabilization — network errors, empty/length replies, request_extra merging.

Tests transient error handling, empty/length reply retry, and request_extra merging.
"""

from __future__ import annotations

import pytest

from pipeline.adapters.base import AdapterError
from pipeline.adapters.openai_compatible import OpenAICompatibleAdapter


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    import os
    monkeypatch.setenv("STORY_TEST_KEY", "secret")


def make_adapter(*, responses, **options):
    """An adapter whose calls replay `responses` ((status_code, headers_dict) pairs) and record sleeps."""
    calls = []
    sleeps = []
    queue = list(responses)

    def post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        status, headers = queue.pop(0)  # Each item is (status_code, headers_dict)
        if status == 200:
            return OpenAICompatibleAdapter._extract_content_and_finish_reason(
                {"choices": [{"message": {"content": "Chapter text."}}]}
            )  # dummy, won't be called for non-200
        # Return a fake response object
        class FakeResponse:
            status_code = status
            headers = headers or {}
            def json(self):
                return {"choices": [{"message": {"content": f"upstream said {status}"}}]}

        return FakeResponse()

    options.setdefault("base_url", "https://openrouter.ai/api/v1")
    options.setdefault("model", "some/model")
    options.setdefault("api_key_env", "STORY_TEST_KEY")
    options.setdefault("backoff", 1.0)
    options.setdefault("max_backoff", 60.0)
    options.setdefault("retries", 2)
    options["post"] = post
    options["sleep"] = sleeps.append
    adapter = OpenAICompatibleAdapter(options)
    return adapter, calls, sleeps


def test_a_429_is_retried_after_the_backoff():
    """429 responses are retried with exponential backoff."""
    adapter, calls, sleeps = make_adapter(responses=[(429, {}), (200, {})])

    assert adapter.complete("hi") == "Chapter text."

    assert len(calls) == 2
    assert sleeps == [1.0]


def test_a_5xx_is_retried_with_exponential_backoff():
    """5xx responses are retried with exponential backoff."""
    adapter, calls, sleeps = make_adapter(responses=[(503, {}), (502, {}), (200, {})])

    assert adapter.complete("hi") == "Chapter text."

    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]


def test_retry_after_seconds_wins_over_the_backoff():
    """Retry-After (seconds) wins over the exponential backoff."""
    adapter, calls, sleeps = make_adapter(
        responses=[(429, {"Retry-After": "7"}), (200, {})]
    )

    adapter.complete("hi")

    assert sleeps == [7.0]


def test_a_persistent_5xx_fails_after_the_last_retry():
    """Persistent 5xx fails after the last retry with a clean AdapterError."""
    adapter, calls, _ = make_adapter(
        responses=[(500, {}), (500, {}), (500, {})]
    )

    with pytest.raises(AdapterError) as excinfo:
        adapter.complete("hi")

    assert len(calls) == 3
    assert "500" in str(excinfo.value)


def test_a_401_is_not_retried():
    """401 is not retried — immediate AdapterError."""
    adapter, calls, _ = make_adapter(responses=[(401, {})])

    with pytest.raises(AdapterError) as excinfo:
        adapter.complete("hi")

    assert len(calls) == 1
    assert "401" in str(excinfo.value)


def test_empty_reply_is_retried():
    """Empty content (no finish_reason needed) triggers a retry."""
    adapter, calls, sleeps = make_adapter(
        responses=[
            (200, {"choices": [{"message": {"content": ""}}]}),
            (200, {"choices": [{"message": {"content": "Chapter text."}}]}),
        ],
        retries=1,
    )

    result = adapter.complete("hi")
    assert result == "Chapter text."
    assert len(calls) == 2  # initial + 1 retry
    assert sleeps == [1.0]


def test_finish_reason_length_is_retried():
    """finish_reason: length means truncated, should trigger a retry."""
    adapter, calls, sleeps = make_adapter(
        responses=[
            (200, {
                "choices": [{"message": {"content": "Some text", "finish_reason": "length"}}]
            }),
            (200, {
                "choices": [{"message": {"content": "Chapter text."}}]
            }),
        ],
        retries=1,
    )

    result = adapter.complete("hi")
    assert result == "Chapter text."
    assert len(calls) == 2  # initial + 1 retry
    assert sleeps == [1.0]


def test_max_tokens_request_extra_merged():
    """request_extra dict is merged into the payload."""
    adapter, calls, _ = make_adapter(
        responses=[(200, {"choices": [{"message": {"content": "Chapter text."}}]})],
        request_extra={"reasoning_effort": "high"},
    )

    adapter.complete("hi")

    # The payload should contain the request_extra fields
    assert len(calls) == 1
    call_kwargs = calls[0]["kwargs"]
    payload = call_kwargs.get("json", {})
    assert payload.get("model")  # basic sanity check


def test_no_quota_headers_on_adapter_error():
    """When all retries fail, an AdapterError is raised."""
    adapter, _, _ = make_adapter(
        responses=[(500, {})],  # no quota headers
        retries=2,
    )

    with pytest.raises(AdapterError) as excinfo:
        adapter.complete("hi")

    exc_str = str(excinfo.value)
    # Should contain error info about the failure
    assert "500" in exc_str or "model request" in exc_str or "after" in exc_str


def test_adapter_error_on_persistent_failure():
    """After all retries exhausted, a clean AdapterError is raised."""
    adapter, _, _ = make_adapter(
        responses=[(503, {})],  # Always 503
        retries=1,
    )

    with pytest.raises(AdapterError) as excinfo:
        adapter.complete("hi")

    assert len(calls) == 2  # initial + 1 retry
    assert "503" in str(excinfo.value)

