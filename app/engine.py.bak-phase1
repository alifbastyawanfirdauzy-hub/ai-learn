from __future__ import annotations
import uuid
from dataclasses import asdict
from typing import Callable
from .config import Settings
from .db import LearningDB
from .models import Evaluation, Lesson
from .skills import export_session_skill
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
        previous_summary=''; passed_count=0
        self.event(session_id,'session_started','system',topic=topic,level=level,rounds=rounds,
                   teacher_model=self.settings.teacher_model, student_model=self.settings.hermes_model or 'Hermes default',
                   hermes_binary=self.settings.hermes_binary, provider=self.settings.hermes_provider or 'Hermes config')
        try:
            for round_no in range(1,rounds+1):
                if self.stopped():
                    self.db.finish_session(session_id,'stopped'); self.event(session_id,'session_stopped','system'); return session_id
                self.event(session_id,'teacher_thinking','teacher',round_no=round_no)
                lesson=self.teacher.create_lesson(topic,level,round_no,rounds,previous_summary,str(self.settings.verify_root))
                lesson_id=self.db.add_lesson(session_id,round_no,lesson)
                self.event(session_id,'lesson','teacher',round_no=round_no,title=lesson.title,objective=lesson.objective,
                           material=lesson.teaching_material,question=lesson.question,practical_task=lesson.practical_task,
                           expected_points=lesson.expected_points,rubric=lesson.rubric)
                evaluation=None; feedback=''
                for attempt_no in range(1,self.settings.max_attempts+1):
                    if self.stopped():
                        self.db.finish_session(session_id,'stopped'); self.event(session_id,'session_stopped','system'); return session_id
                    self.event(session_id,'student_thinking','student',round_no=round_no,attempt_no=attempt_no)
                    answer=self.student.answer(self._student_prompt(lesson,attempt_no,feedback))
                    self.event(session_id,'student_answer','student',round_no=round_no,attempt_no=attempt_no,
                               answer=answer,model=self.settings.hermes_model or 'Hermes default',binary=self.settings.hermes_binary)
                    vr=self.verifier.run(lesson.verification_plan); verification=asdict(vr)
                    self.event(session_id,'verification','verifier',round_no=round_no,attempt_no=attempt_no,**verification)
                    self.event(session_id,'teacher_evaluating','teacher',round_no=round_no,attempt_no=attempt_no)
                    evaluation=self.teacher.evaluate(lesson,answer,verification,self.settings.pass_score,attempt_no)
                    self.db.add_attempt(lesson_id,attempt_no,answer,verification,evaluation)
                    self.event(session_id,'evaluation','teacher',round_no=round_no,attempt_no=attempt_no,
                               score=evaluation.score,passed=evaluation.passed,strengths=evaluation.strengths,
                               errors=evaluation.errors,correction=evaluation.correction,
                               next_instruction=evaluation.next_instruction,confidence=evaluation.confidence)
                    if evaluation.passed:
                        passed_count+=1; previous_summary += f"\n- Lulus: {lesson.title}. Skor {evaluation.score}."; break
                    feedback=('Kesalahan teacher:\n- '+'\n- '.join(evaluation.errors)+
                              f"\n\nKoreksi:\n{evaluation.correction}\n\nInstruksi:\n{evaluation.next_instruction}")
                if not evaluation or not evaluation.passed:
                    self.db.mark_lesson_failed(lesson_id); previous_summary += f"\n- Belum lulus: {lesson.title}."
            status='completed' if passed_count==rounds else 'completed_with_failures'
            self.db.finish_session(session_id,status)
            self.event(session_id,'session_finished','system',status=status,passed=passed_count,total=rounds)
            return session_id
        except Exception as exc:
            self.db.finish_session(session_id,'failed'); self.event(session_id,'session_error','system',error=f'{type(exc).__name__}: {exc}'); raise

    def _student_prompt(self, lesson: Lesson, attempt_no: int, feedback: str) -> str:
        return f"""SESI BELAJAR — PERCOBAAN {attempt_no}\n\nJUDUL: {lesson.title}\nTUJUAN: {lesson.objective}\n\nMATERI DARI TEACHER:\n{lesson.teaching_material}\n\nPERTANYAAN:\n{lesson.question}\n\nTUGAS PRAKTIK:\n{lesson.practical_task or '(tidak ada)'}\n\nWorkspace: {self.settings.verify_root}\nVerifier memeriksa hasil nyata. Jangan mengarang bukti.\n\nFEEDBACK SEBELUMNYA:\n{feedback or '(tidak ada)'}"""
