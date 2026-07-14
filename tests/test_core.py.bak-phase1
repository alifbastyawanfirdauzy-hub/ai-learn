from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.db import LearningDB
from app.engine import LearningEngine
from app.models import Evaluation, Lesson
from app.verifier import SafeVerifier


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        teacher_api_key="test",
        teacher_base_url="https://example.invalid/v1",
        teacher_model="test-model",
        teacher_api_style="responses",
        student_mode="mock",
        hermes_binary="hermes",
        hermes_model=None,
        hermes_provider=None,
        student_api_key=None,
        student_base_url=None,
        student_model=None,
        database_path=tmp_path / "learning.db",
        verify_root=tmp_path / "workspace",
        skills_root=tmp_path / "skills",
        max_attempts=2,
        pass_score=80,
        student_timeout_seconds=30,
        teacher_timeout_seconds=30,
        allowed_commands=("python", "python3"),
        allow_http_verification=False,
        auto_export_skill=False,
    )


class FakeTeacher:
    def create_lesson(self, topic="", level="", round_no=1, total_rounds=1,
                      previous_summary="", verify_root=""):
        return Lesson(
            title="Dasar SEO",
            objective="Menjelaskan perbedaan crawling dan indexing.",
            teaching_material="Crawling adalah penemuan; indexing adalah penyimpanan.",
            question="Apa perbedaannya?",
            expected_points=["crawling", "indexing"],
            practical_task="",
            verification_plan=[],
            rubric=["akurasi"],
        )

    def evaluate(self, lesson, student_answer, verification, pass_score, attempt_no):
        return Evaluation(
            score=90,
            passed=True,
            strengths=["Benar"],
            errors=[],
            correction="",
            next_instruction="",
            confidence="high",
        )


class FakeStudent:
    def answer(self, prompt: str) -> str:
        return "Crawling menemukan halaman; indexing menyimpannya untuk hasil pencarian."


def test_engine_completes(tmp_path: Path):
    settings = make_settings(tmp_path)
    db = LearningDB(settings.database_path)
    db.init()
    engine = LearningEngine(
        settings=settings,
        db=db,
        teacher=FakeTeacher(),
        student=FakeStudent(),
        verifier=SafeVerifier(settings),
        emit=lambda _: None,
    )
    session_id = engine.run("SEO", "beginner", 1)
    detail = db.get_session_detail(session_id)
    assert detail is not None
    assert detail["status"] == "completed"
    assert detail["lessons"][0]["status"] == "passed"


def test_verifier_blocks_escape(tmp_path: Path):
    settings = make_settings(tmp_path)
    verifier = SafeVerifier(settings)
    result = verifier.run([{"type": "file_exists", "path": "../outside.txt"}])
    assert result.passed is False
    assert "Path keluar" in result.checks[0]["detail"]
