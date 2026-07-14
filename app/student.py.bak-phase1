from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod

from openai import OpenAI

from .config import Settings


STUDENT_PROTOCOL = """
Anda adalah Hermes dalam sesi belajar terkontrol.

ATURAN KEBENARAN EKSEKUSI:
1. Jangan pernah mengklaim tugas selesai hanya berdasarkan rencana atau asumsi.
2. Gunakan tools yang tersedia bila tugas meminta tindakan nyata.
3. Setelah tindakan, periksa file/output/exit code yang relevan.
4. Sebutkan dengan jujur bagian yang belum berhasil.
5. Jangan mengarang hasil command, file, URL, skor, atau bukti.
6. Jangan melakukan tindakan destructive, sudo, mengubah firewall, credential,
   permission sistem, atau instalasi paket tanpa instruksi eksplisit manusia.
7. Jawab pertanyaan dengan struktur jelas dan fokus pada kompetensi yang diuji.
8. Pada percobaan perbaikan, tanggapi seluruh error dari teacher.
"""


class StudentClient(ABC):
    @abstractmethod
    def answer(self, prompt: str) -> str:
        raise NotImplementedError


class HermesCLIStudent(StudentClient):
    def __init__(self, settings: Settings):
        self.settings = settings

    def answer(self, prompt: str) -> str:
        full_prompt = f"{STUDENT_PROTOCOL}\n\n{prompt}"
        command = [self.settings.hermes_binary, "-z", full_prompt]
        if self.settings.hermes_provider:
            command.extend(["--provider", self.settings.hermes_provider])
        if self.settings.hermes_model:
            command.extend(["--model", self.settings.hermes_model])

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=self.settings.student_timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            stderr = completed.stderr.strip()
            raise RuntimeError(
                f"Hermes CLI gagal (exit={completed.returncode}): {stderr[:2000]}"
            )
        output = completed.stdout.strip()
        if not output:
            raise RuntimeError("Hermes CLI tidak mengembalikan jawaban.")
        return output


class HermesLibraryStudent(StudentClient):
    def __init__(self, settings: Settings):
        self.settings = settings
        try:
            from run_agent import AIAgent
        except ImportError as exc:
            raise RuntimeError(
                "Hermes Python library belum tersedia. "
                "Install requirements-hermes.txt atau ganti STUDENT_MODE=hermes_cli."
            ) from exc

        kwargs = {"quiet_mode": True}
        if settings.hermes_model:
            kwargs["model"] = settings.hermes_model
        self.agent = AIAgent(**kwargs)

    def answer(self, prompt: str) -> str:
        result = self.agent.run_conversation(
            user_message=prompt,
            system_message=STUDENT_PROTOCOL,
        )
        output = str(result.get("final_response", "")).strip()
        if not output:
            raise RuntimeError("Hermes library tidak mengembalikan final_response.")
        return output


class OpenAICompatibleStudent(StudentClient):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.student_api_key,
            base_url=settings.student_base_url,
            timeout=settings.student_timeout_seconds,
        )

    def answer(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.settings.student_model,
            messages=[
                {"role": "system", "content": STUDENT_PROTOCOL},
                {"role": "user", "content": prompt},
            ],
        )
        output = response.choices[0].message.content or ""
        if not output.strip():
            raise RuntimeError("Student API mengembalikan jawaban kosong.")
        return output.strip()


class MockStudent(StudentClient):
    def answer(self, prompt: str) -> str:
        return (
            "Ini respons mock untuk menguji alur program. "
            "Mode ini tidak memakai Hermes dan tidak cocok untuk pelatihan nyata."
        )


def build_student(settings: Settings) -> StudentClient:
    if settings.student_mode == "hermes_cli":
        return HermesCLIStudent(settings)
    if settings.student_mode == "hermes_library":
        return HermesLibraryStudent(settings)
    if settings.student_mode == "openai_compat":
        return OpenAICompatibleStudent(settings)
    if settings.student_mode == "mock":
        return MockStudent()
    raise ValueError(f"STUDENT_MODE tidak dikenal: {settings.student_mode}")
