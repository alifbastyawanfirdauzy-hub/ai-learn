from __future__ import annotations
import uuid
from dataclasses import asdict
from typing import Callable
from .config import Settings
from .db import LearningDB
from .models import Evaluation, Lesson
from .skills import append_rules_update, export_consolidation_skill, export_session_skill
from .student import StudentClient
from .teacher import TeacherClient
from .verifier import SafeVerifier

class LearningEngine:
    def __init__(self, settings: Settings, db: LearningDB, teacher: TeacherClient,
                 student: StudentClient, verifier: SafeVerifier,
                 emit: Callable[[str], None]=print, event_sink=None, stop_event=None):
        self.settings=settings; self.db=db; self.teacher=teacher; self.student=student
        self.verifier=verifier; self.emit=emit; self.event_sink=event_sink
        self.stop_event=stop_event

    def event(self, session_id, event_type, actor, **payload):
        self.db.add_event(session_id,event_type,actor,payload)
        if self.event_sink: self.event_sink({"session_id":session_id,"event_type":event_type,"actor":actor,"payload":payload})

    def stopped(self): return bool(self.stop_event and self.stop_event.is_set())

    def run(self, topic: str, level: str, rounds: int, session_id: str|None=None) -> str:
        session_id=session_id or uuid.uuid4().hex[:12]
        if not self.db.get_session(session_id): self.db.create_session(session_id,topic,level,rounds)
        existing_session = self.db.get_session(session_id)
        if hasattr(self.student, "set_learning_session"):
            self.student.set_learning_session(session_id, topic, level)
        if hasattr(self.student, "set_existing_hermes_session") and existing_session:
            self.student.set_existing_hermes_session(existing_session.get("hermes_session_id"))
        if hasattr(self.student, "set_recovery_context"):
            self.student.set_recovery_context(self.db.build_recovery_summary(session_id, self.settings.memory_consolidation_max_chars))
        self._topic = topic
        self.db.mark_session_running(session_id)
        start_round = self.db.next_round_no(session_id)
        previous_summary=''; passed_count=0
        self.event(session_id,'session_started','system',topic=topic,level=level,rounds=rounds,
                   teacher_model=self.settings.teacher_model, student_model=self.settings.hermes_model or 'Hermes default',
                   hermes_binary=self.settings.hermes_binary, provider=self.settings.hermes_provider or 'Hermes config')
        try:
            for round_no in range(start_round,rounds+1):
                if self.stopped():
                    self.db.pause_session(session_id); self.event(session_id,'session_paused','system',next_round=round_no); return session_id
                self.event(session_id,'teacher_thinking','teacher',round_no=round_no)
                lesson=self.teacher.create_lesson(topic,level,round_no,rounds,previous_summary[-self.settings.max_previous_summary_chars:],str(self.settings.verify_root))
                lesson_id=self.db.add_lesson(session_id,round_no,lesson)
                self.event(session_id,'lesson','teacher',round_no=round_no,title=lesson.title,objective=lesson.objective,
                           material=lesson.teaching_material,question=lesson.question,practical_task=lesson.practical_task,
                           expected_points=lesson.expected_points,rubric=lesson.rubric)
                evaluation=None; feedback=''
                for attempt_no in range(1,self.settings.max_attempts+1):
                    if self.stopped():
                        self.db.pause_session(session_id); self.event(session_id,'session_paused','system',next_round=round_no); return session_id
                    self.event(session_id,'student_thinking','student',round_no=round_no,attempt_no=attempt_no)
                    # Pasang progress callback untuk streaming
                    buf = []
                    def on_progress(line):
                        buf.append(line)
                        # Kirim per baris ke event sink
                        self.event(session_id, 'student_progress', 'student',
                            round_no=round_no, attempt_no=attempt_no,
                            line=line, buffer='\n'.join(buf[-50:]))
                    self.student.progress_callback = on_progress
                    answer=self.student.answer(self._student_prompt(lesson,attempt_no,feedback))
                    self.student.progress_callback = None
                    self._sync_student_session_events(session_id)
                    self.event(session_id,'student_answer','student',round_no=round_no,attempt_no=attempt_no,
                               answer=answer,model=self.settings.hermes_model or 'Hermes default',binary=self.settings.hermes_binary)
                    vr=self.verifier.run(lesson.verification_plan); verification=asdict(vr)
                    self.event(session_id,'verification','verifier',round_no=round_no,attempt_no=attempt_no,**verification)
                    if lesson.practical_task and not verification.get('passed', False):
                        evaluation = Evaluation(
                            score=0,
                            passed=False,
                            strengths=[],
                            errors=['Verifikasi praktik gagal; evaluasi GPT dilewati untuk menghemat token. Perbaiki artifact/bukti sesuai hasil verifier.'],
                            correction='Periksa hasil verifier, buat/perbaiki artifact yang diminta, lalu jalankan ulang tugas. Jangan mengklaim selesai sebelum file/command/output lolos verifikasi.',
                            next_instruction='Ulangi attempt dengan fokus memperbaiki bukti praktik yang gagal.',
                            confidence='high',
                        )
                        self.event(session_id,'teacher_evaluating_skipped','system',round_no=round_no,attempt_no=attempt_no,reason='verification_failed_cost_guard')
                    else:
                        self.event(session_id,'teacher_evaluating','teacher',round_no=round_no,attempt_no=attempt_no)
                        evaluation=self.teacher.evaluate(lesson,answer,verification,self.settings.pass_score,attempt_no)
                    self.db.add_attempt(lesson_id,attempt_no,answer,verification,evaluation)
                    self.event(session_id,'evaluation','teacher',round_no=round_no,attempt_no=attempt_no,
                               score=evaluation.score,passed=evaluation.passed,strengths=evaluation.strengths,
                               errors=evaluation.errors,correction=evaluation.correction,
                               next_instruction=evaluation.next_instruction,confidence=evaluation.confidence)
                    if evaluation.passed:
                        self._consolidate_memory(session_id, lesson, answer, verification, evaluation, round_no, attempt_no)
                        passed_count+=1; previous_summary = (previous_summary + f"\n- Lulus: {lesson.title}. Skor {evaluation.score}.")[-self.settings.max_previous_summary_chars:]; break
                    feedback=('Kesalahan teacher:\n- '+'\n- '.join(evaluation.errors)+
                              f"\n\nKoreksi:\n{evaluation.correction}\n\nInstruksi:\n{evaluation.next_instruction}")
                if not evaluation or not evaluation.passed:
                    if evaluation:
                        self._consolidate_memory(session_id, lesson, answer, verification, evaluation, round_no, attempt_no)
                    self.db.mark_lesson_failed(lesson_id); previous_summary = (previous_summary + f"\n- Belum lulus: {lesson.title}.")[-self.settings.max_previous_summary_chars:]
            status='completed' if passed_count==rounds else 'completed_with_failures'
            self.event(session_id,'session_finished','system',status=status,passed=passed_count,total=rounds,level=level)
            # ─── Auto-escalation: kalau semua lulus, naik level ───
            if passed_count == rounds and status == 'completed':
                NEXT = {'beginner':'advanced','advanced':'expert','expert':''}.get(level,'')
                if NEXT:
                    self.event(session_id,'session_escalating','system',from_level=level,to_level=NEXT)
                    return self.run(topic, NEXT, rounds, session_id=session_id)
            # Finish session hanya di sini (setelah escalation chain selesai)
            self.db.finish_session(session_id,status)
            return session_id
        except Exception as exc:
            error_text = f'{type(exc).__name__}: {exc}'
            if 'insufficient_quota' in error_text or 'RateLimitError' in error_text or '429' in error_text:
                self.db.pause_session(session_id)
                self.event(session_id,'session_paused','system',reason='quota_or_rate_limit',error=error_text)
                return session_id
            self.db.finish_session(session_id,'failed'); self.event(session_id,'session_error','system',error=error_text); raise

    def _consolidate_memory(self, session_id: str, lesson: Lesson, answer: str, verification: dict, evaluation: Evaluation, round_no: int, attempt_no: int) -> None:
        if not self.settings.enable_memory_consolidation or not hasattr(self.student, "answer"):
            return
        if self.settings.cost_control_mode and round_no % self.settings.memory_consolidation_every_n_lessons != 0 and evaluation.passed:
            self.event(session_id, "memory_consolidation_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="cost_control")
            return
        prompt = f"""KONSOLIDASI MEMORY AI-LEARN

Anda adalah Hermes yang sedang belajar dari Teacher/Verifier. Simpan pelajaran reusable ke memory native/Supermemory jika tersedia.
Fokus hanya pada hal yang berguna untuk masa depan:
- rule behavior baru
- habit problem-solving
- failure pattern yang harus dihindari
- kapan wajib memakai tool/bukti/verifikasi
- skill candidate bila pola ini reusable

Jangan simpan fakta mentah yang terlalu spesifik kecuali menjadi prinsip umum.
Jawab ringkas dalam format:
MEMORY:
- ...
RULES:
- ...
SKILL_CANDIDATES:
- ...

LESSON: {lesson.title}
OBJECTIVE: {lesson.objective}
PASSED: {evaluation.passed}
SCORE: {evaluation.score}
ERRORS: {evaluation.errors}
CORRECTION: {evaluation.correction}
VERIFICATION_PASSED: {verification.get('passed') if isinstance(verification, dict) else verification}
STUDENT_ANSWER_SUMMARY_SOURCE:
{answer[:1200]}
"""
        self.event(session_id, "memory_consolidation_started", "system", round_no=round_no, attempt_no=attempt_no)
        try:
            result = self.student.answer(prompt[:self.settings.memory_consolidation_max_chars])
            self._sync_student_session_events(session_id)
            self.db.mark_memory_consolidation(session_id, "ok")
            self.event(session_id, "memory_consolidation_completed", "student", round_no=round_no, attempt_no=attempt_no, result=result)
            if (not self.settings.cost_control_mode) or round_no % self.settings.supermemory_store_every_n_lessons == 0:
                self._store_supermemory(session_id, lesson, result, evaluation, round_no, attempt_no)
            else:
                self.event(session_id, "supermemory_store_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="cost_control")
            if (not self.settings.cost_control_mode) or round_no % self.settings.skill_growth_every_n_lessons == 0:
                self._grow_skills_rules(session_id, lesson, result, evaluation, round_no, attempt_no)
            else:
                self.event(session_id, "skill_growth_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="cost_control")
        except Exception as exc:
            self.db.mark_memory_consolidation(session_id, "failed")
            self.event(session_id, "memory_consolidation_failed", "student", round_no=round_no, attempt_no=attempt_no, error=f"{type(exc).__name__}: {exc}")

    def _store_supermemory(self, session_id: str, lesson: Lesson, consolidation: str, evaluation: Evaluation, round_no: int, attempt_no: int) -> None:
        if not self.settings.enable_explicit_supermemory_store:
            return
        if not consolidation.strip():
            return
        memory_text = f"""AI-Learn verified training memory
Topic: {getattr(self, '_topic', 'AI-Learn')}
Lesson: {lesson.title}
Score: {evaluation.score}
Passed: {evaluation.passed}

{consolidation.strip()}
"""
        store_prompt = f"""SUPERMEMORY STORE REQUIRED

Gunakan tool `supermemory_store` / `supermemory-save` jika tersedia untuk menyimpan durable memory berikut.
Jangan hanya menjelaskan. Panggil tool penyimpanan.
Setelah selesai, jawab dengan format:
SUPERMEMORY_STORE_STATUS: stored|not_available|failed
DETAIL: <ringkas>

MEMORY_TO_STORE:
{memory_text[:self.settings.memory_consolidation_max_chars]}
"""
        memory_item_id = self.db.add_memory_item(
            source="ai_learn",
            category="lesson_consolidation",
            content=memory_text,
            tags=[getattr(self, "_topic", "AI-Learn"), lesson.title, "ai-learn"],
        )
        self.event(session_id, "sqlite_memory_saved", "system", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id)
        self.event(session_id, "supermemory_store_requested", "system", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id)
        try:
            store_result = self.student.answer(store_prompt)
            self._sync_student_session_events(session_id)
            self.db.update_memory_item_status(memory_item_id, "stored")
            self.event(session_id, "supermemory_store_completed", "student", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id, result=store_result)
            if self.settings.cost_control_mode and round_no % self.settings.supermemory_verify_every_n_lessons != 0:
                self.db.mark_memory_consolidation(session_id, "supermemory_stored_unverified_cost_control")
                self.db.update_memory_item_status(memory_item_id, "stored")
                self.event(session_id, "supermemory_verify_skipped", "system", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id, reason="cost_control")
                return
            verify_query = memory_text[:self.settings.supermemory_verify_query_chars]
            verify_prompt = f"""SUPERMEMORY VERIFY REQUIRED

Gunakan tool `supermemory_search` / `supermemory-search` untuk mencari memory yang baru disimpan terkait query berikut.
Jawab dengan format:
SUPERMEMORY_VERIFY_STATUS: found|not_found|not_available|failed
DETAIL: <ringkas hasil pencarian>

QUERY:
{verify_query}
"""
            verify_result = self.student.answer(verify_prompt)
            self._sync_student_session_events(session_id)
            status = "verified" if "SUPERMEMORY_VERIFY_STATUS: found" in verify_result else "unverified"
            self.db.mark_memory_consolidation(session_id, f"supermemory_{status}")
            self.db.update_memory_item_status(memory_item_id, status)
            self.event(session_id, "supermemory_store_verified" if status == "verified" else "supermemory_store_unverified", "student", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id, result=verify_result)
        except Exception as exc:
            err=f"{type(exc).__name__}: {exc}"
            self.db.mark_memory_consolidation(session_id, "supermemory_failed")
            self.db.update_memory_item_status(memory_item_id, "failed", err)
            self.event(session_id, "supermemory_store_failed", "student", round_no=round_no, attempt_no=attempt_no, memory_item_id=memory_item_id, error=err)

    def _grow_skills_rules(self, session_id: str, lesson: Lesson, consolidation: str, evaluation: Evaluation, round_no: int, attempt_no: int) -> None:
        if not evaluation.passed or evaluation.score < self.settings.pass_score:
            self.event(session_id, "skill_growth_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="evaluation_not_passed")
            return
        if self.settings.enable_auto_skill_growth:
            try:
                path = export_consolidation_skill(
                    topic=getattr(self, "_topic", "AI-Learn"),
                    lesson_title=lesson.title,
                    consolidation=consolidation,
                    skills_root=self.settings.skills_root,
                )
                if path:
                    self.event(session_id, "skill_created", "system", round_no=round_no, attempt_no=attempt_no, path=str(path))
                else:
                    self.event(session_id, "skill_candidate_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="no_skill_candidate")
            except Exception as exc:
                self.event(session_id, "skill_creation_failed", "system", round_no=round_no, attempt_no=attempt_no, error=f"{type(exc).__name__}: {exc}")
        if self.settings.enable_auto_rules_update:
            try:
                changed = append_rules_update(
                    self.settings.rules_path,
                    topic=getattr(self, "_topic", "AI-Learn"),
                    lesson_title=lesson.title,
                    consolidation=consolidation,
                )
                if changed:
                    self.event(session_id, "rule_updated", "system", round_no=round_no, attempt_no=attempt_no, path=str(self.settings.rules_path))
                else:
                    self.event(session_id, "rule_update_skipped", "system", round_no=round_no, attempt_no=attempt_no, reason="no_new_rules")
            except Exception as exc:
                self.event(session_id, "rule_update_failed", "system", round_no=round_no, attempt_no=attempt_no, error=f"{type(exc).__name__}: {exc}")

    def _sync_student_session_events(self, session_id: str) -> None:
        metadata = getattr(self.student, "last_metadata", {}) or {}
        if not metadata:
            return
        self.db.update_hermes_session(session_id, metadata)
        if metadata.get("resume_failed"):
            self.event(session_id, "session_resume_failed", "student", hermes_session_id=metadata.get("hermes_session_id"), error=metadata.get("stderr", ""))
        if metadata.get("created"):
            self.event(session_id, "student_session_created", "student", hermes_session_id=metadata.get("hermes_session_id"), title=metadata.get("hermes_session_title"), message_count=metadata.get("message_count"))
        if metadata.get("resumed"):
            self.event(session_id, "student_session_resumed", "student", hermes_session_id=metadata.get("hermes_session_id"), message_count=metadata.get("message_count"))
        if metadata.get("renamed"):
            self.event(session_id, "student_session_renamed", "student", hermes_session_id=metadata.get("hermes_session_id"), title=metadata.get("hermes_session_title"))
        elif metadata.get("rename_error"):
            self.event(session_id, "student_session_rename_skipped", "student", hermes_session_id=metadata.get("hermes_session_id"), error=metadata.get("rename_error"))
        if metadata.get("recovered"):
            self.event(session_id, "student_session_recovered", "student", old_hermes_session_id=metadata.get("resume_failed_session_id"), new_hermes_session_id=metadata.get("hermes_session_id"))

    def _student_prompt(self, lesson: Lesson, attempt_no: int, feedback: str) -> str:
        return f"""SESI BELAJAR — PERCOBAAN {attempt_no}\n\nJUDUL: {lesson.title}\nTUJUAN: {lesson.objective}\n\nMATERI DARI TEACHER:\n{lesson.teaching_material}\n\nPERTANYAAN:\n{lesson.question}\n\nTUGAS PRAKTIK:\n{lesson.practical_task or '(tidak ada)'}\n\nWorkspace: {self.settings.verify_root}\nVerifier memeriksa hasil nyata. Jangan mengarang bukti.\n\nFEEDBACK SEBELUMNYA:\n{feedback or '(tidak ada)'}"""
