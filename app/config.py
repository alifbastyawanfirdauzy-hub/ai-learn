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

    @classmethod
    def from_env(cls, env_file: str | None = ".env") -> "Settings":
        if env_file:
            load_dotenv(env_file)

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
        )

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.teacher_api_key:
            errors.append("TEACHER_API_KEY/OPENAI_API_KEY belum diisi.")
        if self.teacher_api_style not in {"responses", "chat"}:
            errors.append("TEACHER_API_STYLE harus 'responses' atau 'chat'.")
        if self.student_mode not in {"hermes_cli", "hermes_library", "openai_compat", "mock"}:
            errors.append(
                "STUDENT_MODE harus hermes_cli, hermes_library, openai_compat, atau mock."
            )
        if self.student_mode == "openai_compat":
            if not self.student_api_key:
                errors.append("STUDENT_API_KEY/DEEPSEEK_API_KEY belum diisi.")
            if not self.student_base_url:
                errors.append("STUDENT_BASE_URL belum diisi.")
            if not self.student_model:
                errors.append("STUDENT_MODEL belum diisi.")
        return errors
