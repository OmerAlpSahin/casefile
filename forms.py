"""The forms the workers hand to each other.

Rule: workers never pass free text to each other. Each one fills a fixed form,
so the next worker (and the manager) always knows exactly what it gets.
"""

from typing import Literal

from pydantic import BaseModel, Field


class Claim(BaseModel):
    """What arrives at the office: the raw documents for one claim."""

    claim_id: str
    policy_number: str
    documents: list[str]


class Facts(BaseModel):
    """The clerk's form: facts pulled out of the documents."""

    customer_name: str
    incident_date: str
    damage_description: str
    claimed_amount_eur: float | None  # None = the clerk could not find it


class Investigation(BaseModel):
    """The investigator's form: what our records say about this claim."""

    policy_active: bool
    coverage_limit_eur: float
    prior_claims_last_3y: int
    typical_repair_cost_eur: float | None  # None = no reference price found


class Review(BaseModel):
    """The reviewer's form: a recommendation, or send it back with a reason."""

    verdict: Literal["recommend_payout", "recommend_reject", "send_back"]
    send_back_to: Literal["clerk", "investigator"] | None = None
    reason: str
    payout_eur: float = 0.0


class Step(BaseModel):
    """One line in the trace: which worker ran and what came out."""

    step: int
    worker: str
    summary: str
    output: dict  # the exact form the worker returned, so a replay can feed it back


class ClaimState(BaseModel):
    """The claim's folder. The manager reads it to decide what happens next."""

    claim: Claim
    facts: Facts | None = None
    investigation: Investigation | None = None
    review: Review | None = None

    # Notes from the reviewer, addressed to one worker: {"clerk": "amount missing..."}
    feedback: dict[str, str] = Field(default_factory=dict)

    status: Literal["in_progress", "waiting_for_human", "closed", "stopped"] = "in_progress"
    stop_reason: str | None = None
    human_decision: Literal["agreed", "overruled"] | None = None

    steps_taken: int = 0
    trace: list[Step] = Field(default_factory=list)
