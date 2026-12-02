"""Tiny SQLite store for past runs and user feedback. Built-in sqlite3, nothing to install."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "research.db"


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS runs (
        id INTEGER PRIMARY KEY,
        created_at TEXT,
        question TEXT,
        result_json TEXT,
        steps INTEGER,
        input_tokens INTEGER,
        output_tokens INTEGER)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY,
        run_id INTEGER REFERENCES runs(id),
        finding_index INTEGER,
        rating TEXT,
        created_at TEXT)""")
    return conn


def save_run(question: str, result: dict, stats: dict) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO runs (created_at, question, result_json, steps, input_tokens, output_tokens)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), question, json.dumps(result),
             stats.get("steps"), stats.get("input_tokens"), stats.get("output_tokens")))
        return cur.lastrowid


def list_runs(limit: int = 20) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT id, created_at, question FROM runs ORDER BY id DESC LIMIT ?",
                         (limit,)).fetchall()
    return [dict(r) for r in rows]


def load_run(run_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["result"] = json.loads(d.pop("result_json"))
    return d


def save_feedback(run_id: int, finding_index: int, rating: str) -> None:
    with _conn() as c:
        c.execute("DELETE FROM feedback WHERE run_id = ? AND finding_index = ?", (run_id, finding_index))
        c.execute("INSERT INTO feedback (run_id, finding_index, rating, created_at) VALUES (?, ?, ?, ?)",
                  (run_id, finding_index, rating, datetime.now().isoformat(timespec="seconds")))


def get_feedback(run_id: int) -> dict[int, str]:
    with _conn() as c:
        rows = c.execute("SELECT finding_index, rating FROM feedback WHERE run_id = ?", (run_id,)).fetchall()
    return {r["finding_index"]: r["rating"] for r in rows}