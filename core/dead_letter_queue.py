"""
MedFlow AI - Dead Letter Queue (DLQ)
=====================================
SQLite-backed storage for tasks that fail repeatedly during workflow execution.
Captures failure traces, correlation scopes, and original payloads to enable
asynchronous reprocessing and manual administrative review.
"""

import json
import logging
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)

_DLQ_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "dlq.db",
)

class DLQRecord(BaseModel):
    task_id: str
    capability: str
    correlation_id: str
    payload: Dict[str, Any]
    error_message: str
    logged_at: float
    status: str = "pending" # "pending" or "resolved"

def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_DLQ_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS dead_letters (
            task_id TEXT PRIMARY KEY,
            capability TEXT,
            correlation_id TEXT,
            payload TEXT,
            error_message TEXT,
            logged_at REAL,
            status TEXT
        )
    """)
    conn.commit()

class DeadLetterQueue:
    _instance: Optional["DeadLetterQueue"] = None

    def __init__(self):
        conn = _get_conn()
        try:
            _ensure_schema(conn)
        finally:
            conn.close()

    @classmethod
    def get_instance(cls) -> "DeadLetterQueue":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def push(
        self,
        task_id: str,
        capability: str,
        correlation_id: str,
        payload: Dict[str, Any],
        error_message: str,
    ) -> None:
        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO dead_letters
                (task_id, capability, correlation_id, payload, error_message, logged_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id, capability, correlation_id, json.dumps(payload),
                    error_message, time.time(), "pending"
                )
            )
            conn.commit()
            logger.info(f"[DLQ] Captured failed task: {task_id} ({capability})")
        finally:
            conn.close()

    def get_pending(self) -> List[DLQRecord]:
        conn = _get_conn()
        try:
            rows = conn.execute("SELECT * FROM dead_letters WHERE status = 'pending'").fetchall()
        finally:
            conn.close()
            
        return [
            DLQRecord(
                task_id=r["task_id"],
                capability=r["capability"],
                correlation_id=r["correlation_id"],
                payload=json.loads(r["payload"] or "{}"),
                error_message=r["error_message"],
                logged_at=r["logged_at"],
                status=r["status"],
            ) for r in rows
        ]

    def resolve(self, task_id: str) -> None:
        conn = _get_conn()
        try:
            conn.execute("UPDATE dead_letters SET status = 'resolved' WHERE task_id = ?", (task_id,))
            conn.commit()
        finally:
            conn.close()

dlq = DeadLetterQueue.get_instance()
