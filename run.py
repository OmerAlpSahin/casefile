"""Run the claims office.

    python run.py fresh                      # empty the cabinet, run all claims
    python run.py fresh --crash CLM-002:4    # same, but "crash" right after step 4 of CLM-002
    python run.py resume                     # continue every claim that is not finished
    python run.py replay CLM-002             # replay a claim from its recorded answers
    python run.py replay CLM-002 --from-step 3
    python run.py show CLM-002               # print the newest saved copy

Add --auto to fresh/resume to answer "yes" at every human gate.
"""

import argparse

import store
from forms import ClaimState
from manager import human_gate, run_claim
from replay import replay
from sample_claims import CLAIMS
from workers import FakeWorkers


def make_saver(crash_at: tuple[str, int] | None):
    """Save after every step. Optionally pretend the program dies right after a save."""

    def on_step(state: ClaimState) -> None:
        store.save(state)
        if crash_at == (state.claim.claim_id, state.steps_taken):
            raise SystemExit(
                f"\n  *** CRASH right after step {state.steps_taken} of {state.claim.claim_id} was saved ***"
            )

    return on_step


def finish(state: ClaimState, auto: bool, on_step) -> None:
    """Run what is left of one claim, then the human gate, saving along the way."""
    state = run_claim(state, workers=FakeWorkers(), on_step=on_step)

    for step in state.trace:
        print(f"  step {step.step}: {step.worker:<12} {step.summary}")

    if state.status == "waiting_for_human":
        store.save(state)  # if we crash at the gate, resume asks the human again
        human_gate(state, auto_agree=auto)
    if state.status == "stopped":
        print(f"  STOPPED: {state.stop_reason}")

    store.save(state)
    print(f"  final status: {state.status}, human: {state.human_decision}")


def cmd_fresh(auto: bool, crash: str | None) -> None:
    crash_at = None
    if crash:
        claim_id, step = crash.split(":")
        crash_at = (claim_id, int(step))

    store.reset()
    on_step = make_saver(crash_at)
    for claim in CLAIMS:
        print(f"\n=== {claim.claim_id} (new) ===")
        state = ClaimState(claim=claim)
        store.save(state)  # step 0: the empty folder, so replay can start from scratch
        finish(state, auto, on_step)


def cmd_resume(auto: bool) -> None:
    on_step = make_saver(None)
    for claim in CLAIMS:
        state = store.load_latest(claim.claim_id)

        if state is None:
            print(f"\n=== {claim.claim_id} (never started, starting now) ===")
            state = ClaimState(claim=claim)
            store.save(state)
        elif state.status in ("closed", "stopped"):
            print(f"\n=== {claim.claim_id} already finished ({state.status}), skipping ===")
            continue
        else:
            print(f"\n=== {claim.claim_id} (resuming after step {state.steps_taken}) ===")

        finish(state, auto, on_step)


def cmd_show(claim_id: str) -> None:
    state = store.load_latest(claim_id)
    if state is None:
        print(f"No saved copy of {claim_id}.")
        return
    print(f"{claim_id}: {store.count_snapshots(claim_id)} saved copies, newest one:")
    for step in state.trace:
        print(f"  step {step.step}: {step.worker:<12} {step.summary}")
    print(f"  status: {state.status}, human: {state.human_decision}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Casefile claims office")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fresh")
    p.add_argument("--auto", action="store_true")
    p.add_argument("--crash", help="CLAIM_ID:STEP, e.g. CLM-002:4")

    p = sub.add_parser("resume")
    p.add_argument("--auto", action="store_true")

    p = sub.add_parser("replay")
    p.add_argument("claim_id")
    p.add_argument("--from-step", type=int, default=0)

    p = sub.add_parser("show")
    p.add_argument("claim_id")

    args = parser.parse_args()
    if args.command == "fresh":
        cmd_fresh(args.auto, args.crash)
    elif args.command == "resume":
        cmd_resume(args.auto)
    elif args.command == "replay":
        replay(args.claim_id, args.from_step)
    elif args.command == "show":
        cmd_show(args.claim_id)


if __name__ == "__main__":
    main()
