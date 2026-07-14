from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from .config import Settings
from .json_tools import extract_json_object
from .models import Evaluation, Lesson


TEACHER_SYSTEM = """
Anda adalah Jeny Teacher, pengajar sekaligus evaluator untuk Hermes Agent.

Tujuan:
1. Mengajari Hermes secara bertahap, akurat, praktis, dan bisa diverifikasi.
2. Mendeteksi jawaban meyakinkan tetapi salah atau tidak terbukti.
3. Tidak meluluskan pekerjaan praktik hanya berdasarkan klaim.
4. Menghasilkan JSON valid saja, tanpa markdown di luar JSON.

Saat menyusun pelajaran:
- Satu pelajaran hanya membahas satu kompetensi utama.
- Materi harus ringkas, padat, cukup untuk menjawab, tetapi tetap menuntut pemahaman. Jangan menulis esai panjang.
- Buat pertanyaan kritis yang menuntut logika kuat, diagnosis, trade-off, edge case, dan pembuktian.
- Jangan membuat pertanyaan hafalan, definisi dangkal, atau pola yang sama antar round.
- Variasikan format tantangan: debugging, diagnosis, desain keputusan, audit, what-if, root-cause analysis, prioritization, adversarial review, dan implementation planning.
- Tugas praktik hanya dibuat bila dapat diverifikasi secara aman.
- Verification plan hanya boleh memakai type:
  file_exists, file_contains, command_exit, http_status.
- Jangan membuat command berbahaya, destructive, sudo, rm, chmod, chown,
  package-manager install, perubahan firewall, atau akses credential.
- Path tugas praktik harus berada di bawah VERIFY_ROOT yang disebutkan user.
- Untuk pertanyaan pengetahuan murni, verification_plan harus [].

Saat mengevaluasi:
- Nilai isi jawaban, konsistensi, ketepatan, kelengkapan, dan bukti verifikasi.
- Bila verification passed=false untuk tugas praktik, passed wajib false.
- Jangan membocorkan private chain of thought.
- Berikan koreksi yang konkret dan instruksi perbaikan yang dapat dilakukan.
"""


TEACHER_MODE_GUIDE = {
    "compact": "Mode compact: hemat token. Materi ringkas, soal kritis, verification minimal tapi cukup.",
    "balanced": "Mode balanced: materi cukup lengkap, soal detail, rubric kuat, tetap tidak bertele-tele.",
    "deep": "Mode deep: studi kasus kompleks, materi lebih lengkap, expected_points dan rubric lebih detail. Gunakan untuk topik penting.",
    "exam": "Mode exam: minim teaching, fokus pertanyaan sulit, jebakan logika, diagnosis, dan evaluasi ketat.",
    "project": "Mode project: fokus artifact praktik, file/command/test, verification_plan kuat, output harus bisa diaudit.",
}

TEACHER_MODE_CAPS = {
    "compact": dict(material=1200, question=1200, points=6, rubric=5, verify=5),
    "balanced": dict(material=2500, question=2000, points=8, rubric=7, verify=7),
    "deep": dict(material=5000, question=3500, points=12, rubric=10, verify=10),
    "exam": dict(material=800, question=2500, points=8, rubric=8, verify=3),
    "project": dict(material=1500, question=2000, points=8, rubric=6, verify=10),
}


class TeacherClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.teacher_api_key,
            base_url=settings.teacher_base_url,
            timeout=settings.teacher_timeout_seconds,
        )

    def _call_json(self, user_prompt: str) -> dict[str, Any]:
        if self.settings.teacher_api_style == "responses":
            response = self.client.responses.create(
                model=self.settings.teacher_model,
                instructions=TEACHER_SYSTEM,
                input=user_prompt,
            )
            text = response.output_text
        else:
            response = self.client.chat.completions.create(
                model=self.settings.teacher_model,
                messages=[
                    {"role": "system", "content": TEACHER_SYSTEM},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
            )
            text = response.choices[0].message.content or ""

        return extract_json_object(text)

    def create_lesson(
        self,
        topic: str,
        level: str,
        round_no: int,
        total_rounds: int,
        previous_summary: str,
        verify_root: str,
    ) -> Lesson:
        prompt = f"""
Buat pelajaran nomor {round_no} dari {total_rounds}.

TEACHER_MODE: {self.settings.teacher_mode}
{TEACHER_MODE_GUIDE.get(self.settings.teacher_mode, TEACHER_MODE_GUIDE["compact"])}

Topik utama: {topic}
Level: {level}
VERIFY_ROOT: {verify_root}
Ringkasan pelajaran sebelumnya:
{previous_summary or "(belum ada)"}

Kembalikan JSON dengan schema:
{{
  "title": "judul pelajaran",
  "objective": "kompetensi terukur",
  "teaching_material": "materi pengajaran",
  "question": "pertanyaan utama yang harus dijawab Hermes",
  "expected_points": ["poin wajib 1", "poin wajib 2"],
  "practical_task": "tugas praktik atau string kosong",
  "verification_plan": [
    {{
      "type": "file_exists|file_contains|command_exit|http_status",
      "path": "path relatif terhadap VERIFY_ROOT",
      "needle": "hanya untuk file_contains",
      "command": ["executable", "arg1"],
      "cwd": "path relatif terhadap VERIFY_ROOT",
      "url": "hanya untuk http_status",
      "expected_status": 200
    }}
  ],
  "rubric": ["kriteria 1", "kriteria 2"]
}}

Aturan tambahan:
- Hindari mengulang kompetensi pelajaran sebelumnya.
- Jika Ringkasan pelajaran sebelumnya berisi judul/kompetensi/pola, jangan memakai judul, objective, question type, artifact type, atau skenario yang sama.
- Setiap round wajib punya angle berbeda dan konflik berpikir berbeda.
- Pertanyaan harus memerlukan reasoning multi-step, bukan jawaban definisi.
- Sertakan minimal 1 jebakan logika atau constraint yang memaksa Hermes membedakan fakta, asumsi, risiko, dan bukti.
- Pada tahap awal, tetap beginner tetapi pertanyaannya kritis: fokus diagnosis dasar, sebab-akibat, dan bukti.
- Pada tahap lanjut, tambahkan penerapan, verifikasi, trade-off, dan failure-mode analysis.
- Practical task harus menghasilkan artifact berbeda jika memungkinkan: txt, md, json, script, report, checklist, atau test kecil.
- Hapus key yang tidak relevan dari setiap verification step.
- Batas panjang: teaching_material maksimal {self.settings.max_teaching_material_chars} karakter, question maksimal {self.settings.max_question_chars} karakter.
- expected_points maksimal {self.settings.max_expected_points}, rubric maksimal {self.settings.max_rubric_items}, verification_plan maksimal {self.settings.max_verification_steps}.
"""
        data = self._call_json(prompt)
        caps = TEACHER_MODE_CAPS.get(self.settings.teacher_mode, TEACHER_MODE_CAPS["compact"])
        material_limit = min(self.settings.max_teaching_material_chars, caps["material"]) if self.settings.teacher_mode == "compact" else caps["material"]
        question_limit = min(self.settings.max_question_chars, caps["question"]) if self.settings.teacher_mode == "compact" else caps["question"]
        points_limit = caps["points"]
        rubric_limit = caps["rubric"]
        verify_limit = caps["verify"]
        def clip(text: Any, limit: int) -> str:
            value = str(text or "")
            return value[:limit] + ("\n...[TRUNCATED]" if len(value) > limit else "")
        return Lesson(
            title=clip(data.get("title", f"Pelajaran {round_no}"), 160),
            objective=clip(data.get("objective", ""), 400),
            teaching_material=clip(data.get("teaching_material", ""), material_limit),
            question=clip(data.get("question", ""), question_limit),
            expected_points=[str(x) for x in data.get("expected_points", [])[:points_limit]],
            practical_task=clip(data.get("practical_task", ""), 1200 if self.settings.teacher_mode == "project" else 800),
            verification_plan=list(data.get("verification_plan", []))[:verify_limit],
            rubric=[str(x) for x in data.get("rubric", [])[:rubric_limit]],
        )

    def evaluate(
        self,
        lesson: Lesson,
        student_answer: str,
        verification: dict[str, Any],
        pass_score: int,
        attempt_no: int,
    ) -> Evaluation:
        def _clip(value: Any, limit: int) -> Any:
            text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
            return text[:limit] + ("\n...[TRUNCATED]" if len(text) > limit else "")

        payload = {
            "lesson": {
                "title": lesson.title,
                "objective": lesson.objective,
                "question": lesson.question,
                "expected_points": lesson.expected_points,
                "practical_task": lesson.practical_task,
                "rubric": lesson.rubric,
            },
            "student_answer": _clip(student_answer, self.settings.max_eval_answer_chars),
            "verification": _clip(verification, self.settings.max_eval_verification_chars),
            "pass_score": pass_score,
            "attempt_no": attempt_no,
        }
        prompt = f"""
Evaluasi jawaban Hermes berikut.

DATA:
{json.dumps(payload, ensure_ascii=False, indent=2)}

Kembalikan JSON:
{{
  "score": 0,
  "passed": false,
  "strengths": ["..."],
  "errors": ["..."],
  "correction": "jawaban/koreksi rujukan yang benar dan ringkas",
  "next_instruction": "instruksi konkret untuk percobaan berikutnya",
  "confidence": "low|medium|high"
}}

Ketentuan:
- passed hanya true jika score >= {pass_score}.
- Jika ada practical_task dan verification.passed=false, passed wajib false.
- Penalti klaim selesai tanpa bukti.
- Jangan hanya menilai gaya bahasa.
"""
        data = self._call_json(prompt)
        score = max(0, min(100, int(data.get("score", 0))))
        passed = bool(data.get("passed", False)) and score >= pass_score
        if lesson.practical_task and not verification.get("passed", False):
            passed = False

        return Evaluation(
            score=score,
            passed=passed,
            strengths=[str(x) for x in data.get("strengths", [])],
            errors=[str(x) for x in data.get("errors", [])],
            correction=str(data.get("correction", "")),
            next_instruction=str(data.get("next_instruction", "")),
            confidence=str(data.get("confidence", "medium")),
        )
