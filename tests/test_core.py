from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.db import LearningDB
from app.engine import LearningEngine
from app.models import Evaluation, Lesson
from app.verifier import SafeVerifier
from app.student import parse_hermes_chat_output
from app.skills import extract_learning_sections


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        teacher_api_key="test",
        teacher_base_url="https://example.invalid/v1",
        teacher_model="test-model",
        teacher_api_style="responses",
        teacher_mode="compact",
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
        max_rounds_per_session=20,
        max_batch_topics=5,
        max_eval_answer_chars=20000,
        max_eval_verification_chars=8000,
        max_previous_summary_chars=2500,
        max_teaching_material_chars=1200,
        max_question_chars=1200,
        max_expected_points=6,
        max_rubric_items=5,
        max_verification_steps=5,
        use_persistent_hermes_session=True,
        hermes_chat_mode="chat",
        auto_resume_session=True,
        auto_rename_session=True,
        session_idle_timeout_seconds=0,
        enable_memory_consolidation=False,
        memory_consolidation_max_chars=3000,
        cost_control_mode=True,
        memory_consolidation_every_n_lessons=5,
        supermemory_store_every_n_lessons=5,
        supermemory_verify_every_n_lessons=20,
        skill_growth_every_n_lessons=10,
        enable_auto_skill_growth=False,
        enable_auto_rules_update=False,
        enable_explicit_supermemory_store=False,
        supermemory_verify_query_chars=500,
        critical_question_mode=True,
        lesson_diversity_strict=True,
        rules_path=tmp_path / "AGENTS.md",
        knowledge_root=tmp_path / "knowledge",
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
    session_id = engine.run("SEO", "expert", 1)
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


def test_parse_hermes_chat_create_output():
    raw = """Query:
Halo

Initializing...

Ini jawaban Hermes.

Resume this session with:

Session:
20260711_abc123

Duration:
1.2s

Messages:
2
"""
    parsed = parse_hermes_chat_output(raw)
    assert parsed.session_id == "20260711_abc123"
    assert parsed.message_count == 2
    assert parsed.answer == "Ini jawaban Hermes."


def test_parse_hermes_chat_resume_output():
    raw = """Resumed session

Messages:
4

Jawaban lanjutan yang mengingat konteks.
"""
    parsed = parse_hermes_chat_output(raw)
    assert parsed.session_id is None
    assert parsed.message_count == 4
    assert parsed.answer == "Jawaban lanjutan yang mengingat konteks."



def test_extract_learning_sections():
    text = """MEMORY:
- Jangan klaim file dibuat sebelum dicek.
RULES:
- Untuk tugas artifact, buat file lalu verifikasi.
SKILL_CANDIDATES:
- Debugging artifact verification.
"""
    sections = extract_learning_sections(text)
    assert sections["memory"] == ["Jangan klaim file dibuat sebelum dicek."]
    assert sections["rules"] == ["Untuk tugas artifact, buat file lalu verifikasi."]
    assert sections["skill_candidates"] == ["Debugging artifact verification."]
