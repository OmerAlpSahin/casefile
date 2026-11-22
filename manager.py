"""The boss (manager). This is the orchestration.

It never does the work itself. It looks at the job's folder, decides who works
next, runs that worker, writes the result into the folder, and repeats.

It stops in five ways:
  1. The reviewer made a recommendation   -> wait for a human.
  2. The early check found a blocker      -> stop and say why.
  3. The step limit is reached            -> stop.
  4. The money budget is used up          -> stop.
  5. A worker fails (error, refusal)      -> stop.
"""

from typing import Callable

from forms import JobState, Match, Requirements, Step

MAX_STEPS = 8
MAX_COST_USD = 0.25  # per job posting
GERMAN_BLOCKERS = {"C1", "C2", "native"}  # stop the posting
GERMAN_WARNINGS = {"B1", "B2"}  # don't stop, but always tell the human


def next_worker(state: JobState) -> str | None:
    """Routing rule: whoever's form is still empty goes next, in order."""
    if state.requirements is None:
        return "clerk"
    if state.match is None:
        return "investigator"
    if state.review is None:
        return "reviewer"
    return None  # every form is filled -> nobody left, a human decides


def check_requirements(state: JobState) -> str | None:
    """Early check, right after the clerk. Plain code, free.
    Returns a stop reason, or None if all is fine."""
    req = state.requirements
    if req is None:
        return None  # the clerk hasn't worked yet

    if req.german_level_required in GERMAN_BLOCKERS:
        return f"Hard blocker: German {req.german_level_required} required."

    if req.role_title != "unknown" and req.must_have_skills:
        return None  # the basics are there

    if "clerk" not in state.feedback:  # first miss: one retry
        state.feedback["clerk"] = "Role or skills missing. Read every section of the posting."
        state.requirements = None  # erase the clerk's form, so the clerk works again
        return None

    return "Still no role or skills after a retry. Ask the recruiter for the full posting."


def send_back(state: JobState) -> None:
    """The reviewer rejected someone's work: erase that form and everything after it."""
    target = state.review.send_back_to
    state.feedback[target] = state.review.reason

    if target == "clerk":
        state.requirements = None
        state.match = None  # it was based on the old requirements
    elif target == "investigator":
        state.match = None
    state.review = None


def run_job(
    state: JobState,
    workers,
    on_step: Callable[[JobState], None] | None = None,
) -> JobState:
    """Run the job until it waits for a human or is stopped.

    Works the same whether `state` is brand new or loaded from a saved copy:
    the folder says what is already done, so the boss just carries on.
    """
    while state.status == "in_progress":
        if state.steps_taken >= MAX_STEPS:
            stop(state, f"Hit the step limit ({MAX_STEPS}).")
            break
        if state.cost_usd >= MAX_COST_USD:
            stop(state, f"Budget used up (${state.cost_usd:.3f} of ${MAX_COST_USD:.2f}).")
            break

        problem = check_requirements(state)
        if problem:
            stop(state, problem)
            break

        worker = next_worker(state)
        if worker is None:
            state.status = "waiting_for_human"
            break

        state.steps_taken += 1
        try:
            output, summary = do_step(state, worker, workers)
        except Exception as e:  # a broken worker must not take the whole office down
            state.cost_usd += workers.last_job_cost_usd  # money spent before the failure still counts
            stop(state, f"The {worker} failed: {e}")
            break

        cost = workers.last_job_cost_usd
        state.cost_usd += cost
        state.trace.append(
            Step(step=state.steps_taken, worker=worker, summary=summary, output=output.model_dump(), cost_usd=cost)
        )
        if on_step:
            on_step(state)  # save a copy of the folder before doing anything else

    return state


def do_step(state: JobState, worker: str, workers):
    """Run one worker and write its form into the folder."""
    if worker == "clerk":
        output = workers.clerk(state.posting, state.feedback.get("clerk"))
        state.requirements = output
        summary = f"{output.role_title!r} skills={output.must_have_skills} german={output.german_level_required}"

    elif worker == "investigator":
        output = workers.investigator(state.requirements)
        dropped = keep_required_skills(output, state.requirements)
        state.match = output
        summary = f"matched={output.matched_skills} missing={output.missing_skills}"
        if dropped:
            summary += f" (boss dropped, not in the requirements: {dropped})"

    elif worker == "reviewer":
        output = workers.reviewer(state.requirements, state.match)
        state.review = output
        summary = f"{output.verdict} (fit {output.fit_score}/5): {output.reason}"
        if output.verdict == "send_back":
            summary += f" (-> {output.send_back_to})"
            send_back(state)

    return output, summary


def keep_required_skills(match: Match, req: Requirements) -> list[str]:
    """The boss checks the investigator's form: only skills the clerk listed
    may appear in it. Anything else is removed. Returns what was removed."""
    required = {s.lower() for s in req.must_have_skills}
    dropped = [s for s in match.matched_skills + match.missing_skills if s.lower() not in required]
    match.matched_skills = [s for s in match.matched_skills if s.lower() in required]
    match.missing_skills = [s for s in match.missing_skills if s.lower() in required]
    return dropped


def stop(state: JobState, reason: str) -> None:
    state.status = "stopped"
    state.stop_reason = reason


def human_gate(state: JobState, auto_agree: bool = False) -> JobState:
    """Nothing is sent until a person says yes."""
    review = state.review
    print(f"  RECOMMENDATION: {review.verdict}  fit {review.fit_score}/5")
    print(f"  reason: {review.reason}")

    # A fact check in plain code, so the warning shows up every time,
    # whether or not the reviewer happened to mention it.
    german = state.requirements.german_level_required
    if german in GERMAN_WARNINGS:
        print(f"  NOTE: German {german} required. Check this before applying.")

    if auto_agree:
        answer = "y"
        print("  Human agrees? [y/n] y (auto)")
    else:
        answer = input("  Human agrees? [y/n] ").strip().lower()

    state.human_decision = "agreed" if answer == "y" else "overruled"
    state.status = "closed"
    return state
