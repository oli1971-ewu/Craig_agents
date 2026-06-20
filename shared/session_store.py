"""SQLite session store — conversation memory for Nell & Finn."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "sessions.db"


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    return conn


def _init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            agent TEXT NOT NULL,
            user_id TEXT,
            kb_context TEXT DEFAULT '',
            file_inventory TEXT DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        );
    """)
    conn.commit()


def create_session(agent: str, user_id: Optional[str] = None) -> str:
    sid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO sessions (id, agent, user_id, created_at, updated_at) VALUES (?,?,?,?,?)",
            (sid, agent, user_id or "", now, now),
        )
        conn.commit()
    return sid


def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        return None
    return dict(row)


def append_message(
    session_id: str,
    role: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content, metadata, created_at) VALUES (?,?,?,?,?)",
            (session_id, role, content, json.dumps(metadata or {}), now),
        )
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (now, session_id),
        )
        conn.commit()


def get_history(session_id: str, limit: int = 20) -> List[Dict[str, str]]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def append_kb_context(session_id: str, text: str) -> None:
    session = get_session(session_id)
    if not session:
        return
    existing = session.get("kb_context") or ""
    merged = f"{existing}\n\n{text}".strip() if existing else text
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "UPDATE sessions SET kb_context = ?, updated_at = ? WHERE id = ?",
            (merged[:200000], now, session_id),
        )
        conn.commit()


def update_file_inventory(session_id: str, files: List[Dict[str, Any]]) -> None:
    session = get_session(session_id)
    if not session:
        return
    inv = json.loads(session.get("file_inventory") or "[]")
    inv.extend(files)
    now = datetime.now(timezone.utc).isoformat()
    with _conn() as conn:
        conn.execute(
            "UPDATE sessions SET file_inventory = ?, updated_at = ? WHERE id = ?",
            (json.dumps(inv[-50:]), now, session_id),
        )
        conn.commit()


def get_kb_context(session_id: str) -> str:
    session = get_session(session_id)
    return (session or {}).get("kb_context") or ""
