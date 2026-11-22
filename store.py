"""The filing cabinet: every version of every job folder, in SQLite.

We never overwrite. Each save adds a new row (a snapshot), so the full
history of a job stays available: resume from the newest copy, or replay
from any older one.
"""

import sqlite3
from pathlib import Path

from forms import JobState

DB_PATH = Path(__file__).parent / "casefile.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id      TEXT NOT NULL,
    steps_taken INTEGER NOT NULL,
    status      TEXT NOT NULL,
    state_json  TEXT NOT NULL,
    saved_at    TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(SCHEMA)
    return conn


def save(state: JobState) -> None:
    conn = _connect()
    with conn:  # commits at the end of the block
        conn.execute(
            "INSERT INTO snapshots (job_id, steps_taken, status, state_json) VALUES (?, ?, ?, ?)",
            (state.posting.job_id, state.steps_taken, state.status, state.model_dump_json()),
        )
    conn.close()


def load_latest(job_id: str) -> JobState | None:
    """The newest copy of a job's folder, or None if it never started."""
    conn = _connect()
    row = conn.execute(
        "SELECT state_json FROM snapshots WHERE job_id = ? ORDER BY id DESC LIMIT 1",
        (job_id,),
    ).fetchone()
    conn.close()
    return JobState.model_validate_json(row[0]) if row else None


def load_at_step(job_id: str, steps_taken: int) -> JobState | None:
    """The copy saved right after a given step (step 0 = before any work)."""
    conn = _connect()
    row = conn.execute(
        "SELECT state_json FROM snapshots WHERE job_id = ? AND steps_taken = ? ORDER BY id LIMIT 1",
        (job_id, steps_taken),
    ).fetchone()
    conn.close()
    return JobState.model_validate_json(row[0]) if row else None


def count_snapshots(job_id: str) -> int:
    conn = _connect()
    (n,) = conn.execute("SELECT COUNT(*) FROM snapshots WHERE job_id = ?", (job_id,)).fetchone()
    conn.close()
    return n


def reset() -> None:
    """Empty the cabinet (used by a fresh run)."""
    conn = _connect()
    with conn:
        conn.execute("DELETE FROM snapshots")
    conn.close()
