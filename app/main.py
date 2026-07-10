from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .config import Settings
from .db import LearningDB
from .engine import LearningEngine
from .skills import export_session_skill
from .student import build_student
from .teacher import TeacherClient
from .verifier import SafeVerifier


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jeny-hermes",
        description="Teacher–student learning loop untuk Hermes Agent.",
    )
    parser.add_argument("--env-file", default=".env", help="Lokasi file .env")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Membuat database SQLite.")
    sub.add_parser("doctor", help="Memeriksa konfigurasi dasar.")

    learn = sub.add_parser("learn", help="Menjalankan sesi belajar.")
    learn.add_argument("--topic", required=True)
    learn.add_argument("--level", default="beginner")
    learn.add_argument("--rounds", type=int, default=3)

    sessions = sub.add_parser("sessions", help="Menampilkan sesi terbaru.")
    sessions.add_argument("--limit", type=int, default=20)

    show = sub.add_parser("show", help="Menampilkan detail satu sesi.")
    show.add_argument("session_id")

    export = sub.add_parser(
        "export-skill",
        help="Approval gate: ekspor hasil lulus menjadi SKILL.md.",
    )
    export.add_argument("session_id")
    export.add_argument("--name", default=None)

    return parser


def cmd_doctor(settings: Settings) -> int:
    print("Jeny–Hermes Teacher Loop Doctor")
    print(f"- Teacher model: {settings.teacher_model}")
    print(f"- Teacher API style: {settings.teacher_api_style}")
    print(f"- Student mode: {settings.student_mode}")
    print(f"- Hermes binary: {settings.hermes_binary}")
    print(f"- Hermes model: {settings.hermes_model or '(default Hermes config)'}")
    print(f"- Database: {settings.database_path}")
    print(f"- Verify root: {settings.verify_root}")
    print(f"- Skills root: {settings.skills_root}")

    errors = settings.validate()
    if settings.student_mode == "hermes_cli":
        found = shutil.which(settings.hermes_binary)
        print(f"- Hermes CLI ditemukan: {found or 'TIDAK'}")
        if not found:
            errors.append(f"Binary Hermes tidak ditemukan: {settings.hermes_binary}")

    if settings.student_mode == "hermes_library":
        try:
            import run_agent  # noqa: F401
            print("- Hermes Python library: OK")
        except ImportError:
            print("- Hermes Python library: TIDAK")
            errors.append("Module run_agent tidak dapat di-import.")

    settings.verify_root.mkdir(parents=True, exist_ok=True)
    settings.skills_root.mkdir(parents=True, exist_ok=True)

    if errors:
        print("\nSTATUS: BELUM SIAP")
        for error in errors:
            print(f"  - {error}")
        return 1

    print("\nSTATUS: SIAP")
    return 0


def main() -> int:
    args = build_parser().parse_args()
    settings = Settings.from_env(args.env_file)
    db = LearningDB(settings.database_path)
    db.init()

    if args.command == "init-db":
        print(f"Database siap: {settings.database_path}")
        return 0

    if args.command == "doctor":
        return cmd_doctor(settings)

    if args.command == "sessions":
        rows = db.list_sessions(args.limit)
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    if args.command == "show":
        detail = db.get_session_detail(args.session_id)
        if not detail:
            print("Session tidak ditemukan.", file=sys.stderr)
            return 1
        print(json.dumps(detail, ensure_ascii=False, indent=2))
        return 0

    if args.command == "export-skill":
        detail = db.get_session_detail(args.session_id)
        if not detail:
            print("Session tidak ditemukan.", file=sys.stderr)
            return 1
        path = export_session_skill(detail, settings.skills_root, args.name)
        print(f"Skill berhasil diekspor: {path}")
        return 0

    if args.command == "learn":
        errors = settings.validate()
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 2
        if args.rounds < 1 or args.rounds > 50:
            print("--rounds harus 1 sampai 50.", file=sys.stderr)
            return 2

        engine = LearningEngine(
            settings=settings,
            db=db,
            teacher=TeacherClient(settings),
            student=build_student(settings),
            verifier=SafeVerifier(settings),
        )
        engine.run(args.topic, args.level, args.rounds)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
