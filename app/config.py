from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    def load_dotenv(*args, **kwargs):
        return False


@dataclass(frozen=True)
class Settings:
    teacher_api_key: str
    teacher_base_url: str
    teacher_model: str
    teacher_api_style: str
    teacher_mode: str

    student_mode: str
    hermes_binary: str
    hermes_model: Optional[str]
    hermes_provider: Optional[str]
    student_api_key: Optional[str]
    student_base_url: Optional[str]
    student_model: Optional[str]

    database_path: Path
    verify_root: Path
    skills_root: Path
    max_attempts: int
    pass_score: int
    student_timeout_seconds: int
    teacher_timeout_seconds: int
    allowed_commands: tuple[str, ...]
    allow_http_verification: bool
    auto_export_skill: bool
    max_rounds_per_session: int
    max_batch_topics: int
    max_eval_answer_chars: int
    max_eval_verification_chars: int
    max_previous_summary_chars: int
    max_teaching_material_chars: int
    max_question_chars: int
    max_expected_points: int
    max_rubric_items: int
    max_verification_steps: int
    use_persistent_hermes_session: bool
    hermes_chat_mode: str
    auto_resume_session: bool
    auto_rename_session: bool
    session_idle_timeout_seconds: int
    enable_memory_consolidation: bool
    memory_consolidation_max_chars: int
    cost_control_mode: bool
    memory_consolidation_every_n_lessons: int
    supermemory_store_every_n_lessons: int
    supermemory_verify_every_n_lessons: int
    skill_growth_every_n_lessons: int
    enable_auto_skill_growth: bool
    enable_auto_rules_update: bool
    enable_explicit_supermemory_store: bool
    supermemory_verify_query_chars: int
    critical_question_mode: bool
    lesson_diversity_strict: bool
    rules_path: Path
    knowledge_root: Path

    @classmethod
    def from_env(cls, env_file: str | None = ".env") -> "Settings":
        if env_file:
            load_dotenv(env_file, override=True)

        teacher_api_key = os.getenv("TEACHER_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        allowed = tuple(
            item.strip()
            for item in os.getenv(
                "VERIFY_ALLOWED_COMMANDS",
                "python,python3,pytest,node,npm,pnpm,yarn,git,curl"
            ).split(",")
            if item.strip()
        )

        return cls(
            teacher_api_key=teacher_api_key,
            teacher_base_url=os.getenv("TEACHER_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            teacher_model=os.getenv("TEACHER_MODEL", "gpt-5.2"),
            teacher_api_style=os.getenv("TEACHER_API_STYLE", "responses").lower(),
            teacher_mode=os.getenv("TEACHER_MODE", "compact").lower(),
            student_mode=os.getenv("STUDENT_MODE", "hermes_cli").lower(),
            hermes_binary=os.getenv("HERMES_BINARY", "hermes"),
            hermes_model=os.getenv("HERMES_MODEL") or None,
            hermes_provider=os.getenv("HERMES_PROVIDER") or None,
            student_api_key=os.getenv("STUDENT_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or None,
            student_base_url=(os.getenv("STUDENT_BASE_URL") or "").rstrip("/") or None,
            student_model=os.getenv("STUDENT_MODEL") or os.getenv("HERMES_MODEL") or None,
            database_path=Path(os.getenv("DATABASE_PATH", "./data/learning.db")).expanduser().resolve(),
            verify_root=Path(os.getenv("VERIFY_ROOT", "./workspace")).expanduser().resolve(),
            skills_root=Path(os.getenv("HERMES_SKILLS_ROOT", "~/.hermes/skills")).expanduser().resolve(),
            max_attempts=max(1, int(os.getenv("MAX_ATTEMPTS", "3"))),
            pass_score=max(0, min(100, int(os.getenv("PASS_SCORE", "80")))),
            student_timeout_seconds=max(30, int(os.getenv("STUDENT_TIMEOUT_SECONDS", "900"))),
            teacher_timeout_seconds=max(30, int(os.getenv("TEACHER_TIMEOUT_SECONDS", "180"))),
            allowed_commands=allowed,
            allow_http_verification=os.getenv("ALLOW_HTTP_VERIFICATION", "false").lower() == "true",
            auto_export_skill=os.getenv("AUTO_EXPORT_SKILL", "false").lower() == "true",
            max_rounds_per_session=max(1, int(os.getenv("MAX_ROUNDS_PER_SESSION", "500"))),
            max_batch_topics=max(1, int(os.getenv("MAX_BATCH_TOPICS", "5"))),
            max_eval_answer_chars=max(500, int(os.getenv("MAX_EVAL_ANSWER_CHARS", "2000"))),
            max_eval_verification_chars=max(500, int(os.getenv("MAX_EVAL_VERIFICATION_CHARS", "1000"))),
            max_previous_summary_chars=max(500, int(os.getenv("MAX_PREVIOUS_SUMMARY_CHARS", "2500"))),
            max_teaching_material_chars=max(500, int(os.getenv("MAX_TEACHING_MATERIAL_CHARS", "1200"))),
            max_question_chars=max(500, int(os.getenv("MAX_QUESTION_CHARS", "1200"))),
            max_expected_points=max(3, int(os.getenv("MAX_EXPECTED_POINTS", "6"))),
            max_rubric_items=max(3, int(os.getenv("MAX_RUBRIC_ITEMS", "5"))),
            max_verification_steps=max(1, int(os.getenv("MAX_VERIFICATION_STEPS", "5"))),
            use_persistent_hermes_session=os.getenv("USE_PERSISTENT_HERMES_SESSION", "true").lower() == "true",
            hermes_chat_mode=os.getenv("HERMES_CHAT_MODE", "chat"),
            auto_resume_session=os.getenv("AUTO_RESUME_SESSION", "true").lower() == "true",
            auto_rename_session=os.getenv("AUTO_RENAME_SESSION", "true").lower() == "true",
            session_idle_timeout_seconds=max(0, int(os.getenv("SESSION_IDLE_TIMEOUT_SECONDS", "0"))),
            enable_memory_consolidation=os.getenv("ENABLE_MEMORY_CONSOLIDATION", "true").lower() == "true",
            memory_consolidation_max_chars=max(1000, int(os.getenv("MEMORY_CONSOLIDATION_MAX_CHARS", "3000"))),
            cost_control_mode=os.getenv("COST_CONTROL_MODE", "true").lower() == "true",
            memory_consolidation_every_n_lessons=max(1, int(os.getenv("MEMORY_CONSOLIDATION_EVERY_N_LESSONS", "5"))),
            supermemory_store_every_n_lessons=max(1, int(os.getenv("SUPERMEMORY_STORE_EVERY_N_LESSONS", "5"))),
            supermemory_verify_every_n_lessons=max(1, int(os.getenv("SUPERMEMORY_VERIFY_EVERY_N_LESSONS", "20"))),
            skill_growth_every_n_lessons=max(1, int(os.getenv("SKILL_GROWTH_EVERY_N_LESSONS", "10"))),
            enable_auto_skill_growth=os.getenv("ENABLE_AUTO_SKILL_GROWTH", "true").lower() == "true",
            enable_auto_rules_update=os.getenv("ENABLE_AUTO_RULES_UPDATE", "true").lower() == "true",
            enable_explicit_supermemory_store=os.getenv("ENABLE_EXPLICIT_SUPERMEMORY_STORE", "true").lower() == "true",
            supermemory_verify_query_chars=max(80, int(os.getenv("SUPERMEMORY_VERIFY_QUERY_CHARS", "500"))),
            critical_question_mode=os.getenv("CRITICAL_QUESTION_MODE", "true").lower() == "true",
            lesson_diversity_strict=os.getenv("LESSON_DIVERSITY_STRICT", "true").lower() == "true",
            rules_path=Path(os.getenv("HERMES_RULES_PATH", "./AGENTS.md")).expanduser().resolve(),
            knowledge_root=Path(os.getenv("KNOWLEDGE_ROOT", "./knowledge")).expanduser().resolve(),
        )

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.teacher_api_key:
            errors.append("TEACHER_API_KEY/OPENAI_API_KEY belum diisi.")
        if self.teacher_api_style not in {"responses", "chat"}:
            errors.append("TEACHER_API_STYLE harus 'responses' atau 'chat'.")
        if self.teacher_mode not in {"compact", "balanced", "deep", "exam", "project"}:
            errors.append("TEACHER_MODE harus compact, balanced, deep, exam, atau project.")
        if self.student_mode not in {"hermes_cli", "hermes_library", "openai_compat", "mock"}:
            errors.append(
                "STUDENT_MODE harus hermes_cli, hermes_library, openai_compat, atau mock."
            )
        if self.hermes_chat_mode not in {"chat"}:
            errors.append("HERMES_CHAT_MODE saat ini harus 'chat'.")
        if self.student_mode == "openai_compat":
            if not self.student_api_key:
                errors.append("STUDENT_API_KEY/DEEPSEEK_API_KEY belum diisi.")
            if not self.student_base_url:
                errors.append("STUDENT_BASE_URL belum diisi.")
            if not self.student_model:
                errors.append("STUDENT_MODEL belum diisi.")
        return errors
