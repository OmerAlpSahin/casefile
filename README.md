# Casefile

A personal project for learning multi-agent orchestration.

**The idea in one sentence:** several AI workers, plus one boss program that
decides who works next and when to stop.

The example is a job-posting office. For each posting:

1. **Clerk** reads the posting and fills in the requirements (role, skills, German level).
2. **Early check** (plain code): German C1 or higher? Stop. Nothing found? One retry, then stop.
3. **Investigator** (an agent with tools) checks a made-up candidate's portfolio against each skill.
4. **Reviewer** decides: apply, skip, or send the work back.
5. **A human** approves. Nothing happens without a yes.

The workers never talk to each other. Everything goes through the boss.

## Run it

```
.venv\Scripts\python run.py fresh --auto            # fake workers, free
.venv\Scripts\python run.py fresh --auto --claude   # Claude workers, about $0.13 for all 5
.venv\Scripts\python run.py replay JOB-001          # rerun from the recording, free
.venv\Scripts\python run.py eval                    # score on 30 postings with known answers, free
.venv\Scripts\python run.py eval --claude           # same with Claude, about $0.80
```

## Results

30 made-up postings with known right answers (`eval_postings.py`): tidy ones, plain-prose ones,
nice-to-have skills, German levels, vague postings and one with a hidden instruction aimed at AI screeners.

| Team | Right answers | Missing skills right | Cost |
|---|---|---|---|
| Fake (plain code) | 21/30 | 17/22 | free |
| Claude Opus 5.5 | **30/30** | 21/22 | $0.80 total, $0.027 per posting |

The fake team fails on prose postings and never checks years of experience.
The Claude team's one skills miss: the investigator listed "German (B1)" as a missing skill,
which is not a skill. Fixed afterwards in the boss: it now removes any skill from the
investigator's form that the clerk didn't list (EVAL-08 rerun: right).
Postings stopped by the early check cost about $0.004.

![Cost per posting](results/cost_claude.png)

The Claude team needs `ANTHROPIC_API_KEY` in a `.env` file (see `.env.example`).

## Files

| File | What it is |
|---|---|
| `forms.py` | The forms the workers fill in |
| `manager.py` | The boss: who works next, the early check, when to stop |
| `workers.py` | The fake team and the made-up portfolio |
| `claude_workers.py` | The Claude team |
| `store.py` | Saves the job's folder after every step (SQLite) |
| `replay.py` | Reruns a job from its recorded answers |
| `run.py` | The commands |
| `eval_postings.py` | 30 test postings with their right answers |
| `evaluate.py` | Runs and scores them, writes `results/` |

## Plan

| Piece | What | Status |
|---|---|---|
| 1 | The office with fake workers: forms, boss, step limit, human gate | done |
| 2 | Save after every step, resume after a crash, replay | done |
| 3 | Claude workers, money budget, early check, job postings | done |
| 4 | 30 postings with known right answers, score the runs, chart cost | done |
