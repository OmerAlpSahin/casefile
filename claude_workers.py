"""The Claude team.

Same three methods and same forms as FakeWorkers, so the boss doesn't change.
  - clerk:        one Claude call, reads the posting, returns Requirements
  - investigator: a real agent. It has tools to search the portfolio and
                  decides itself which to call. Returns Match.
  - reviewer:     one Claude call that judges. The fit score is computed in code.

Every job adds up its own cost in `last_job_cost_usd`, which the boss reads.
"""

import json
from typing import Literal

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

from forms import Match, Posting, Requirements, Review
from workers import CANDIDATE_YEARS, PROJECTS, SKILLS, fit_score  # same made-up portfolio

load_dotenv()  # reads ANTHROPIC_API_KEY from the .env file in this folder

MODEL = "claude-opus-5-5"

# USD per million tokens for this model
PRICE_INPUT = 4.00
PRICE_OUTPUT = 20.00
PRICE_CACHE_WRITE = 5.00
PRICE_CACHE_READ = 0.20

MAX_TOOL_ROUNDS = 6  # loop guard inside the investigator


def cost_usd(usage) -> float:
    return (
        usage.input_tokens * PRICE_INPUT
        + usage.output_tokens * PRICE_OUTPUT  # includes thinking tokens
        + (usage.cache_creation_input_tokens or 0) * PRICE_CACHE_WRITE
        + (usage.cache_read_input_tokens or 0) * PRICE_CACHE_READ
    ) / 1_000_000


# ---------------------------------------------------------------- prompts

CLERK_SYSTEM = """You read job postings and fill in a form with what the posting asks for.
Read every section. Copy what is written. Do not guess:
- role_title / company: "unknown" if not stated
- must_have_skills: only skills or tools the posting names, as short names
  (e.g. "Python", "Docker"). Empty list if none are named.
- german_level_required: "none" if the posting says no German is needed,
  "unknown" if it says nothing about German
- min_years_experience: null if not stated"""

INVESTIGATOR_SYSTEM = """You check a candidate's portfolio against a job's required skills.
For every required skill, use the tools to look it up. Then fill in the form:
- matched_skills: required skills the portfolio really has (use the posting's wording)
- missing_skills: required skills the portfolio does not have
- best_projects: up to two portfolio projects that fit the job best
Every required skill must end up in exactly one of the two lists.
Only count a skill as matched if a tool confirmed it. Never invent experience."""

REVIEWER_SYSTEM = """You review a job match and decide one of:
- send_back to "investigator" if not every required skill appears in
  matched_skills or missing_skills, or the match contradicts the requirements
- recommend_skip if the candidate misses more required skills than they match,
  or the required years of experience are far above the candidate's
- recommend_apply otherwise
Give a short reason a human can read in five seconds. If you recommend applying,
say which projects to lead with. You only recommend. A human decides."""


# ---------------------------------------------------------------- the investigator's tools

def _schema(**fields: str) -> dict:
    return {
        "type": "object",
        "properties": {name: {"type": "string", "description": d} for name, d in fields.items()},
        "required": list(fields),
        "additionalProperties": False,
    }


TOOLS = [
    {
        "name": "check_skill",
        "description": "Check whether the candidate has a skill. Returns yes/no and the evidence.",
        "strict": True,
        "input_schema": _schema(skill="One skill or tool name, e.g. 'Python'"),
    },
    {
        "name": "find_projects",
        "description": "List the candidate's portfolio projects that use a given skill.",
        "strict": True,
        "input_schema": _schema(skill="One skill or tool name"),
    },
    {
        "name": "candidate_summary",
        "description": "The candidate's years of experience and full list of skills.",
        "strict": True,
        "input_schema": _schema(),
    },
]


