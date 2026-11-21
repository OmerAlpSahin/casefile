"""The manager (supervisor). This is the orchestration.

It never does the work itself. It looks at the claim's folder, decides who
works next, runs that worker, writes the result into the folder, and repeats.
It stops in exactly three ways:
  1. The reviewer made a recommendation -> wait for a human.
  2. The step limit is reached         -> stop and flag it.
  3. (piece 3) the money budget is used up.

New in piece 2:
  - The team of workers is passed in (fake team, replay team, later Claude team).
  - After every step it calls on_step(state), which saves a copy of the folder.
"""

from typing import Callable

from forms import ClaimState, Step

MAX_STEPS = 8


def next_worker(state: ClaimState) -> str | None:
    """Routing rule: whoever's form is still empty goes next, in order."""
    if state.facts is None:
        return "clerk"
    if state.investigation is None:
        return "investigator"
    if state.review is None:
        return "reviewer"
    return None  # every form is filled -> nobody left, a human decides


def send_back(state: ClaimState) -> None:
    """The reviewer rejected someone's work: clear that form and everything after it."""
    target = state.review.send_back_to
    state.feedback[target] = state.review.reason

    if target == "clerk":
        state.facts = None
        state.investigation = None  # it was based on the old facts
    elif target == "investigator":
        state.investigation = None
    state.review = None


def run_claim(
    state: ClaimState,
    workers,
    on_step: Callable[[ClaimState], None] | None = None,
) -> ClaimState:
    """Run the claim until it waits for a human or is stopped.

    Works the same whether `state` is brand new or loaded from a saved copy:
    the folder says what is already done, so the manager just carries on.
    """
    while state.status == "in_progress":
        if state.steps_taken >= MAX_STEPS:
            state.status = "stopped"
            state.stop_reason = f"Hit the step limit ({MAX_STEPS}). Needs a person."
            break

        worker = next_worker(state)
        if worker is None:
            state.status = "waiting_for_human"
            break

        state.steps_taken += 1

        if worker == "clerk":
            output = workers.clerk(state.claim, state.feedback.get("clerk"))
            state.facts = output
            summary = f"amount={output.claimed_amount_eur}, damage={output.damage_description!r}"

        elif worker == "investigator":
            output = workers.investigator(state.claim, state.facts)
            state.investigation = output
            summary = f"policy_active={output.policy_active}, limit={output.coverage_limit_eur}, typical={output.typical_repair_cost_eur}"

        elif worker == "reviewer":
            output = workers.reviewer(state.facts, state.investigation)
            state.review = output
            summary = f"{output.verdict}: {output.reason}"
            if output.verdict == "send_back":
                summary += f" (-> {output.send_back_to})"
                send_back(state)

        state.trace.append(
            Step(step=state.steps_taken, worker=worker, summary=summary, output=output.model_dump())
        )
        if on_step:
            on_step(state)  # save a copy of the folder before doing anything else

    return state


def human_gate(state: ClaimState, auto_agree: bool = False) -> ClaimState:
    """Nothing is paid until a person says yes."""
    review = state.review
    print(f"  RECOMMENDATION: {review.verdict}  payout={review.payout_eur:.0f} EUR")
    print(f"  reason: {review.reason}")

    if auto_agree:
        answer = "y"
        print("  Human agrees? [y/n] y (auto)")
    else:
        answer = input("  Human agrees? [y/n] ").strip().lower()

    state.human_decision = "agreed" if answer == "y" else "overruled"
    state.status = "closed"
    return state
