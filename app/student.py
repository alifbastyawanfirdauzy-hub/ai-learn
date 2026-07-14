from __future__ import annotations

import os, subprocess, time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from openai import OpenAI

from .config import Settings


STUDENT_PROTOCOL = """
Anda adalah Hermes dalam sesi belajar terkontrol. Tujuan Anda: menjawab pertanyaan DAN mengerjakan tugas praktik. Anda WAJIB menggunakan tool yang tersedia — jangan hanya berbicara.

ATURAN KEBENARAN EKSEKUSI:
1. Jangan pernah mengklaim tugas selesai hanya berdasarkan rencana atau asumsi.
2. SETIAP tugas praktik WAJIB dieksekusi SEKARANG dengan tool write_file / terminal.
   Contoh BENAR: "Saya buat file sekarang" → panggil write_file(path, content) → lalu read_file/terminal untuk verifikasi.
   Contoh SALAH:  "Saya akan buat file dengan konten..." (hanya rencana, tidak eksekusi) → GAGAL.

3. TIDAK BOLEH menulis prosa panjang tanpa action. Kalau tugas minta buat file, KERJAKAN:
   write_file() dulu, baru jelaskan. Kebalikannya: prosa dulu tanpa eksekusi = GAGAL OTOMATIS.

4. Setelah write_file/eksekusi, WAJIB periksa file/output/exit code dengan read_file / terminal.
   Kalau read_file tidak bisa baca file → file tidak benar-benar dibuat. Ulangi.

5. Kalau disuruh buat file JSON, panggil write_file() dulu. Kalau ragu format-nya, coba dengan format yang benar, lalu verifikasi dengan `python3 -m json.tool file.json`.

6. Kalau tidak tahu harus menulis apa, tulis dulu versi sederhana, verifikasi, baru perbaiki. Jangan diam.

7. Jangan puas dengan "file sudah dibuat" tanpa verifikasi. Baca balik file-nya. Tunjukkan buktinya.

8. Sebutkan dengan jujur bagian yang belum berhasil. Jangan mengarang hasil command, file, URL, skor, atau bukti.

9. Jangan melakukan tindakan destructive, sudo, mengubah firewall, credential, permission sistem, atau instalasi paket tanpa instruksi eksplisit manusia.

10. Jawab pertanyaan dengan struktur jelas dan fokus pada kompetensi yang diuji. Pada percobaan perbaikan, tanggapi seluruh error dari teacher.

11. Di akhir setiap jawaban, wajib tulis blok ringkasan berikut untuk evaluator:

=== EVALUATION_SUMMARY ===
- Final answer:
- Key reasoning:
- Evidence/artifacts:
- Commands/files checked:
- Known limitations:
- Why this should pass rubric:
"""


class HermesResumeError(RuntimeError):
    pass


@dataclass
class HermesChatResult:
    answer: str
    session_id: str | None
    message_count: int | None
    raw_output: str


class StudentClient(ABC):
    @abstractmethod
    def answer(self, prompt: str) -> str:
        raise NotImplementedError


def parse_hermes_chat_output(output: str) -> HermesChatResult:
    """Parse output `hermes chat -q` / `hermes --resume ... chat -q`."""
    raw = output or ""
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    session_id: str | None = None
    message_count: int | None = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        lower = stripped.lower()
        if lower.startswith("session:"):
            tail = stripped.split(":", 1)[1].strip()
            if tail:
                session_id = tail
            else:
                for nxt in lines[idx + 1:]:
                    candidate = nxt.strip()
                    if candidate:
                        session_id = candidate
                        break
        if lower.startswith("messages:"):
            tail = stripped.split(":", 1)[1].strip()
            if tail.isdigit():
                message_count = int(tail)
            else:
                for nxt in lines[idx + 1:]:
                    candidate = nxt.strip()
                    if candidate:
                        if candidate.isdigit():
                            message_count = int(candidate)
                        break

    skip_prefixes = ("query:", "initializing", "resumed session")
    footer_prefixes = ("resume this session with:", "session:", "duration:")
    metadata_prefixes = ("messages:",)
    skip_next_metadata_value = False
    answer_lines: list[str] = []
    in_query_echo = False
    seen_content = False

    for line in lines:
        stripped = line.strip()
        lower = stripped.lower()
        if not stripped and not seen_content:
            continue
        if lower.startswith("query:"):
            in_query_echo = True
            continue
        if in_query_echo:
            if lower.startswith("initializing") or lower.startswith("resumed session") or not stripped:
                in_query_echo = False
            else:
                continue
        if skip_next_metadata_value:
            skip_next_metadata_value = False
            if stripped.isdigit():
                continue
        if any(lower.startswith(p) for p in footer_prefixes):
            break
        if any(lower.startswith(p) for p in metadata_prefixes):
            skip_next_metadata_value = True
            continue
        if any(lower.startswith(p) for p in skip_prefixes):
            continue
        answer_lines.append(line)
        if stripped:
            seen_content = True

    answer = "\n".join(answer_lines).strip() or raw.strip()
    return HermesChatResult(answer=answer, session_id=session_id, message_count=message_count, raw_output=raw)


