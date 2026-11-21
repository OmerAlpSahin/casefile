"""Replay: run the manager again, but feed it the answers recorded last time.

No worker does real work (and in piece 3: no LLM calls, no cost).
If the manager makes the same decisions, the replay ends where the original
ended. If you changed the manager's rules, the replay shows exactly where
the behaviour changed.
"""

from forms import Facts, Investigation, Review, Step
from manager import run_claim
import store


class ReplayMismatch(Exception):
    pass


class ReplayWorkers:
    """A team that does no work. It hands back the recorded forms, in order."""

    def __init__(self, recorded: list[Step]):
        self._queue = list(recorded)

    def _next(self, worker: str, form):
        if not self._queue:
            raise ReplayMismatch(f"The manager asked for the {worker}, but the recording has no more steps.")
        step = self._queue.pop(0)
        if step.worker != worker:
            raise ReplayMismatch(
                f"Step {step.step}: the recording says {step.worker}, but the manager asked for the {worker}."
            )
        return form.model_validate(step.output)

    def clerk(self, claim, feedback):
        return self._next("clerk", Facts)

    def investigator(self, claim, facts):
        return self._next("investigator", Investigation)

    def reviewer(self, facts, inv):
        return self._next("reviewer", Review)


def outcome(state) -> dict:
    """What the machine decided (the human's click is not part of it)."""
    return {
        "steps": state.steps_taken,
        "stopped": state.stop_reason is not None,
        "verdict": state.review.verdict if state.review else None,
        "payout_eur": state.review.payout_eur if state.review else None,
    }


def replay(claim_id: str, from_step: int = 0) -> None:
    original = store.load_latest(claim_id)
    start = store.load_at_step(claim_id, from_step)
    if original is None or start is None:
        print(f"No saved copy of {claim_id} at step {from_step}.")
        return

    print(f"Replaying {claim_id} from the copy saved after step {from_step}")
    recorded = original.trace[from_step:]  # the answers given after that point
    try:
        replayed = run_claim(start, workers=ReplayWorkers(recorded))
    except ReplayMismatch as e:
        print(f"  MISMATCH: {e}")
        return

    for step in replayed.trace[from_step:]:
        print(f"  step {step.step}: {step.worker:<12} {step.summary}")

    a, b = outcome(original), outcome(replayed)
    print(f"  original: {a}")
    print(f"  replayed: {b}")
    print("  SAME ENDING" if a == b else "  DIFFERENT ENDING")
