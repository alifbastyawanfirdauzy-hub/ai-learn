from __future__ import annotations
import asyncio, hashlib, json, subprocess, threading, uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .config import Settings
from .db import LearningDB
from .engine import LearningEngine
from .live import controls
from .student import build_student
from .teacher import TeacherClient
from .verifier import SafeVerifier
from .skills import export_session_skill

settings=Settings.from_env('.env'); db=LearningDB(settings.database_path); db.init()
app=FastAPI(title='Jeny Hermes Live Learning',version='0.2.0')
static=Path(__file__).parent.parent/'dashboard'
app.mount('/assets',StaticFiles(directory=static/'assets'),name='assets')

# ─── Auto-Recovery: resume sesi yang running tapi thread mati ───
def _resume_dead_sessions():
    import time
    try:
        sessions = db.list_sessions(500)
        for s in sessions:
            if s.get('status') == 'running':
                sid = s['id']
                # Cek apakah benar-benar ada thread aktif
                import subprocess as sp
                result = sp.run(['ps','aux','--no-headers'], capture_output=True, text=True, timeout=5)
                thread_active = f'resume-{sid}' in result.stdout or f'learn-{sid}' in result.stdout
                if not thread_active:
                    print(f'[AUTO-RECOVERY] Resume sesi {sid} ({s.get("topic","?")[:50]})')
                    thread = threading.Thread(
                        target=_run_session_thread,
                        args=(sid, s.get('topic',''), s.get('level','beginner'), int(s.get('rounds_requested',5))),
                        daemon=True,
                        name=f'resume-{sid}'
                    )
                    thread.start()
                    time.sleep(2)
    except Exception as exc:
        print(f'[AUTO-RECOVERY] Error: {exc}')

def _run_session_thread(sid, topic, level, rounds):
    try:
        from .engine import LearningEngine
        from .student import build_student
        from .teacher import TeacherClient
        from .verifier import SafeVerifier
        eng = LearningEngine(
            Settings.from_env('.env'), LearningDB(Settings.from_env('.env').database_path),
            TeacherClient(Settings.from_env('.env')),
            build_student(Settings.from_env('.env')),
            SafeVerifier(Settings.from_env('.env')),
        )
        eng.db.init()
        eng.run(topic, level, rounds, session_id=sid)
    except Exception:
        pass

@app.on_event('startup')
def startup():
    t = threading.Thread(target=_resume_dead_sessions, daemon=True, name='auto-recovery')
    t.start()

class TeacherModeRequest(BaseModel):
    mode: str

class StartRequest(BaseModel):
    topic: str=Field(min_length=3,max_length=500)
    level: str='beginner'
    rounds: int=Field(default=3,ge=1)

class BatchStartRequest(BaseModel):
    topics: list[str]=Field(min_length=1)
    level: str='beginner'
    rounds: int=Field(default=100,ge=1)

@app.get('/')
def index(): return FileResponse(static/'index.html')

@app.get('/api/settings/teacher-mode')
def get_teacher_mode():
    return {'mode': settings.teacher_mode, 'model': settings.teacher_model, 'allowed': ['compact','balanced','deep','exam','project']}

@app.post('/api/settings/teacher-mode')
def set_teacher_mode(body:TeacherModeRequest):
    allowed={'compact','balanced','deep','exam','project'}
    mode=body.mode.lower().strip()
    if mode not in allowed: raise HTTPException(400,'TEACHER_MODE invalid')
    env_path=Path('.env')
    text=env_path.read_text() if env_path.exists() else ''
    lines=text.splitlines(); found=False; out=[]
    for line in lines:
        if line.startswith('TEACHER_MODE='):
            out.append(f'TEACHER_MODE={mode}'); found=True
        else: out.append(line)
    if not found: out.append(f'TEACHER_MODE={mode}')
    env_path.write_text('\n'.join(out)+'\n')
    global settings, db
    settings=Settings.from_env('.env')
    db=LearningDB(settings.database_path); db.init()
    return {'ok':True,'mode':settings.teacher_mode,'model':settings.teacher_model}

@app.get('/api/health')
def health():
    return {'ok':True,'teacher_model':settings.teacher_model,'teacher_mode':settings.teacher_mode,'student_mode':settings.student_mode,
            'student_model':settings.student_model or settings.hermes_model or 'default','hermes_binary':settings.hermes_binary,
            'persistent_session':settings.use_persistent_hermes_session,
            'memory_consolidation':settings.enable_memory_consolidation,
            'explicit_supermemory':settings.enable_explicit_supermemory_store,
            'auto_skill_growth':settings.enable_auto_skill_growth}

@app.get('/api/stats')
def stats(): return db.get_dashboard_stats()

