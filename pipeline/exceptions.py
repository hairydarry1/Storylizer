"""Shared exceptions for the pipeline."""

from __future__ import annotations


class StoryError(RuntimeError):
    """Error that surfaces as a clean one-line message to the user."""


class RandomizerError(StoryError):
    """A roll, table or lock problem the user has to fix."""


class FitCheckError(RandomizerError):
    """The checker model did not return usable verdicts."""