# Casefile

Personal project to learn multi-agent orchestration. An insurance claims office
where each worker is an agent and a manager decides who works next.

```
.venv\Scripts\python run.py fresh                     # run all claims (you answer y/n)
.venv\Scripts\python run.py fresh --auto --crash CLM-002:4
.venv\Scripts\python run.py resume --auto             # continue after the crash
.venv\Scripts\python run.py replay CLM-002            # feed back recorded answers
.venv\Scripts\python run.py show CLM-002
```

Files: `forms.py` (the forms) → `workers.py` (fake team) → `manager.py` (orchestration)
→ `store.py` (SQLite cabinet) → `replay.py` → `run.py` (commands).

## Plan

| Piece | What | Status |
|---|---|---|
| 1 | The office with fake workers: forms, manager, step limit, human gate | done |
| 2 | Save the folder to a database after every step, resume a crashed run, replay an old one | done |
| 3 | Replace the fake workers with Claude, add a money budget per claim | next |
| 4 | 30 made-up claims with known right answers, score the runs, chart cost per claim | |
| later | Add-ons: two customers kept apart, careful memory, two reviewers, late documents | |

## Ideas from piece 1 (say these in your own words)

- **The manager does no work.** It reads the folder, picks the next worker, writes the result back. That is orchestration.
- **The manager here is plain code, not an LLM.** The rule is "whoever's form is still empty goes next". It's predictable and you can test it. An LLM manager is an option for messy tasks, but it costs money on every step and can make bad routing decisions.
- **Forms, not chat.** Workers pass typed forms (pydantic). If a worker returns a broken form, the code catches it right there.
- **Sending work back clears everything after it.** If the clerk redoes the facts, the investigation was based on the old facts, so it is redone too.
- **Every loop needs a way out.** Claim 4 has no invoice, so the clerk and reviewer would loop forever. The step limit stops it and flags it for a person.
- **No payout without a human.** The system only recommends.

## Ideas from piece 2

- **Save after every step, never overwrite.** Each save is a new row. You get the whole history, and any copy can be a starting point.
- **Resume works because the manager only reads the folder.** It doesn't remember anything itself. Give it a half-finished folder and it carries on. That's why it was written this way in piece 1.
- **Save first, then move on.** If the program dies, at most one step is lost.
- **Resume and replay are different things.** Resume does the remaining work for real. Replay does no work: it feeds back the recorded answers and checks the manager decides the same way. With LLM workers, replay costs nothing and gives the same result every time, while a real rerun can give a different answer.
- **Replay catches rule changes.** Lowering the step limit to 5 and replaying CLM-004 prints DIFFERENT ENDING. It's a regression test for the manager.
- **The team is swappable.** The manager only knows three method names (`clerk`, `investigator`, `reviewer`). Fake team, replay team, and in piece 3 the Claude team all plug in the same way.
- **Known gap:** if the program crashes in the middle of a step (after the worker ran, before the save), that step runs again on resume. Fine here. With real side effects, like sending an email, you'd need to make the step safe to repeat ("idempotent").
