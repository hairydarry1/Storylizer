"""Shared constants for the pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Tuple


@dataclass(frozen=True)
class KeySpec:
    key: str
    table: str


@dataclass(frozen=True)
class StagePlan:
    essentials: Tuple[KeySpec, ...]
    extras: Tuple[KeySpec, ...]

    @property
    def all_specs(self) -> Tuple[KeySpec, ...]:
        return self.essentials + self.extras


STAGE_PLANS: Dict[int, StagePlan] = {
    8: StagePlan(
        essentials=(
            KeySpec("protagonist_given_name", "names_given"),
            KeySpec("protagonist_family_name", "names_family"),
            KeySpec("quirk", "quirks"),
            KeySpec("flaw", "flaws"),
            KeySpec("talent", "talents"),
        ),
        extras=(
            KeySpec("blind_spot", "blind_spots"),
            KeySpec("physical_mark", "physical_marks"),
            KeySpec("emotional_start", "emotional_starts"),
            KeySpec("speech_tic", "speech_tics"),
            KeySpec("complication", "complications"),
            KeySpec("setting_custom", "setting_customs"),
        ),
    ),
    11: StagePlan(
        essentials=(
            KeySpec("chapter_shape", "chapter_shapes"),
            KeySpec("complication", "complications"),
            KeySpec("imagery_domain", "imagery_domains"),
        ),
        extras=(
            KeySpec("weather", "weather"),
            KeySpec("setting_custom", "setting_customs"),
            KeySpec("smell_taste", "smells_tastes"),
            KeySpec("emotional_start", "emotional_starts"),
            KeySpec("ending_type", "ending_types"),
        ),
    ),
}


@dataclass(frozen=True)
class Stage:
    """One pipeline stage with its metadata."""

    number: int
    name: str
    dir_name: str
    skill: str
    model_tier: str
    human_gate: int | None
    uses_search: bool
    uses_randomizer: bool


STAGE_MILESTONES = {
    1: "M3",
    2: "M3",
    3: "M3",
    4: "M3",
    5: "M3",
    6: "M3",
    7: "M3",
    8: "M3",
    9: "M3",
    10: "M5",
    11: "M6b",
    12: "M6c",
    13: "M6c",
    14: "M7b",
}

STAGES: Tuple[Stage, ...] = (
    Stage(1, "intake", "01-intake", "intake", "planner", 1, False, False),
    Stage(2, "market_research", "02-market_research", "market_research", "planner", 1, True, False),
    Stage(3, "reference_analysis", "03-reference_analysis", "reference_analysis", "planner", 1, True, False),
    Stage(4, "setting_research", "04-setting_research", "setting_research", "planner", 1, True, False),
    Stage(5, "premise_inversion", "05-premise_inversion", "premise_inversion", "planner", 1, True, False),
    Stage(6, "theme_premise", "06-theme_premise", "theme_premise", "planner", 1, True, False),
    Stage(7, "tone_ceiling", "07-tone_ceiling", "tone_ceiling", "planner", 1, True, False),
    Stage(8, "character_creation", "08-character_creation", "character_creation", "planner", 1, False, True),
    Stage(9, "ensemble_check", "09-ensemble_check", "ensemble_check", "checker", 1, False, False),
    Stage(10, "series_bible", "10-series_bible", "series_bible", "planner", None, False, False),
    Stage(11, "outline", "11-outline", "outline", "planner", 2, False, True),
    Stage(12, "scene_card", "12-scene_card", "scene_card", "planner", None, False, True),
    Stage(13, "narrator_voice", "13-narrator_voice", "narrator_voice", "writer", None, False, False),
    Stage(14, "chapter_writer", "14-chapter_writer", "chapter_writer", "writer", 3, False, False),
)

SKILLS_DIRNAME = "skills"


def resolve_stage(reference: str | int | Stage) -> Stage:
    """Resolve a stage by number, name, or folder name."""
    if isinstance(reference, Stage):
        return reference
    if isinstance(reference, int):
        if 1 <= reference <= len(STAGES):
            return STAGES[reference - 1]
        raise ValueError(f"stage number {reference} out of range (1..{len(STAGES)})")
    reference = str(reference).strip().lower()
    for stage in STAGES:
        if stage.number == int(reference) if reference.isdigit() else False:
            return stage
        if stage.name == reference or stage.dir_name == reference:
            return stage
    raise ValueError(f"unknown stage: {reference}")