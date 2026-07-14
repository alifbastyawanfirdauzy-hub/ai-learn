from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value[:60] or "learned-skill"


def export_session_skill(
    session: dict[str, Any],
    skills_root: Path,
    skill_name: str | None = None,
) -> Path:
    topic = str(session["topic"])
    slug = slugify(skill_name or topic)
    target = skills_root / f"jeny-{slug}"
    target.mkdir(parents=True, exist_ok=True)
    path = target / "SKILL.md"

    passed_lessons = [
        lesson for lesson in session.get("lessons", [])
        if lesson.get("status") == "passed"
    ]
    if not passed_lessons:
        raise ValueError("Tidak ada pelajaran lulus untuk diekspor.")

    sections: list[str] = [
        "---",
        f"name: jeny-{slug}",
        f"description: Pengetahuan dan prosedur tervalidasi untuk {topic}",
        "version: 0.1.0",
        "author: Jeny Teacher Loop",
        "license: MIT",
        "platforms: [linux]",
        "metadata:",
        "  hermes:",
        f"    tags: [Learning, Verified, {slug}]",
        "---",
        "",
        f"# {topic}",
        "",
        "> Skill ini dibuat dari sesi belajar teacher–student dan hanya memuat pelajaran yang lulus evaluasi.",
        "",
        "## Completion Protocol",
        "",
        "1. Jangan mengklaim selesai tanpa bukti.",
        "2. Jalankan pemeriksaan yang relevan.",
        "3. Laporkan kegagalan dan keterbatasan secara jujur.",
        "4. Untuk perubahan nyata, pastikan artifact ada dan test berhasil.",
        "",
    ]

    for lesson in passed_lessons:
        attempts = lesson.get("attempts", [])
        passed_attempts = [a for a in attempts if int(a.get("passed", 0)) == 1]
        best = max(passed_attempts, key=lambda x: int(x.get("score", 0)))
        expected = json.loads(lesson.get("expected_points_json", "[]"))

        sections.extend([
            f"## {lesson['round_no']}. {lesson['title']}",
            "",
            f"**Tujuan:** {lesson['objective']}",
            "",
            "### Materi tervalidasi",
            "",
            lesson["teaching_material"],
            "",
            "### Poin wajib",
            "",
        ])
        sections.extend([f"- {item}" for item in expected])
        sections.extend([
            "",
            "### Contoh jawaban yang lulus",
            "",
            best["student_answer"],
            "",
            f"**Skor:** {best['score']}/100",
            "",
        ])

    path.write_text("\n".join(sections).strip() + "\n", encoding="utf-8")
    return path
