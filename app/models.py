from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Lesson:
    title: str
    objective: str
    teaching_material: str
    question: str
    expected_points: list[str] = field(default_factory=list)
    practical_task: str = ""
    verification_plan: list[dict[str, Any]] = field(default_factory=list)
    rubric: list[str] = field(default_factory=list)


@dataclass
class Evaluation:
    score: int
    passed: bool
    strengths: list[str]
    errors: list[str]
    correction: str
    next_instruction: str
    confidence: str = "medium"


@dataclass
class VerificationResult:
    passed: bool
    checks: list[dict[str, Any]]
