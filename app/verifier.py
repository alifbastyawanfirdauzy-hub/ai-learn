from __future__ import annotations

import os
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from .config import Settings
from .models import VerificationResult


class SafeVerifier:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.verify_root
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative: str) -> Path:
        candidate = (self.root / relative).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(f"Path keluar dari VERIFY_ROOT: {relative}") from exc
        return candidate

    def run(self, plan: list[dict[str, Any]]) -> VerificationResult:
        if not plan:
            return VerificationResult(passed=True, checks=[])

        checks: list[dict[str, Any]] = []
        for index, step in enumerate(plan, start=1):
            step_type = str(step.get("type", ""))
            try:
                if step_type == "file_exists":
                    result = self._file_exists(step)
                elif step_type == "file_contains":
                    result = self._file_contains(step)
                elif step_type == "command_exit":
                    result = self._command_exit(step)
                elif step_type == "http_status":
                    result = self._http_status(step)
                else:
                    result = {
                        "passed": False,
                        "detail": f"Tipe verifikasi tidak diizinkan: {step_type}",
                    }
            except Exception as exc:  # verifier must report, not crash the whole session
                result = {"passed": False, "detail": f"{type(exc).__name__}: {exc}"}

            checks.append({
                "index": index,
                "type": step_type,
                **result,
            })

        return VerificationResult(
            passed=all(item.get("passed", False) for item in checks),
            checks=checks,
        )

    def _file_exists(self, step: dict[str, Any]) -> dict[str, Any]:
        path = self._safe_path(str(step.get("path", "")))
        passed = path.is_file()
        return {
            "passed": passed,
            "detail": f"file {'ada' if passed else 'tidak ada'}: {path}",
        }

    def _file_contains(self, step: dict[str, Any]) -> dict[str, Any]:
        path = self._safe_path(str(step.get("path", "")))
        needle = str(step.get("needle", ""))
        if not path.is_file():
            return {"passed": False, "detail": f"file tidak ada: {path}"}
        content = path.read_text(encoding="utf-8", errors="replace")
        passed = bool(needle) and needle in content
        return {
            "passed": passed,
            "detail": (
                f"teks ditemukan di {path}"
                if passed
                else f"teks tidak ditemukan di {path}"
            ),
        }

    def _command_exit(self, step: dict[str, Any]) -> dict[str, Any]:
        raw_command = step.get("command", [])
        if not isinstance(raw_command, list) or not raw_command:
            return {"passed": False, "detail": "command harus berupa list non-kosong"}

        command = [str(item) for item in raw_command]
        executable = Path(command[0]).name
        if executable not in self.settings.allowed_commands:
            return {
                "passed": False,
                "detail": f"command tidak diizinkan: {executable}",
            }

        cwd = self._safe_path(str(step.get("cwd", ".")))
        if not cwd.exists() or not cwd.is_dir():
            return {"passed": False, "detail": f"cwd tidak valid: {cwd}"}

        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=min(self.settings.student_timeout_seconds, 300),
            check=False,
            env={**os.environ, "CI": "1"},
        )
        return {
            "passed": completed.returncode == 0,
            "detail": f"exit_code={completed.returncode}",
            "stdout": completed.stdout[-3000:],
            "stderr": completed.stderr[-3000:],
        }

    def _http_status(self, step: dict[str, Any]) -> dict[str, Any]:
        if not self.settings.allow_http_verification:
            return {
                "passed": False,
                "detail": "HTTP verification dinonaktifkan. Set ALLOW_HTTP_VERIFICATION=true.",
            }

        url = str(step.get("url", ""))
        if not (url.startswith("https://") or url.startswith("http://")):
            return {"passed": False, "detail": "URL harus http/https"}

        expected = int(step.get("expected_status", 200))
        request = urllib.request.Request(
            url,
            method="GET",
            headers={"User-Agent": "Jeny-Hermes-Verifier/0.1"},
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            actual = int(response.status)
        return {
            "passed": actual == expected,
            "detail": f"status={actual}, expected={expected}",
        }
