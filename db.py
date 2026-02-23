"""SQLite connection and initialization utilities."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path("mvp_logs.db")


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create required tables if they do not exist."""
    conn = get_connection()
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                session_id TEXT NOT NULL,
                task_type TEXT NOT NULL,
                user_message TEXT NOT NULL,
                ai_message TEXT NOT NULL,
                tokens_in INTEGER,
                tokens_out INTEGER,
                latency_ms INTEGER,
                dependence_score REAL NOT NULL,
                offloading_score REAL NOT NULL,
                debt_score REAL NOT NULL,
                intervention_level TEXT NOT NULL,
                intervention_reason TEXT NOT NULL
            )
            """
        )
    conn.close()
