"""Replay: run the boss again, but feed it the answers recorded last time.

No worker does real work (with Claude workers: no API calls, no cost).
If the boss makes the same decisions, the replay ends where the original
ended. If you changed the boss's rules, the replay shows where it changed.
"""

import store
from forms import Match, Requirements, Review, Step
from manager import run_job


class ReplayMismatch(Exception):
    pass


class ReplayWorkers:
    """A team that does no work. It hands back the recorded forms, in order."""

    def __init__(self, recorded: list[Step]):
        self._queue = list(recorded)
        self.last_job_cost_usd = 0.0

    def _next(self, worker: str, form):
        if not self._queue:
            raise ReplayMismatch(f"The boss asked for the {worker}, but the recording has no more steps.")
        step = self._queue.pop(0)
        if step.worker != worker:
            raise ReplayMismatch(
                f"Step {step.step}: the recording says {step.worker}, but the boss asked for the {worker}."
            )
        # Report the cost the step had originally, so budget decisions replay the same way.
        self.last_job_cost_usd = step.cost_usd
        return form.model_validate(step.output)

    def clerk(self, posting, feedback):
        return self._next("clerk", Requirements)

    def investigator(self, req):
        return self._next("investigator", Match)

    def reviewer(self, req, match):
        return self._next("reviewer", Review)


def outcome(state) -> dict:
    """What the machine decided (the human's click is not part of it)."""
    return {
        "steps": state.steps_taken,
        "stop_reason": state.stop_reason,
        "verdict": state.review.verdict if state.review else None,
        "cost_usd": round(state.cost_usd, 4),
    }


def replay(job_id: str, from_step: int = 0) -> None:
    original = store.load_latest(job_id)
    start = store.load_at_step(job_id, from_step)
    if original is None or start is None:
        print(f"No saved copy of {job_id} at step {from_step}.")
        return

    print(f"Replaying {job_id} from the copy saved after step {from_step}")
    recorded = original.trace[from_step:]  # the answers given after that point
    try:
        replayed = run_job(start, workers=ReplayWorkers(recorded))
    except ReplayMismatch as e:
        print(f"  MISMATCH: {e}")
        return

    for step in replayed.trace[from_step:]:
        print(f"  step {step.step}: {step.worker:<12} {step.summary}")

    a, b = outcome(original), outcome(replayed)
    print(f"  original: {a}")
    print(f"  replayed: {b}")
    print("  SAME ENDING" if a == b else "  DIFFERENT ENDING")
