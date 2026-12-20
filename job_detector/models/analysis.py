"""Bounded Gemini outputs. Authorization and risk scores never come from the model."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Short = Annotated[str, StringConstraints(min_length=1, max_length=160)]
Detail = Annotated[str, StringConstraints(min_length=1, max_length=600)]
Points = Annotated[list[Detail], Field(max_length=12)]
Indicator = Literal["fee", "bank", "salary", "missing_company", "email", "messaging", "pressure"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Transcript(Strict):
    text: str = Field(max_length=12000)


class Evidence(Strict):
    quote: Detail
    explanation: Detail


class Flag(Evidence):
    code: Literal["fee", "bank", "salary", "email", "messaging", "pressure"]


class Job(Strict):
    title: Short | None
    company: Short | None
    sufficient: bool
    summary: Detail
    flags: list[Flag] = Field(max_length=12)
    positives: list[Evidence] = Field(max_length=6)
    questions: list[Detail] = Field(min_length=3, max_length=3)

    @field_validator("questions")
    @classmethod
    def distinct_questions(cls, items):
        if len({q.casefold() for q in items}) != 3 or any(
            not q.endswith("?") or q.count("?") != 1 for q in items
        ):
            raise ValueError("Expected three distinct questions")
        return items


class Match(Strict):
    skill: Short
    cv_quote: Detail


class Compatibility(Strict):
    score: int = Field(ge=0, le=100)
    matches: list[Match] = Field(max_length=15)
    missing_required: Points
    preferred_gaps: Points
    experience_quotes: Points
    alignment: Detail
    improvements: list[Detail] = Field(min_length=1, max_length=6)
    priorities: Points
    recommendation: Detail
