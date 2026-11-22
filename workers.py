"""Fake workers. Plain Python, no AI.

Each worker takes what it needs and returns its form. Nothing else.
ClaudeWorkers (claude_workers.py) returns the SAME forms, so the boss never changes.
"""

import re

from forms import Match, Posting, Requirements, Review

# --- A made-up candidate's portfolio. The investigator looks things up here. ---

CANDIDATE_YEARS = 4
SKILLS = {
    "python": "Main language for 5 years",
    "pytorch": "Fine-tuned vision models for defect detection",
    "docker": "Packaged and deployed APIs",
    "sql": "Reporting queries and data pipelines",
    "fastapi": "Built internal REST APIs",
    "azure": "Deployed services on Azure",
    "rag": "Built a document question-answering system",
}
PROJECTS = {
    "Invoice extraction pipeline": ["python", "rag", "fastapi"],
    "Defect detection with YOLO": ["python", "pytorch", "docker"],
    "Sales forecasting dashboard": ["python", "sql"],
}


def _find(field: str, text: str) -> str | None:
    """Find 'Field: value' in the posting text."""
    match = re.search(rf"{field}:\s*(.+)", text)
    return match.group(1).strip() if match else None


def best_projects(skills: list[str]) -> list[str]:
    """The two projects that use the most of these skills."""
    wanted = {s.lower() for s in skills}
    ranked = sorted(PROJECTS, key=lambda p: len(wanted & set(PROJECTS[p])), reverse=True)
    return [p for p in ranked if wanted & set(PROJECTS[p])][:2]


def fit_score(match: Match) -> int:
    """1-5 from the share of must-have skills matched. Plain math, in code."""
    total = len(match.matched_skills) + len(match.missing_skills)
    if total == 0:
        return 1
    return 1 + round(4 * len(match.matched_skills) / total)


def clerk(posting: Posting, feedback: str | None) -> Requirements:
    # The fake clerk is a bit careless: on the first try it only reads the
    # first section. If it was sent back, it reads all of them.
    sections = posting.sections if feedback else posting.sections[:1]
    text = "\n".join(sections)

    skills = _find("Skills", text)
    years = _find("Experience", text)
    return Requirements(
        role_title=_find("Title", text) or "unknown",
        company=_find("Company", text) or "unknown",
        must_have_skills=[s.strip() for s in skills.split(",")] if skills else [],
        german_level_required=_find("German", text) or "unknown",
        min_years_experience=int(years) if years else None,
    )


def investigator(req: Requirements) -> Match:
    matched = [s for s in req.must_have_skills if s.lower() in SKILLS]
    missing = [s for s in req.must_have_skills if s.lower() not in SKILLS]
    return Match(
        matched_skills=matched,
        missing_skills=missing,
        best_projects=best_projects(matched),
        candidate_years_experience=CANDIDATE_YEARS,
    )


def reviewer(req: Requirements, match: Match) -> Review:
    covered = set(match.matched_skills) | set(match.missing_skills)
    if covered != set(req.must_have_skills):
        return Review(
            verdict="send_back",
            send_back_to="investigator",
            reason="The match doesn't cover every required skill. Check each one.",
        )

    score = fit_score(match)
    if len(match.missing_skills) > len(match.matched_skills):
        return Review(
            verdict="recommend_skip",
            reason=f"Missing more skills than matched: {', '.join(match.missing_skills)}.",
            fit_score=score,
        )
    return Review(
        verdict="recommend_apply",
        reason=f"Strong match. Lead with: {', '.join(match.best_projects)}.",
        fit_score=score,
    )


class FakeWorkers:
    """The team the boss works with. The boss only knows these three method
    names, so any other team with the same methods can be swapped in:
    ReplayWorkers (replay.py) or ClaudeWorkers (claude_workers.py)."""

    last_job_cost_usd = 0.0  # fake workers are free

    def clerk(self, posting: Posting, feedback: str | None) -> Requirements:
        return clerk(posting, feedback)

    def investigator(self, req: Requirements) -> Match:
        return investigator(req)

    def reviewer(self, req: Requirements, match: Match) -> Review:
        return reviewer(req, match)
