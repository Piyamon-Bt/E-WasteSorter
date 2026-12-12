from typing import Literal

from pydantic import BaseModel, Field

# 0 = none, 1 = minor, 2 = moderate, 3 = major, 4 = severe. The anchors in
# services/standards.py define each level per part and per check.
Level = Literal[0, 1, 2, 3, 4]
Grade = Literal["A", "B", "C", "D"]
PartCategory = Literal["screen", "back", "frame", "camera_lens", "ports_buttons", "keyboard", "hinge", "lid_body", "other"]


def level_field(description: str = "Severity 0–4 from the shared anchors"):
    return Field(default=None, ge=0, le=4, description=description)


class PartScale(BaseModel):
    id: str
    label: str
    core: bool = False  # core parts lower the grade faster (see GRADE_MEANING)
    anchors: list[str] = Field(min_length=5, max_length=5)


class MeasureBand(BaseModel):
    at_least: float | None = None
    at_most: float | None = None
    level: int


class Measure(BaseModel):
    """A number the user can read from the device (battery health, cycle count…). It sets the level."""

    id: str
    label: str
    unit: str
    higher_is_better: bool
    how_to: dict[str, list[str]]  # platform → numbered steps
    bands: list[MeasureBand]
    # Values outside this range are rejected (typos, negative numbers, "120%").
    min_value: float
    max_value: float
    integer: bool = False

    def problem(self, value: float) -> str | None:
        """Why a value is not valid, or None."""
        if not (self.min_value <= value <= self.max_value):
            return f"{self.label}: {value:g} is not possible. Enter {self.min_value:g} to {self.max_value:g} {self.unit}."
        if self.integer and value != int(value):
            return f"{self.label}: enter a whole number of {self.unit}."
        return None


class CheckLevelScale(BaseModel):
    check_id: str
    core: bool = False
    anchors: list[str] = Field(min_length=5, max_length=5)
    measures: list[str] = []


class StandardsResponse(BaseModel):
    level_names: list[str]
    parts: list[PartScale]
    checks: list[CheckLevelScale]
    measures: list[Measure]
    grades: dict[str, str]


class GradeResult(BaseModel):
    grade: Grade
    meaning: str
    reasons: list[str]
    # True when some checks are unknown or damage is disputed: the grade may be better or worse.
    provisional: bool
    provisional_reasons: list[str] = []


class ScriptOption(BaseModel):
    text: str
    level: int
    cause: str | None = None  # a possible cause this answer points to (never a diagnosis)


class ScriptQuestion(BaseModel):
    """One scripted chat question. Each tap answer maps to a level, so no AI is needed to rate it.
    "level" questions rate how bad it is; "context" questions only add details and possible causes."""

    question: str
    options: list[ScriptOption]
    role: Literal["level", "context"] = "level"