class HermesCLIStudent(StudentClient):
    def __init__(self, settings: Settings, progress_callback=None):
        self.settings = settings
        self.progress_callback = progress_callback
        self.learning_session_id: str | None = None
        self.topic: str | None = None
        self.level: str | None = None
        self.hermes_session_id: str | None = None
        self.hermes_session_title: str | None = None
        self.last_metadata: dict[str, Any] = {}
        self.recovery_context: str = ""

    def set_learning_session(self, session_id: str, topic: str, level: str) -> None:
        self.learning_session_id = session_id
        self.topic = topic
        self.level = level

    def set_existing_hermes_session(self, hermes_session_id: str | None) -> None:
        self.hermes_session_id = hermes_session_id or None

    def set_recovery_context(self, summary: str) -> None:
        self.recovery_context = summary or ""

    def answer(self, prompt: str) -> str:
        if not self.settings.use_persistent_hermes_session:
            return self._answer_oneshot(prompt)
        if self.hermes_session_id and self.settings.auto_resume_session:
            try:
                return self._answer_resume(prompt)
            except HermesResumeError:
                failed_session = self.hermes_session_id
                self.hermes_session_id = None
                recovery_prompt = prompt
                if self.recovery_context:
                    recovery_prompt = (
                        "Session Hermes sebelumnya gagal di-resume. Gunakan ringkasan berikut sebagai konteks lanjutan, "
                        "lalu jawab tugas terbaru. Jangan klaim mengingat hal yang tidak ada di ringkasan.\n\n"
                        f"{self.recovery_context}\n\nTUGAS TERBARU:\n{prompt}"
                    )
                answer = self._answer_create(recovery_prompt)
                self.last_metadata["resume_failed_session_id"] = failed_session
                self.last_metadata["recovered"] = True
                return answer
        return self._answer_create(prompt)

    def _append_model_flags(self, command: list[str]) -> list[str]:
        if self.settings.hermes_provider:
            command.extend(["--provider", self.settings.hermes_provider])
        if self.settings.hermes_model:
            command.extend(["--model", self.settings.hermes_model])
        return command

    def _run(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, capture_output=True, text=True, timeout=self.settings.student_timeout_seconds, check=False)

    def _run_streaming(self, command: list[str]) -> str:
        """Run command, stream stdout with timeout per-read, return full stdout."""
        import select
        full_stdout = []
        full_stderr = []
        proc = None
        try:
            proc = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,  # line buffered
            )
            deadline = time.time() + self.settings.student_timeout_seconds
            # Baca stdout dengan select (non-blocking, timeout 0.5s per loop)
            while True:
                if time.time() > deadline:
                    proc.kill()
                    raise RuntimeError(f"Hermes timeout ({self.settings.student_timeout_seconds}s)")
                reads, _, _ = select.select([proc.stdout], [], [], 0.5)
                if reads:
                    line = proc.stdout.readline()
                    if not line:
                        break
                    full_stdout.append(line)
                    line_text = line.rstrip('\n\r')
                    if self.progress_callback and line_text:
                        try:
                            self.progress_callback(line_text)
                        except Exception:
                            pass
                # Cek apakah proses sudah mati
                if proc.poll() is not None:
                    # Baca sisa stdout
                    for line in proc.stdout:
                        full_stdout.append(line)
                        if self.progress_callback:
                            try:
                                self.progress_callback(line.rstrip('\n\r'))
                            except Exception:
                                pass
                    break
            # Ambil sisa stderr
            stderr_text = proc.stderr.read()
            if stderr_text:
                full_stderr.append(stderr_text)
            proc.wait(timeout=5)
            if proc.returncode != 0:
                err = ''.join(full_stderr)[:2000]
                if not err:
                    err = f"exit code {proc.returncode}"
                raise RuntimeError(f"Hermes CLI gagal (exit={proc.returncode}): {err}")
            return ''.join(full_stdout)
        except subprocess.TimeoutExpired:
            if proc: proc.kill()
            raise RuntimeError(f"Hermes timeout ({self.settings.student_timeout_seconds}s)")
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(f"Streaming error: {type(exc).__name__}: {exc}")

    def _answer_oneshot(self, prompt: str) -> str:
        full_prompt = f"{STUDENT_PROTOCOL}\n\n{prompt}"
        command = self._append_model_flags([self.settings.hermes_binary, "-z", full_prompt])
        completed = self._run(command)
        if completed.returncode != 0:
            stderr = completed.stderr.strip()
            raise RuntimeError(f"Hermes CLI gagal (exit={completed.returncode}): {stderr[:2000]}")
        output = completed.stdout.strip()
        if not output:
            raise RuntimeError("Hermes CLI tidak mengembalikan jawaban.")
        self.last_metadata = {"mode": "oneshot"}
        return output

    def _answer_create(self, prompt: str) -> str:
        full_prompt = f"{STUDENT_PROTOCOL}\n\n{prompt}"
        command = self._append_model_flags([self.settings.hermes_binary, self.settings.hermes_chat_mode, "-q", full_prompt])
        raw_output = self._run_streaming(command)
        parsed = parse_hermes_chat_output(raw_output)
        if not parsed.answer:
            raise RuntimeError("Hermes chat tidak mengembalikan jawaban.")
        self.hermes_session_id = parsed.session_id
        title = self._session_title()
        renamed = False
        rename_error = ""
        if self.settings.auto_rename_session and self.hermes_session_id:
            renamed, rename_error = self._rename_session(self.hermes_session_id, title)
            if renamed:
                self.hermes_session_title = title
        self.last_metadata = {
            "mode": "chat", "created": True, "resumed": False, "recovered": False,
            "hermes_session_id": self.hermes_session_id,
            "hermes_session_title": self.hermes_session_title or title,
            "message_count": parsed.message_count,
            "renamed": renamed,
            "rename_error": rename_error,
        }
        return parsed.answer

    def _answer_resume(self, prompt: str) -> str:
        assert self.hermes_session_id
        command = self._append_model_flags([self.settings.hermes_binary, "--resume", self.hermes_session_id, self.settings.hermes_chat_mode, "-q", prompt])
        try:
            raw_output = self._run_streaming(command)
        except RuntimeError as e:
            self.last_metadata = {"mode": "chat", "resume_failed": True, "hermes_session_id": self.hermes_session_id, "stderr": str(e)[:2000]}
            raise HermesResumeError(str(e))
        parsed = parse_hermes_chat_output(raw_output)
        if not parsed.answer:
            raise RuntimeError("Hermes resume tidak mengembalikan jawaban.")
        self.last_metadata = {
            "mode": "chat", "created": False, "resumed": True, "recovered": False,
            "hermes_session_id": self.hermes_session_id,
            "hermes_session_title": self.hermes_session_title,
            "message_count": parsed.message_count,
        }
        return parsed.answer

    def _session_title(self) -> str:
        topic = (self.topic or "AI-Learn").strip()
        level = (self.level or "beginner").strip()
        return f"AI-Learn: {topic} ({level})"[:120]

    def _rename_session(self, session_id: str, title: str) -> tuple[bool, str]:
        candidates = [
            [self.settings.hermes_binary, "sessions", "rename", session_id, title],
            [self.settings.hermes_binary, "sessions", "rename", session_id, "--title", title],
        ]
        errors: list[str] = []
        for command in candidates:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)
            if completed.returncode == 0:
                return True, ""
            errors.append((completed.stderr or completed.stdout or "").strip()[:500])
        return False, " | ".join(x for x in errors if x)


