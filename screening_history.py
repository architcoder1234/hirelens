"""SQLite storage for compact screening history (no raw documents or JD text)."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_DB_PATH = Path(__file__).with_name("data") / "screening_history.sqlite3"


@contextmanager
def _connect(db_path: str | Path = DEFAULT_DB_PATH):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    with _connect(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS screening_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                requirements_json TEXT NOT NULL,
                candidate_count INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS candidate_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL REFERENCES screening_runs(id) ON DELETE CASCADE,
                candidate_label TEXT NOT NULL,
                score REAL,
                components_json TEXT NOT NULL,
                matched_skills_json TEXT NOT NULL,
                not_detected_skills_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS recruiter_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER,
                candidate_label TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        connection.execute("PRAGMA foreign_keys = ON")


def save_screening_run(requirements: dict, results: list[dict], db_path: str | Path = DEFAULT_DB_PATH) -> int:
    """Save derived requirements and candidate evidence; never raw resume text."""
    initialize_database(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO screening_runs (created_at, requirements_json, candidate_count) VALUES (?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), json.dumps(requirements), len(results)),
        )
        run_id = cursor.lastrowid
        for index, result in enumerate(results, start=1):
            connection.execute(
                """INSERT INTO candidate_results
                   (run_id, candidate_label, score, components_json, matched_skills_json, not_detected_skills_json)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    f"Candidate {index}",
                    result.get("score"),
                    json.dumps(result.get("components", {})),
                    json.dumps(result.get("matched_skills", [])),
                    json.dumps(result.get("not_detected_skills", [])),
                ),
            )
        return int(run_id)


def list_recent_runs(limit: int = 10, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict]:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id, created_at, requirements_json, candidate_count FROM screening_runs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [
        {
            "id": row["id"],
            "created_at": row["created_at"],
            "requirements": json.loads(row["requirements_json"]),
            "candidate_count": row["candidate_count"],
        }
        for row in rows
    ]


VALID_DECISIONS = {"Good match", "Not a match", "Needs further review"}


def save_feedback(
    candidate_label: str,
    decision: str,
    reason: str,
    notes: str = "",
    run_id: int | None = None,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> int:
    """Record a recruiter's manual screening decision without altering scoring weights."""
    if decision not in VALID_DECISIONS:
        raise ValueError(f"decision must be one of {sorted(VALID_DECISIONS)}")
    if not isinstance(candidate_label, str) or not candidate_label.strip():
        raise ValueError("candidate_label is required.")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required.")

    initialize_database(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO recruiter_feedback (run_id, candidate_label, decision, reason, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                candidate_label.strip(),
                decision,
                reason.strip(),
                (notes or "").strip(),
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        return int(cursor.lastrowid)


def list_feedback(limit: int = 25, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict]:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            """
            SELECT id, run_id, candidate_label, decision, reason, notes, created_at
            FROM recruiter_feedback
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def feedback_analytics(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, int]:
    """Return simple counts of recorded recruiter decisions (no automatic model retraining)."""
    initialize_database(db_path)
    counts = {"Good match": 0, "Not a match": 0, "Needs further review": 0, "total": 0}
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT decision, COUNT(*) AS cnt FROM recruiter_feedback GROUP BY decision"
        ).fetchall()
    for row in rows:
        if row["decision"] in counts:
            counts[row["decision"]] = int(row["cnt"])
            counts["total"] += int(row["cnt"])
    return counts


def get_run_candidates(run_id: int, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict]:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT candidate_label, score, components_json, matched_skills_json, not_detected_skills_json FROM candidate_results WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()
    return [
        {
            "candidate": row["candidate_label"],
            "score": row["score"],
            "components": json.loads(row["components_json"]),
            "matched_skills": json.loads(row["matched_skills_json"]),
            "not_detected_skills": json.loads(row["not_detected_skills_json"]),
        }
        for row in rows
    ]


VALID_DECISIONS = {"Good match", "Not a match", "Needs further review"}


def save_feedback(
    candidate_label: str,
    decision: str,
    reason: str,
    notes: str = "",
    run_id: int | None = None,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> int:
    """Record a recruiter's manual screening decision without altering scoring weights."""
    if decision not in VALID_DECISIONS:
        raise ValueError(f"decision must be one of {sorted(VALID_DECISIONS)}")
    if not isinstance(candidate_label, str) or not candidate_label.strip():
        raise ValueError("candidate_label is required.")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("reason is required.")

    initialize_database(db_path)
    with _connect(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO recruiter_feedback (run_id, candidate_label, decision, reason, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                candidate_label.strip(),
                decision,
                reason.strip(),
                (notes or "").strip(),
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        return int(cursor.lastrowid)


def list_feedback(limit: int = 25, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict]:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            """
            SELECT id, run_id, candidate_label, decision, reason, notes, created_at
            FROM recruiter_feedback
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def feedback_analytics(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, int]:
    """Return simple counts of recorded recruiter decisions (no automatic model retraining)."""
    initialize_database(db_path)
    counts = {"Good match": 0, "Not a match": 0, "Needs further review": 0, "total": 0}
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT decision, COUNT(*) AS cnt FROM recruiter_feedback GROUP BY decision"
        ).fetchall()
    for row in rows:
        if row["decision"] in counts:
            counts[row["decision"]] = int(row["cnt"])
            counts["total"] += int(row["cnt"])
    return counts
