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
- Materi harus cukup untuk menjawab, tetapi tetap menuntut pemahaman.
- Buat pertanyaan yang menguji pemahaman, bukan hafalan dangkal.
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
- Pada tahap awal, prioritaskan fondasi dan diagnosis.
- Pada tahap lanjut, tambahkan penerapan dan verifikasi.
- Hapus key yang tidak relevan dari setiap verification step.
"""
        data = self._call_json(prompt)
        return Lesson(
            title=str(data.get("title", f"Pelajaran {round_no}")),
            objective=str(data.get("objective", "")),
            teaching_material=str(data.get("teaching_material", "")),
            question=str(data.get("question", "")),
            expected_points=[str(x) for x in data.get("expected_points", [])],
            practical_task=str(data.get("practical_task", "")),
            verification_plan=list(data.get("verification_plan", [])),
            rubric=[str(x) for x in data.get("rubric", [])],
        )

    def evaluate(
        self,
        lesson: Lesson,
        student_answer: str,
        verification: dict[str, Any],
        pass_score: int,
        attempt_no: int,
    ) -> Evaluation:
        payload = {
            "lesson": {
                "title": lesson.title,
                "objective": lesson.objective,
                "question": lesson.question,
                "expected_points": lesson.expected_points,
                "practical_task": lesson.practical_task,
                "rubric": lesson.rubric,
            },
            "student_answer": student_answer,
            "verification": verification,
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
