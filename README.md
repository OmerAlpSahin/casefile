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
```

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

## Plan

| Piece | What | Status |
|---|---|---|
| 1 | The office with fake workers: forms, boss, step limit, human gate | done |
| 2 | Save after every step, resume after a crash, replay | done |
| 3 | Claude workers, money budget, early check, job postings | done |
| 4 | 30 postings with known right answers, score the runs, chart cost | next |
