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
            conn.execute(
                "UPDATE sessions SET status=?, completed_at=? WHERE id=?",
                (status, utc_now(), session_id),
            )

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

    def get_events(self, session_id: str, after_id: int = 0) -> list[dict[str, Any]]:
        with self.connect() as conn:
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
                          COALESCE(AVG(NULLIF(l.best_score, 0)), 0) AS avg_score
                   FROM sessions s
                   LEFT JOIN lessons l ON l.session_id=s.id
                   GROUP BY s.id
                   ORDER BY s.created_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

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
