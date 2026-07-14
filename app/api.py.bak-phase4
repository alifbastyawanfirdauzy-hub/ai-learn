from __future__ import annotations
import asyncio, json, threading, uuid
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

class StartRequest(BaseModel):
    topic: str=Field(min_length=3,max_length=500)
    level: str='beginner'
    rounds: int=Field(default=3,ge=1,le=30)

@app.get('/')
def index(): return FileResponse(static/'index.html')

@app.get('/api/health')
def health():
    return {'ok':True,'teacher_model':settings.teacher_model,'student_mode':settings.student_mode,
            'student_model':settings.hermes_model or 'default','hermes_binary':settings.hermes_binary}

@app.get('/api/sessions')
def sessions(limit:int=30): return db.list_sessions(min(limit,100))

@app.get('/api/sessions/{session_id}')
def session_detail(session_id:str):
    item=db.get_session_detail(session_id)
    if not item: raise HTTPException(404,'Session tidak ditemukan')
    return item

@app.get('/api/sessions/{session_id}/events')
def events(session_id:str,after:int=0): return db.get_events(session_id,after)

@app.post('/api/sessions')
def start_session(body:StartRequest):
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

@app.post('/api/sessions/{session_id}/stop')
def stop_session(session_id:str):
    if not controls.stop(session_id): raise HTTPException(409,'Session tidak aktif atau sudah selesai')
    return {'ok':True}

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
