"""Run the job-posting office.

    python run.py fresh                      # empty the cabinet, run all postings
    python run.py fresh --crash JOB-002:2    # same, but "crash" right after step 2 of JOB-002
    python run.py resume                     # continue every posting that is not finished
    python run.py replay JOB-002             # replay a posting from its recorded answers
    python run.py show JOB-002               # print the newest saved copy
    python run.py eval                       # score the office on 30 postings with known answers
    python run.py eval --claude --limit 3    # same with Claude, only the first 3 postings

Options for fresh/resume:
    --auto          answer "yes" at every human gate
    --claude        use the Claude team instead of the fake team (costs money)
    --budget 0.05   change the money limit per posting (USD)
"""

import argparse

import manager
import store
from forms import JobState
from manager import human_gate, run_job
from replay import replay
from sample_postings import POSTINGS
from workers import FakeWorkers


def make_team(use_claude: bool):
    if use_claude:
        from claude_workers import ClaudeWorkers  # only needs the API key when used

        return ClaudeWorkers()
    return FakeWorkers()


def make_saver(crash_at: tuple[str, int] | None):
    """Save after every step. Optionally pretend the program dies right after a save."""

    def on_step(state: JobState) -> None:
        store.save(state)
        if crash_at == (state.posting.job_id, state.steps_taken):
            raise SystemExit(
                f"\n  *** CRASH right after step {state.steps_taken} of {state.posting.job_id} was saved ***"
            )

    return on_step


def print_trace(state: JobState) -> None:
    for step in state.trace:
        print(f"  step {step.step}: {step.worker:<12} ${step.cost_usd:.4f}  {step.summary}")
    print(f"  total cost: ${state.cost_usd:.4f}")


def finish(state: JobState, auto: bool, on_step, team) -> None:
    """Run what is left of one posting, then the human gate, saving along the way."""
    state = run_job(state, workers=team, on_step=on_step)
    print_trace(state)

    if state.status == "waiting_for_human":
        store.save(state)  # if we crash at the gate, resume asks the human again
        human_gate(state, auto_agree=auto)
    if state.status == "stopped":
        print(f"  STOPPED: {state.stop_reason}")

    store.save(state)
    print(f"  final status: {state.status}, human: {state.human_decision}")


def cmd_fresh(auto: bool, crash: str | None, team) -> None:
    crash_at = None
    if crash:
        job_id, step = crash.split(":")
        crash_at = (job_id, int(step))

    store.reset()
    on_step = make_saver(crash_at)
    for posting in POSTINGS:
        print(f"\n=== {posting.job_id} (new) ===")
        state = JobState(posting=posting)
        store.save(state)  # step 0: the empty folder, so replay can start from scratch
        finish(state, auto, on_step, team)


def cmd_resume(auto: bool, team) -> None:
    on_step = make_saver(None)
    for posting in POSTINGS:
        state = store.load_latest(posting.job_id)

        if state is None:
            print(f"\n=== {posting.job_id} (never started, starting now) ===")
            state = JobState(posting=posting)
            store.save(state)
        elif state.status in ("closed", "stopped"):
            print(f"\n=== {posting.job_id} already finished ({state.status}), skipping ===")
            continue
        else:
            print(f"\n=== {posting.job_id} (resuming after step {state.steps_taken}) ===")

        finish(state, auto, on_step, team)


def cmd_show(job_id: str) -> None:
    state = store.load_latest(job_id)
    if state is None:
        print(f"No saved copy of {job_id}.")
        return
    print(f"{job_id}: {store.count_snapshots(job_id)} saved copies, newest one:")
    print_trace(state)
    print(f"  status: {state.status}, human: {state.human_decision}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Casefile job-posting office")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("fresh", "resume"):
        p = sub.add_parser(name)
        p.add_argument("--auto", action="store_true")
        p.add_argument("--claude", action="store_true")
        p.add_argument("--budget", type=float)
        if name == "fresh":
            p.add_argument("--crash", help="JOB_ID:STEP, e.g. JOB-002:2")

    p = sub.add_parser("replay")
    p.add_argument("job_id")
    p.add_argument("--from-step", type=int, default=0)

    p = sub.add_parser("show")
    p.add_argument("job_id")

    p = sub.add_parser("eval")
    p.add_argument("--claude", action="store_true")
    p.add_argument("--limit", type=int, help="only the first N postings")

    args = parser.parse_args()
    if args.command == "eval":
        from evaluate import evaluate

        evaluate(lambda: make_team(args.claude), "claude" if args.claude else "fake", args.limit)
        return
    if args.command in ("fresh", "resume") and args.budget is not None:
        manager.MAX_COST_USD = args.budget

    if args.command == "fresh":
        cmd_fresh(args.auto, args.crash, make_team(args.claude))
    elif args.command == "resume":
        cmd_resume(args.auto, make_team(args.claude))
    elif args.command == "replay":
        replay(args.job_id, args.from_step)
    elif args.command == "show":
        cmd_show(args.job_id)


if __name__ == "__main__":
    main()
