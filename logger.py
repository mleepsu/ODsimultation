"""Persistence and export helpers for session logs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from io import StringIO
from typing import Any

import pandas as pd

from db import get_connection


def save_turn_log(payload: dict[str, Any]) -> None:
    """Insert one chat turn log into SQLite."""
    conn = get_connection()
    with conn:
        conn.execute(
            """
            INSERT INTO chat_logs (
                timestamp, session_id, task_type, user_message, ai_message,
                tokens_in, tokens_out, latency_ms,
                dependence_score, offloading_score, debt_score,
                intervention_level, intervention_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["timestamp"],
                payload["session_id"],
                payload["task_type"],
                payload["user_message"],
                payload["ai_message"],
                payload.get("tokens_in"),
                payload.get("tokens_out"),
                payload.get("latency_ms"),
                payload["risk_scores"]["dependence"],
                payload["risk_scores"]["offloading"],
                payload["risk_scores"]["debt"],
                payload["intervention_level"],
                payload["intervention_reason"],
            ),
        )
    conn.close()


def fetch_session_logs(session_id: str) -> pd.DataFrame:
    """Fetch all logs for a session."""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM chat_logs WHERE session_id = ? ORDER BY id",
        conn,
        params=(session_id,),
    )
    conn.close()
    return df


def now_iso() -> str:
    """Current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def export_session_csv(session_id: str) -> bytes:
    """Return CSV bytes for session logs."""
    df = fetch_session_logs(session_id)
    buf = StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def export_session_json(session_id: str) -> bytes:
    """Return JSON bytes for session logs."""
    df = fetch_session_logs(session_id)
    records = df.to_dict(orient="records")
    return json.dumps(records, ensure_ascii=False, indent=2).encode("utf-8")
