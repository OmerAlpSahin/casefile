"""The forms the workers hand to each other.

Rule: workers never pass free text to each other. Each one fills a fixed form,
so the next worker (and the boss) always knows exactly what it gets.
"""

from typing import Literal

from pydantic import BaseModel, Field

GermanLevel = Literal["none", "A1", "A2", "B1", "B2", "C1", "C2", "native", "unknown"]


class Posting(BaseModel):
    """What arrives: one job posting, split into sections (intro, requirements, ...)."""

    job_id: str
    sections: list[str]


class Requirements(BaseModel):
    """The clerk's form: what the posting asks for."""

    role_title: str
    company: str
    must_have_skills: list[str]
    german_level_required: GermanLevel
    min_years_experience: int | None  # None = the posting doesn't say


class Match(BaseModel):
    """The investigator's form: how the candidate's portfolio matches the requirements."""

    matched_skills: list[str]
    missing_skills: list[str]
    best_projects: list[str]  # the portfolio projects that fit best
    candidate_years_experience: int


class Review(BaseModel):
    """The reviewer's form: a recommendation, or send it back with a reason."""

    verdict: Literal["recommend_apply", "recommend_skip", "send_back"]
    send_back_to: Literal["clerk", "investigator"] | None = None
    reason: str
    fit_score: int = 0  # 1-5, computed in code from the match, never by the LLM


class Step(BaseModel):
    """One line in the trace: which worker ran and what came out."""

    step: int
    worker: str
    summary: str
    output: dict  # the exact form the worker returned, so a replay can feed it back
    cost_usd: float = 0.0


class JobState(BaseModel):
    """The job's folder. The boss reads it to decide what happens next."""

    posting: Posting
    requirements: Requirements | None = None
    match: Match | None = None
    review: Review | None = None

    # Notes addressed to one worker: {"clerk": "skills missing, read every section"}
    feedback: dict[str, str] = Field(default_factory=dict)

    status: Literal["in_progress", "waiting_for_human", "closed", "stopped"] = "in_progress"
    stop_reason: str | None = None
    human_decision: Literal["agreed", "overruled"] | None = None

    steps_taken: int = 0
    cost_usd: float = 0.0
    trace: list[Step] = Field(default_factory=list)
