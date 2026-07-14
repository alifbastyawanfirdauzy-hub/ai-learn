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


def extract_learning_sections(text: str) -> dict[str, list[str]]:
    sections = {"memory": [], "rules": [], "skill_candidates": []}
    current: str | None = None
    aliases = {
        "memory": "memory",
        "rules": "rules",
        "skill_candidates": "skill_candidates",
        "skill candidates": "skill_candidates",
        "skill-candidates": "skill_candidates",
    }
    for raw in text.splitlines():
        line = raw.strip()
        key = aliases.get(line.rstrip(":").lower())
        if key:
            current = key
            continue
        if current and line:
            item = line[2:].strip() if line.startswith("- ") else line
            if item and item.lower() not in {"tidak ada", "none", "n/a", "-"}:
                sections[current].append(item)
    return sections


def export_consolidation_skill(
    *,
    topic: str,
    lesson_title: str,
    consolidation: str,
    skills_root: Path,
) -> Path | None:
    sections = extract_learning_sections(consolidation)
    candidates = sections["skill_candidates"]
    if not candidates:
        return None

    slug = slugify(f"{topic}-{lesson_title}")[:54]
    target = skills_root / f"jeny-auto-{slug}"
    target.mkdir(parents=True, exist_ok=True)
    path = target / "SKILL.md"

    content = [
        "---",
        f"name: jeny-auto-{slug}",
        f"description: Skill candidate tervalidasi dari AI-Learn untuk {topic}: {lesson_title}",
        "version: 0.1.0",
        "author: AI-Learn Teacher Loop",
        "license: MIT",
        "platforms: [linux]",
        "metadata:",
        "  source: ai-learn-phase3",
        "---",
        "",
        f"# {lesson_title}",
        "",
        "> Auto-generated dari consolidation yang lulus Teacher/Verifier. Review berkala tetap disarankan.",
        "",
    ]
    if sections["rules"]:
        content.extend(["## Rules", ""])
        content.extend(f"- {x}" for x in sections["rules"])
        content.append("")
    content.extend(["## Skill Candidates", ""])
    content.extend(f"- {x}" for x in candidates)
    content.append("")
    if sections["memory"]:
        content.extend(["## Memory", ""])
        content.extend(f"- {x}" for x in sections["memory"])
        content.append("")
    content.extend(["## Raw Consolidation", "", consolidation.strip(), ""])

    path.write_text("\n".join(content), encoding="utf-8")
    return path


def append_rules_update(rules_path: Path, *, topic: str, lesson_title: str, consolidation: str) -> bool:
    sections = extract_learning_sections(consolidation)
    rules = sections["rules"]
    if not rules:
        return False
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    existing = rules_path.read_text(encoding="utf-8") if rules_path.exists() else ""
    block_lines = [
        "",
        "<!-- AI-LEARN-RULES:START -->",
        f"## AI-Learn rules — {topic}: {lesson_title}",
        "",
    ]
    for rule in rules:
        if rule not in existing:
            block_lines.append(f"- {rule}")
    block_lines.append("<!-- AI-LEARN-RULES:END -->")
    if len(block_lines) <= 5:
        return False
    with rules_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(block_lines) + "\n")
    return True