def _sync_knowledge_index():
    for path in settings.knowledge_root.rglob('*.md'):
        text=path.read_text(encoding='utf-8')
        title=next((line[2:].strip() for line in text.splitlines() if line.startswith('# ')), path.stem)
        category=path.parent.name
        db.upsert_knowledge_module(title,category,str(path),hashlib.sha256(text.encode()).hexdigest())

@app.get('/api/memory')
def memory_items(limit:int=100): return db.list_memory_items(min(limit,500))

@app.get('/api/memory/search')
def memory_search(q:str,limit:int=20): return db.search_memory_items(q,min(limit,100))

@app.post('/api/memory/retry-pending')
def retry_pending_memory(limit:int=10):
    items=db.pending_memory_items(min(limit,50))
    def work():
        for item in items:
            prompt=f"""SUPERMEMORY STORE REQUIRED

SQLite layer-2 has pending memory item #{item['id']}. Store it to Supermemory layer-1 using supermemory_store / supermemory-save.
After storing, search it with supermemory_search and answer:
SUPERMEMORY_RETRY_STATUS: verified|stored|failed|not_available

CATEGORY: {item['category']}
TAGS: {item['tags_json']}
CONTENT:
{item['content'][:12000]}
"""
            try:
                r=subprocess.run([settings.hermes_binary,'chat','-q',prompt],capture_output=True,text=True,timeout=settings.student_timeout_seconds,check=False)
                out=(r.stdout or '')+(r.stderr or '')
                status='verified' if 'SUPERMEMORY_RETRY_STATUS: verified' in out else ('stored' if r.returncode==0 else 'failed')
                db.update_memory_item_status(int(item['id']), status, None if r.returncode==0 else out[:1000])
            except Exception as exc:
                db.update_memory_item_status(int(item['id']), 'failed', f'{type(exc).__name__}: {exc}')
    threading.Thread(target=work,daemon=True,name='memory-retry').start()
    return {'ok':True,'count':len(items),'status':'started'}

@app.get('/api/knowledge')
def knowledge():
    _sync_knowledge_index(); return db.list_knowledge_modules()

@app.post('/api/knowledge/ingest')
def ingest_knowledge():
    _sync_knowledge_index()
    modules=db.list_knowledge_modules()
    def work():
        for m in modules:
            path=Path(m['path']); text=path.read_text(encoding='utf-8')
            prompt=f"""KNOWLEDGE RAG INGESTION REQUIRED

Gunakan tool supermemory_store / supermemory-save untuk menyimpan knowledge module berikut sebagai RAG memory Hermes.
Setelah menyimpan, gunakan supermemory_search untuk verifikasi dengan judul module.
Jawab format akhir:
KNOWLEDGE_INGEST_STATUS: verified|stored|failed|not_available
DETAIL: <ringkas>

MODULE_PATH: {path}
MODULE_TITLE: {m['title']}
CATEGORY: {m['category']}

CONTENT:
{text[:20000]}
"""
            try:
                r=subprocess.run([settings.hermes_binary,'chat','-q',prompt],capture_output=True,text=True,timeout=settings.student_timeout_seconds,check=False)
                out=(r.stdout or '')+(r.stderr or '')
                status='verified' if 'KNOWLEDGE_INGEST_STATUS: verified' in out else ('stored' if 'KNOWLEDGE_INGEST_STATUS: stored' in out or r.returncode==0 else 'failed')
                db.update_knowledge_status(str(path),status)
            except Exception:
                db.update_knowledge_status(str(path),'failed')
    threading.Thread(target=work,daemon=True,name='knowledge-ingest').start()
    return {'ok':True,'count':len(modules),'status':'started'}

@app.get('/api/sessions')
def sessions(limit:int=30): return db.list_sessions(min(limit,100))

@app.get('/api/sessions/{session_id}')
def session_detail(session_id:str):
    item=db.get_session_detail(session_id)
    if not item: raise HTTPException(404,'Session tidak ditemukan')
    return item

@app.get('/api/sessions/{session_id}/events')
def events(session_id:str,after:int=0,limit:int=50): return db.get_events(session_id,after,limit)

@app.post('/api/sessions')
def start_session(body:StartRequest):
    if body.rounds > settings.max_rounds_per_session:
        raise HTTPException(400, f'rounds maksimal {settings.max_rounds_per_session}')
    session_id=uuid.uuid4().hex[:12]
    db.create_session(session_id,body.topic,body.level,body.rounds)
    stop_event=controls.register(session_id)
    def work():
        try:
            engine=LearningEngine(settings,db,TeacherClient(settings),build_student(settings),SafeVerifier(settings),
                                  stop_event=stop_event)
            engine.run(body.topic,body.level,body.rounds,session_id=session_id)
        finally: controls.remove(session_id)
    threading.Thread(target=work,daemon=True,name=f'learn-{session_id}').start()
    return {'session_id':session_id,'status':'running'}