def run_tool(name: str, args: dict) -> tuple[str, bool]:
    """Run one tool. Returns (result as JSON text, is_error)."""
    if name == "check_skill":
        skill = args["skill"].lower().strip()
        if skill in SKILLS:
            return json.dumps({"skill": skill, "has_skill": True, "evidence": SKILLS[skill]}), False
        return json.dumps({"skill": skill, "has_skill": False}), False

    if name == "find_projects":
        skill = args["skill"].lower().strip()
        return json.dumps({"projects": [p for p, skills in PROJECTS.items() if skill in skills]}), False

    if name == "candidate_summary":
        return json.dumps({"years_experience": CANDIDATE_YEARS, "skills": list(SKILLS)}), False

    return json.dumps({"error": f"Unknown tool {name!r}"}), True


# ---------------------------------------------------------------- the team

class ReviewDecision(BaseModel):
    """What the reviewer LLM decides. No score in here: code computes it."""

    verdict: Literal["recommend_apply", "recommend_skip", "send_back"]
    send_back_to: Literal["clerk", "investigator"] | None
    reason: str


class WorkerFailed(Exception):
    pass


class ClaudeWorkers:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.last_job_cost_usd = 0.0

    def _ask(self, system: str, messages: list, form, effort: str = "low", tools=None):
        """One call to Claude whose final answer must be `form`. Adds its cost."""
        kwargs = dict(
            model=MODEL,
            max_tokens=16000,
            system=system,
            messages=messages,
            output_format=form,
            output_config={"effort": effort},
            # If Claude declines for safety reasons, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if tools:
            kwargs["tools"] = tools

        response = self.client.beta.messages.parse(**kwargs)
        self.last_job_cost_usd += cost_usd(response.usage)

        if response.stop_reason == "refusal":
            raise WorkerFailed("Claude declined this request.")
        if response.stop_reason == "max_tokens":
            raise WorkerFailed("Answer was cut off (max_tokens).")
        return response

    def clerk(self, posting: Posting, feedback: str | None) -> Requirements:
        self.last_job_cost_usd = 0.0
        sections = "\n\n".join(
            f'<section index="{i}">\n{text}\n</section>' for i, text in enumerate(posting.sections, 1)
        )
        prompt = f"Job posting {posting.job_id}\n\n{sections}"
        if feedback:
            prompt += f"\n\nYour last form was sent back with this note: {feedback}"

        response = self._ask(CLERK_SYSTEM, [{"role": "user", "content": prompt}], Requirements)
        return response.parsed_output

    def investigator(self, req: Requirements) -> Match:
        self.last_job_cost_usd = 0.0
        messages = [{"role": "user", "content": f"The job's requirements: {req.model_dump_json()}"}]

        # The agent loop: Claude asks for tools, we run them, until it gives the form.
        for _ in range(MAX_TOOL_ROUNDS):
            response = self._ask(INVESTIGATOR_SYSTEM, messages, Match, tools=TOOLS)

            if response.stop_reason != "tool_use":
                match = response.parsed_output
                match.candidate_years_experience = CANDIDATE_YEARS  # a fact, so set it in code
                return match

            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    content, is_error = run_tool(block.name, block.input)
                    results.append(
                        {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": is_error}
                    )
            messages.append({"role": "user", "content": results})  # all results in one message

        raise WorkerFailed(f"Investigator still calling tools after {MAX_TOOL_ROUNDS} rounds.")

    def reviewer(self, req: Requirements, match: Match) -> Review:
        self.last_job_cost_usd = 0.0
        prompt = f"Requirements: {req.model_dump_json()}\nMatch: {match.model_dump_json()}"
        response = self._ask(REVIEWER_SYSTEM, [{"role": "user", "content": prompt}], ReviewDecision, effort="medium")
        decision = response.parsed_output

        return Review(
            verdict=decision.verdict,
            send_back_to=decision.send_back_to if decision.verdict == "send_back" else None,
            reason=decision.reason,
            fit_score=fit_score(match),  # the number comes from code, not the LLM
        )
