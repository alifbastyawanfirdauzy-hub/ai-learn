from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    level TEXT NOT NULL,
    rounds_requested INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    round_no INTEGER NOT NULL,
    title TEXT NOT NULL,
    objective TEXT NOT NULL,
    teaching_material TEXT NOT NULL,
    question TEXT NOT NULL,
    expected_points_json TEXT NOT NULL,
    practical_task TEXT NOT NULL,
    verification_plan_json TEXT NOT NULL,
    rubric_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    best_score INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    UNIQUE(session_id, round_no)
);

CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id INTEGER NOT NULL,
    attempt_no INTEGER NOT NULL,
    student_answer TEXT NOT NULL,
    verification_json TEXT NOT NULL,
    score INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    strengths_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    correction TEXT NOT NULL,
    next_instruction TEXT NOT NULL,
    confidence TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(lesson_id) REFERENCES lessons(id) ON DELETE CASCADE,
    UNIQUE(lesson_id, attempt_no)
);

CREATE INDEX IF NOT EXISTS idx_lessons_session ON lessons(session_id);
CREATE INDEX IF NOT EXISTS idx_attempts_lesson ON attempts(lesson_id);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_events_session_id ON events(session_id, id);

CREATE TABLE IF NOT EXISTS knowledge_modules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,
    content_hash TEXT NOT NULL,
    supermemory_status TEXT NOT NULL DEFAULT 'pending',
    supermemory_verified_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memory_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    category TEXT NOT NULL,
    content TEXT NOT NULL,
    tags_json TEXT NOT NULL DEFAULT '[]',
    supermemory_status TEXT NOT NULL DEFAULT 'pending',
    supermemory_id TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_items_status ON memory_items(supermemory_status, id);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LearningDB:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            self._migrate(conn)

    def _migrate(self, conn: sqlite3.Connection) -> None:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        additions = {
            "hermes_session_id": "TEXT",
            "hermes_session_title": "TEXT",
            "student_provider": "TEXT",
            "student_model": "TEXT",
            "hermes_session_created_at": "TEXT",
            "hermes_session_last_used": "TEXT",
            "hermes_session_status": "TEXT DEFAULT 'none'",
            "hermes_resume_count": "INTEGER DEFAULT 0",
            "hermes_message_count": "INTEGER DEFAULT 0",
            "hermes_recovery_count": "INTEGER DEFAULT 0",
            "memory_sync_status": "TEXT",
            "last_memory_consolidation_at": "TEXT",
        }
        for name, ddl in additions.items():
            if name not in columns:
                conn.execute(f"ALTER TABLE sessions ADD COLUMN {name} {ddl}")

    def update_hermes_session(self, session_id: str, metadata: dict[str, Any]) -> None:
        if not metadata:
            return
        now = utc_now()
        hermes_session_id = metadata.get("hermes_session_id")
        hermes_session_title = metadata.get("hermes_session_title")
        message_count = metadata.get("message_count")
        created = bool(metadata.get("created"))
        resumed = bool(metadata.get("resumed"))
        recovered = bool(metadata.get("recovered"))
        status = "active" if hermes_session_id else metadata.get("hermes_session_status", "none")

        with self.connect() as conn:
            current = conn.execute("SELECT hermes_resume_count, hermes_recovery_count FROM sessions WHERE id=?", (session_id,)).fetchone()
            if not current:
                return
            resume_count = int(current["hermes_resume_count"] or 0) + (1 if resumed else 0)
            recovery_count = int(current["hermes_recovery_count"] or 0) + (1 if recovered else 0)
            conn.execute(
                """UPDATE sessions
                   SET hermes_session_id=COALESCE(?, hermes_session_id),
                       hermes_session_title=COALESCE(?, hermes_session_title),
                       hermes_session_created_at=CASE
                           WHEN ?=1 AND hermes_session_created_at IS NULL THEN ?
                           ELSE hermes_session_created_at
                       END,
                       hermes_session_last_used=?,
                       hermes_session_status=?,
                       hermes_resume_count=?,
                       hermes_message_count=COALESCE(?, hermes_message_count),
                       hermes_recovery_count=?
                   WHERE id=?""",
                (hermes_session_id, hermes_session_title, 1 if created else 0, now, now, status, resume_count, message_count, recovery_count, session_id),
            )

    def create_session(self, session_id: str, topic: str, level: str, rounds: int) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO sessions
                   (id, topic, level, rounds_requested, status, created_at)
                   VALUES (?, ?, ?, ?, 'running', ?)""",
                (session_id, topic, level, rounds, utc_now()),
            )

    def finish_session(self, session_id: str, status: str) -> None:
        with self.connect() as conn:
            completed_at = utc_now() if status not in {'running', 'paused', 'queued'} else None
            conn.execute(
                "UPDATE sessions SET status=?, completed_at=? WHERE id=?",
                (status, completed_at, session_id),
            )

    def pause_session(self, session_id: str) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE sessions SET status='paused' WHERE id=?", (session_id,))

    def mark_session_running(self, session_id: str) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE sessions SET status='running', completed_at=NULL WHERE id=?", (session_id,))

    def next_round_no(self, session_id: str) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COALESCE(MAX(round_no), 0) AS last_round FROM lessons WHERE session_id=?", (session_id,)).fetchone()
            return int(row['last_round'] or 0) + 1

    def add_lesson(self, session_id: str, round_no: int, lesson: Any) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                """INSERT INTO lessons
                   (session_id, round_no, title, objective, teaching_material, question,
                    expected_points_json, practical_task, verification_plan_json,
                    rubric_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
                (
                    session_id,
                    round_no,
                    lesson.title,
                    lesson.objective,
                    lesson.teaching_material,
                    lesson.question,
                    json.dumps(lesson.expected_points, ensure_ascii=False),
                    lesson.practical_task,
                    json.dumps(lesson.verification_plan, ensure_ascii=False),
                    json.dumps(lesson.rubric, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)

    def add_attempt(
        self,
        lesson_id: int,
        attempt_no: int,
        answer: str,
        verification: dict[str, Any],
        evaluation: Any,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO attempts
                   (lesson_id, attempt_no, student_answer, verification_json, score, passed,
                    strengths_json, errors_json, correction, next_instruction,
                    confidence, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    lesson_id,
                    attempt_no,
                    answer,
                    json.dumps(verification, ensure_ascii=False),
                    evaluation.score,
                    1 if evaluation.passed else 0,
                    json.dumps(evaluation.strengths, ensure_ascii=False),
                    json.dumps(evaluation.errors, ensure_ascii=False),
                    evaluation.correction,
                    evaluation.next_instruction,
                    evaluation.confidence,
                    utc_now(),
                ),
            )
            conn.execute(
                """UPDATE lessons
                   SET best_score=MAX(best_score, ?),
                       status=CASE WHEN ?=1 THEN 'passed' ELSE status END
                   WHERE id=?""",
                (evaluation.score, 1 if evaluation.passed else 0, lesson_id),
            )

    def mark_lesson_failed(self, lesson_id: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE lessons SET status='failed' WHERE id=? AND status!='passed'",
                (lesson_id,),
            )


    def add_event(self, session_id: str, event_type: str, actor: str, payload: dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO events(session_id,event_type,actor,payload_json,created_at) VALUES(?,?,?,?,?)",
                (session_id, event_type, actor, json.dumps(payload, ensure_ascii=False), utc_now()),
            )
            return int(cur.lastrowid)

    def get_events(self, session_id: str, after_id: int = 0, limit: int = 0) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if limit > 0 and after_id == 0:
                # Ambil N event terakhir
                rows = conn.execute(
                    "SELECT * FROM events WHERE session_id=? ORDER BY id DESC LIMIT ?",
                    (session_id, limit),
                ).fetchall()
                rows.reverse()
            else:
                rows = conn.execute(
                    "SELECT * FROM events WHERE session_id=? AND id>? ORDER BY id",
                    (session_id, after_id),
                ).fetchall()
            out=[]
            for row in rows:
                item=dict(row)
                item["payload"] = json.loads(item.pop("payload_json"))
                out.append(item)
            return out

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row=conn.execute("SELECT * FROM sessions WHERE id=?",(session_id,)).fetchone()
            return dict(row) if row else None

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT s.*,
                          SUM(CASE WHEN l.status='passed' THEN 1 ELSE 0 END) AS passed_lessons,
                          COUNT(l.id) AS total_lessons,
                          COALESCE(AVG(NULLIF(l.best_score, 0)), 0) AS avg_score,
                          COALESCE(MAX(l.round_no), 0) AS current_round,
                          CASE WHEN s.rounds_requested > 0 THEN ROUND((COALESCE(MAX(l.round_no),0) * 100.0) / s.rounds_requested, 1) ELSE 0 END AS progress_percent,
                          COALESCE(MAX(e.id), 0) AS last_event_id
                   FROM sessions s
                   LEFT JOIN lessons l ON l.session_id=s.id
                   LEFT JOIN events e ON e.session_id=s.id
                   GROUP BY s.id
                   ORDER BY CASE s.status WHEN 'running' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
                            last_event_id DESC,
                            s.created_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def mark_memory_consolidation(self, session_id: str, status: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET memory_sync_status=?, last_memory_consolidation_at=? WHERE id=?",
                (status, utc_now(), session_id),
            )

    def build_recovery_summary(self, session_id: str, max_chars: int = 12000) -> str:
        detail = self.get_session_detail(session_id)
        if not detail:
            return ""
        lines = [
            "RINGKASAN PEMULIHAN SESSION AI-LEARN",
            f"Topik: {detail.get('topic')}",
            f"Level: {detail.get('level')}",
            "",
            "Pelajaran dan hasil sebelumnya:",
        ]
        for lesson in detail.get("lessons", []):
            lines.extend([
                f"- Round {lesson.get('round_no')}: {lesson.get('title')} [{lesson.get('status')}], best_score={lesson.get('best_score')}",
                f"  Tujuan: {lesson.get('objective')}",
            ])
            attempts = lesson.get("attempts", [])[-2:]
            for attempt in attempts:
                try:
                    errors = json.loads(attempt.get("errors_json") or "[]")
                except json.JSONDecodeError:
                    errors = []
                lines.append(
                    f"  Attempt {attempt.get('attempt_no')}: score={attempt.get('score')}, passed={attempt.get('passed')}, errors={errors[:3]}"
                )
                correction = (attempt.get("correction") or "").strip()
                if correction:
                    lines.append(f"  Koreksi: {correction[:600]}")
        text = "\n".join(lines)
        return text[-max_chars:]

    def add_memory_item(self, source: str, category: str, content: str, tags: list[str] | None = None) -> int:
        with self.connect() as conn:
            now=utc_now()
            cur=conn.execute(
                """INSERT INTO memory_items(source,category,content,tags_json,created_at,updated_at)
                   VALUES(?,?,?,?,?,?)""",
                (source, category, content, json.dumps(tags or [], ensure_ascii=False), now, now),
            )
            return int(cur.lastrowid)

    def update_memory_item_status(self, item_id: int, status: str, error: str | None = None, supermemory_id: str | None = None) -> None:
        with self.connect() as conn:
            conn.execute(
                """UPDATE memory_items
                   SET supermemory_status=?, last_error=?, supermemory_id=COALESCE(?, supermemory_id),
                       retry_count=retry_count + CASE WHEN ?='failed' THEN 1 ELSE 0 END, updated_at=?
                   WHERE id=?""",
                (status, error, supermemory_id, status, utc_now(), item_id),
            )

    def list_memory_items(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows=conn.execute("SELECT * FROM memory_items ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def pending_memory_items(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows=conn.execute("SELECT * FROM memory_items WHERE supermemory_status IN ('pending','failed') ORDER BY id LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def search_memory_items(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        with self.connect() as conn:
            like=f"%{query}%"
            rows=conn.execute("SELECT * FROM memory_items WHERE content LIKE ? OR category LIKE ? OR tags_json LIKE ? ORDER BY id DESC LIMIT ?", (like, like, like, limit)).fetchall()
            return [dict(r) for r in rows]

    def upsert_knowledge_module(self, title: str, category: str, path: str, content_hash: str) -> None:
        with self.connect() as conn:
            now=utc_now()
            conn.execute(
                """INSERT INTO knowledge_modules(title,category,path,content_hash,created_at,updated_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(path) DO UPDATE SET
                     title=excluded.title, category=excluded.category, content_hash=excluded.content_hash, updated_at=excluded.updated_at""",
                (title, category, path, content_hash, now, now),
            )

    def update_knowledge_status(self, path: str, status: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE knowledge_modules SET supermemory_status=?, supermemory_verified_at=?, updated_at=? WHERE path=?",
                (status, utc_now() if status == 'verified' else None, utc_now(), path),
            )

    def list_knowledge_modules(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows=conn.execute("SELECT * FROM knowledge_modules ORDER BY category,title").fetchall()
            return [dict(r) for r in rows]

    def get_dashboard_stats(self) -> dict[str, Any]:
        with self.connect() as conn:
            overview = conn.execute(
                """SELECT
                       COUNT(*) AS total_sessions,
                       SUM(CASE WHEN status='running' THEN 1 ELSE 0 END) AS running_sessions,
                       SUM(CASE WHEN status LIKE 'completed%' THEN 1 ELSE 0 END) AS completed_sessions,
                       SUM(CASE WHEN memory_sync_status='supermemory_verified' THEN 1 ELSE 0 END) AS supermemory_verified_sessions
                   FROM sessions"""
            ).fetchone()
            event_counts = conn.execute(
                """SELECT event_type, COUNT(*) AS count
                   FROM events
                   WHERE event_type IN (
                     'student_session_created','student_session_resumed','student_session_recovered',
                     'memory_consolidation_completed','memory_consolidation_failed',
                     'supermemory_store_verified','supermemory_store_unverified','supermemory_store_failed',
                     'skill_created','skill_creation_failed','rule_updated','rule_update_failed'
                   )
                   GROUP BY event_type"""
            ).fetchall()
            failures = conn.execute(
                """SELECT e.id,e.session_id,s.topic,e.event_type,e.payload_json,e.created_at
                   FROM events e JOIN sessions s ON s.id=e.session_id
                   WHERE e.event_type IN ('evaluation','verification','session_error','supermemory_store_failed','skill_creation_failed','rule_update_failed')
                   ORDER BY e.id DESC LIMIT 20"""
            ).fetchall()
            recent_scores = conn.execute(
                """SELECT s.topic,l.round_no,l.title,a.attempt_no,a.score,a.passed,a.created_at
                   FROM attempts a
                   JOIN lessons l ON l.id=a.lesson_id
                   JOIN sessions s ON s.id=l.session_id
                   ORDER BY a.id DESC LIMIT 30"""
            ).fetchall()
            memory_counts = conn.execute("SELECT supermemory_status, COUNT(*) AS count FROM memory_items GROUP BY supermemory_status").fetchall()
            return {
                "overview": dict(overview) if overview else {},
                "event_counts": {row["event_type"]: row["count"] for row in event_counts},
                "memory_counts": {row["supermemory_status"]: row["count"] for row in memory_counts},
                "failures": [dict(row) | {"payload": json.loads(row["payload_json"])} for row in failures],
                "recent_scores": [dict(row) for row in recent_scores],
            }

    def get_session_detail(self, session_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            session = conn.execute(
                "SELECT * FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            if not session:
                return None

            lessons = conn.execute(
                "SELECT * FROM lessons WHERE session_id=? ORDER BY round_no",
                (session_id,),
            ).fetchall()

            result = dict(session)
            result["lessons"] = []
            for lesson in lessons:
                lesson_dict = dict(lesson)
                attempts = conn.execute(
                    "SELECT * FROM attempts WHERE lesson_id=? ORDER BY attempt_no",
                    (lesson["id"],),
                ).fetchall()
                lesson_dict["attempts"] = [dict(item) for item in attempts]
                result["lessons"].append(lesson_dict)
            return result