@app.post('/api/batch-sessions')
def start_batch(body:BatchStartRequest):
    topics=[t.strip() for t in body.topics if t.strip()]
    if not topics:
        raise HTTPException(400,'Minimal satu topik.')
    if len(topics) > settings.max_batch_topics:
        raise HTTPException(400, f'topik batch maksimal {settings.max_batch_topics}')
    if body.rounds > settings.max_rounds_per_session:
        raise HTTPException(400, f'rounds maksimal {settings.max_rounds_per_session}')
    batch_id=uuid.uuid4().hex[:12]
    session_ids=[]
    for topic in topics:
        session_id=uuid.uuid4().hex[:12]
        db.create_session(session_id,topic,body.level,body.rounds)
        db.add_event(session_id,'batch_queued','system',{'batch_id':batch_id,'topic':topic,'rounds':body.rounds})
        session_ids.append(session_id)
    def work():
        for session_id, topic in zip(session_ids, topics):
            stop_event=controls.register(session_id)
            try:
                db.add_event(session_id,'batch_topic_started','system',{'batch_id':batch_id,'topic':topic})
                engine=LearningEngine(settings,db,TeacherClient(settings),build_student(settings),SafeVerifier(settings), stop_event=stop_event)
                engine.run(topic,body.level,body.rounds,session_id=session_id)
                db.add_event(session_id,'batch_topic_finished','system',{'batch_id':batch_id,'topic':topic})
            except Exception as exc:
                err=f'{type(exc).__name__}: {exc}'
                if 'insufficient_quota' in err or 'RateLimitError' in err or '429' in err:
                    db.pause_session(session_id)
                    db.add_event(session_id,'session_paused','system',{'batch_id':batch_id,'topic':topic,'reason':'quota_or_rate_limit','error':err})
                    break
                db.finish_session(session_id,'failed')
                db.add_event(session_id,'batch_topic_failed','system',{'batch_id':batch_id,'topic':topic,'error':err})
            finally:
                controls.remove(session_id)
    threading.Thread(target=work,daemon=True,name=f'batch-{batch_id}').start()
    return {'batch_id':batch_id,'session_ids':session_ids,'status':'queued'}

@app.post('/api/sessions/{session_id}/pause')
def pause_session(session_id:str):
    if controls.stop(session_id):
        return {'ok':True,'status':'pausing'}
    item=db.get_session(session_id)
    if not item: raise HTTPException(404,'Session tidak ditemukan')
    if item.get('status') in ('running','queued'):
        db.pause_session(session_id); db.add_event(session_id,'session_paused','system',{'manual':True})
        return {'ok':True,'status':'paused'}
    raise HTTPException(409,'Session tidak aktif')

@app.post('/api/sessions/{session_id}/resume')
def resume_session(session_id:str):
    item=db.get_session(session_id)
    if not item: raise HTTPException(404,'Session tidak ditemukan')
    if item.get('status') not in ('paused','stopped','failed'):
        raise HTTPException(409,'Session tidak dalam status paused/stopped/failed')
    stop_event=controls.register(session_id)
    def work():
        try:
            engine=LearningEngine(settings,db,TeacherClient(settings),build_student(settings),SafeVerifier(settings), stop_event=stop_event)
            engine.run(item['topic'],item['level'],int(item['rounds_requested']),session_id=session_id)
        finally: controls.remove(session_id)
    threading.Thread(target=work,daemon=True,name=f'resume-{session_id}').start()
    return {'ok':True,'status':'running'}

@app.post('/api/sessions/{session_id}/stop')
def stop_session(session_id:str):
    return pause_session(session_id)

@app.post('/api/sessions/{session_id}/export-skill')
def export_skill(session_id:str):
    detail=db.get_session_detail(session_id)
    if not detail: raise HTTPException(404,'Session tidak ditemukan')
    try: path=export_session_skill(detail,settings.skills_root)
    except ValueError as exc: raise HTTPException(400,str(exc))
    return {'ok':True,'path':str(path)}

@app.get('/api/sessions/{session_id}/stream')
async def stream(session_id:str,request:Request,after:int=0):
    if not db.get_session(session_id): raise HTTPException(404,'Session tidak ditemukan')
    async def gen():
        last=after
        while True:
            if await request.is_disconnected(): break
            rows=db.get_events(session_id,last)
            for row in rows:
                last=row['id']; yield f"id: {last}\nevent: message\ndata: {json.dumps(row,ensure_ascii=False)}\n\n"
            s=db.get_session(session_id)
            if s and s['status'] not in ('running',):
                yield f"event: done\ndata: {json.dumps({'status':s['status']})}\n\n"; break
            yield ': keepalive\n\n'; await asyncio.sleep(1)
    return StreamingResponse(gen(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
