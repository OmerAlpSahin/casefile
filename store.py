"""The filing cabinet: every version of every claim folder, in SQLite.

We never overwrite. Each save adds a new row (a snapshot), so the full
history of a claim stays available: resume from the newest copy, or replay
from any older one.
"""

import sqlite3
from pathlib import Path

from forms import ClaimState

DB_PATH = Path(__file__).parent / "casefile.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id    TEXT NOT NULL,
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


def save(state: ClaimState) -> None:
    conn = _connect()
    with conn:  # commits at the end of the block
        conn.execute(
            "INSERT INTO snapshots (claim_id, steps_taken, status, state_json) VALUES (?, ?, ?, ?)",
            (state.claim.claim_id, state.steps_taken, state.status, state.model_dump_json()),
        )
    conn.close()


def load_latest(claim_id: str) -> ClaimState | None:
    """The newest copy of a claim's folder, or None if it never started."""
    conn = _connect()
    row = conn.execute(
        "SELECT state_json FROM snapshots WHERE claim_id = ? ORDER BY id DESC LIMIT 1",
        (claim_id,),
    ).fetchone()
    conn.close()
    return ClaimState.model_validate_json(row[0]) if row else None


def load_at_step(claim_id: str, steps_taken: int) -> ClaimState | None:
    """The copy saved right after a given step (step 0 = before any work)."""
    conn = _connect()
    row = conn.execute(
        "SELECT state_json FROM snapshots WHERE claim_id = ? AND steps_taken = ? ORDER BY id LIMIT 1",
        (claim_id, steps_taken),
    ).fetchone()
    conn.close()
    return ClaimState.model_validate_json(row[0]) if row else None


def count_snapshots(claim_id: str) -> int:
    conn = _connect()
    (n,) = conn.execute("SELECT COUNT(*) FROM snapshots WHERE claim_id = ?", (claim_id,)).fetchone()
    conn.close()
    return n


def reset() -> None:
    """Empty the cabinet (used by a fresh run)."""
    conn = _connect()
    with conn:
        conn.execute("DELETE FROM snapshots")
    conn.close()
