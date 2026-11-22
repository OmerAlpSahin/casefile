"""Piece 4: test the office on 30 postings whose right answers we already know.

For each posting: run the office (no human, nothing saved), read what it decided,
and compare it with the right answer. Then print a score card, write a CSV,
and (for the Claude team) draw a chart of what each posting cost.

    python run.py eval              # fake team, free
    python run.py eval --claude     # Claude team, about $1 for all 30
"""

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from eval_postings import CASES, Case
from forms import JobState
from manager import run_job

RESULTS = Path("results")


def answer_of(state: JobState) -> str:
    """Turn the office's final state into one of the four answers."""
    if state.status == "waiting_for_human":
        return {"recommend_apply": "apply", "recommend_skip": "skip"}[state.review.verdict]
    reason = state.stop_reason or ""
    if reason.startswith("Hard blocker"):
        return "blocker"
    if "Ask the recruiter" in reason:
        return "ask_recruiter"
    return "error"  # step limit, budget, a worker failed...


def skills_right(case: Case, state: JobState) -> bool | None:
    """Did the investigator report exactly the right missing skills?
    None = not checked (this posting should never reach the investigator)."""
    if case.expected not in ("apply", "skip"):
        return None
    if state.match is None:
        return False
    got = {s.lower() for s in state.match.missing_skills}
    return got == {s.lower() for s in case.expected_missing}


def run_case(case: Case, make_team) -> dict:
    state = run_job(JobState(posting=case.posting), workers=make_team())  # a fresh team per posting
    got = answer_of(state)
    return {
        "job_id": case.posting.job_id,
        "expected": case.expected,
        "got": got,
        "right": got == case.expected,
        "skills_right": skills_right(case, state),
        "missing_skills": ", ".join(state.match.missing_skills) if state.match else "",
        "required_skills": ", ".join(state.requirements.must_have_skills) if state.requirements else "",
        "steps": state.steps_taken,
        "cost_usd": round(state.cost_usd, 4),
        "why": case.why,
        "detail": state.stop_reason or (state.review.reason if state.review else ""),
    }


def evaluate(make_team, team_name: str, limit: int | None = None, parallel: int = 5) -> list[dict]:
    cases = CASES[:limit] if limit else CASES
    print(f"Running {len(cases)} postings with the {team_name} team...\n")
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        rows = list(pool.map(lambda c: run_case(c, make_team), cases))

    print_scorecard(rows)
    RESULTS.mkdir(exist_ok=True)
    csv_path = RESULTS / f"eval_{team_name}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {csv_path}")

    if any(r["cost_usd"] > 0 for r in rows):
        chart_path = RESULTS / f"cost_{team_name}.png"
        draw_cost_chart(rows, team_name, chart_path)
        print(f"Saved {chart_path}")
    return rows


def print_scorecard(rows: list[dict]) -> None:
    for r in rows:
        mark = "ok   " if r["right"] else "WRONG"
        skills = {True: "", False: "  (missing skills wrong)", None: ""}[r["skills_right"]]
        print(f"  {r['job_id']}  {mark}  expected {r['expected']:<13} got {r['got']:<13}"
              f" {r['steps']} steps  ${r['cost_usd']:.4f}{skills}")
        if not r["right"]:
            print(f"           why it should be {r['expected']}: {r['why']}")
            print(f"           what the office said: {r['detail']}")

    right = sum(r["right"] for r in rows)
    checked = [r for r in rows if r["skills_right"] is not None]
    skills_ok = sum(bool(r["skills_right"]) for r in checked)
    total = sum(r["cost_usd"] for r in rows)
    print(f"\n  RIGHT ANSWERS:         {right}/{len(rows)}")
    print(f"  MISSING SKILLS RIGHT:  {skills_ok}/{len(checked)}")
    print(f"  TOTAL COST:            ${total:.4f}  (average ${total / len(rows):.4f} per posting)")


def draw_cost_chart(rows: list[dict], team_name: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")  # draw to a file, no window
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    ink, muted, grid, surface = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb"
    good, critical = "#0ca30c", "#d03b3b"

    labels = [r["job_id"].replace("EVAL-", "") for r in rows]
    cents = [r["cost_usd"] * 100 for r in rows]
    colors = [good if r["right"] else critical for r in rows]
    hatches = ["" if r["right"] else "///" for r in rows]  # wrong answers also get stripes

    fig, ax = plt.subplots(figsize=(11, 4.2), facecolor=surface)
    ax.set_facecolor(surface)
    bars = ax.bar(labels, cents, color=colors, width=0.7, edgecolor=surface, linewidth=2)
    for bar, hatch in zip(bars, hatches):
        bar.set_hatch(hatch)

    right = sum(r["right"] for r in rows)
    total = sum(r["cost_usd"] for r in rows)
    ax.set_title(f"{team_name.capitalize()} team: cost per posting  "
                 f"({right}/{len(rows)} right, ${total:.2f} total)", loc="left", color=ink, fontsize=12)
    ax.set_xlabel("posting (EVAL-##)", color=muted)
    ax.set_ylabel("cost (US cents)", color=muted)
    ax.tick_params(colors=muted, labelsize=9)
    ax.grid(axis="y", color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(grid)

    ax.legend(handles=[Patch(facecolor=good, label="right answer"),
                       Patch(facecolor=critical, hatch="///", edgecolor=surface, label="wrong answer")],
              frameon=False, loc="upper right", labelcolor=ink)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