class HermesLibraryStudent(StudentClient):
    def __init__(self, settings: Settings):
        self.settings = settings
        try:
            from run_agent import AIAgent
        except ImportError as exc:
            raise RuntimeError("Hermes Python library belum tersedia. Install requirements-hermes.txt atau ganti STUDENT_MODE=hermes_cli.") from exc
        kwargs = {"quiet_mode": True}
        if settings.hermes_model:
            kwargs["model"] = settings.hermes_model
        self.agent = AIAgent(**kwargs)

    def answer(self, prompt: str) -> str:
        result = self.agent.run_conversation(user_message=prompt, system_message=STUDENT_PROTOCOL)
        output = str(result.get("final_response", "")).strip()
        if not output:
            raise RuntimeError("Hermes library tidak mengembalikan final_response.")
        return output


class OpenAICompatibleStudent(StudentClient):
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(api_key=settings.student_api_key, base_url=settings.student_base_url, timeout=settings.student_timeout_seconds)

    def answer(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.settings.student_model,
            messages=[{"role": "system", "content": STUDENT_PROTOCOL}, {"role": "user", "content": prompt}],
        )
        output = response.choices[0].message.content or ""
        if not output.strip():
            raise RuntimeError("Student API mengembalikan jawaban kosong.")
        return output.strip()


class MockStudent(StudentClient):
    def __init__(self):
        self.last_metadata: dict[str, Any] = {}

    def answer(self, prompt: str) -> str:
        self.last_metadata = {}
        return "Ini respons mock untuk menguji alur program. Mode ini tidak memakai Hermes dan tidak cocok untuk pelatihan nyata."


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
