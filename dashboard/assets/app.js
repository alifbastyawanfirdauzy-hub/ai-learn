let active=null, es=null;
const timeline=document.querySelector('#timeline');
const logBox=document.querySelector('#log-timeline');
const esc=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
let showAllSessions=false;
const statusClass=s=>['running','paused','queued','completed','completed_with_failures','failed','cancelled','stopped'].includes(s)?s:'idle';
function statusHtml(s){const c=statusClass(s);return `<span class="dot ${c}"></span><span class="stext">${esc(String(s||'idle').toUpperCase())}</span>`;}
function setRoomStatus(s){const el=document.querySelector('#roomStatus'); if(el) el.innerHTML=statusHtml(s);}
const time=()=>new Date().toLocaleTimeString();

// Chat (kiri) — percakapan detail + typing live
function addToChat(actor,title,content,extra=''){
  const typing=timeline.querySelector('.msg.'+actor+'.typing');
  if(typing) typing.remove();
  const d=document.createElement('div');d.className='msg '+actor;
  d.innerHTML=`<div class="who"><b>${esc(title)}</b><span>${time()}</span></div><div class="content">${esc(content)}</div>${extra||''}`;
  timeline.appendChild(d);timeline.scrollTop=timeline.scrollHeight;
}
// Typing indicator — bisa update konten live
function showTyping(actor,label,text){
  const existing=timeline.querySelector('.msg.'+actor+'.typing');
  if(existing){
    const c=existing.querySelector('.content');
    if(c) c.textContent=text;
    timeline.scrollTop=timeline.scrollHeight;
    return;
  }
  const d=document.createElement('div');d.className='msg '+actor+' typing';
  d.innerHTML=`<div class="who"><b>${esc(label)}</b><span>${time()}</span></div><div class="content">${esc(text)}</div>`;
  timeline.appendChild(d);timeline.scrollTop=timeline.scrollHeight;
}

// Log (kanan bawah) — status aktivitas
function addToLog(label,text,cls='system'){
  const d=document.createElement('div');d.className=`log-msg log-${cls}`;
  d.innerHTML=`<span class="log-label">${esc(label)}</span><span class="log-time">${time()}</span>${esc(text)}`;
  logBox.appendChild(d);logBox.scrollTop=logBox.scrollHeight;
}

function renderEvent(e){
  const p=e.payload||{};
  switch(e.event_type){
    // ─── CHAT: percakapan detail ───
    case'lesson':
      addToChat('teacher',`JENY TEACHER · LESSON ${p.round_no}`,
        `${p.title}\n\nTujuan:\n${p.objective}\n\nMateri:\n${p.material}\n\nPertanyaan:\n${p.question}${p.practical_task?'\n\nTugas praktik:\n'+p.practical_task:''}`);
      addToLog('TEACHER','Menyusun materi pelajaran '+p.round_no,'teacher');
      break;
    case'student_answer':
      addToChat('student',`HERMES · ${p.model} · TRY ${p.attempt_no}`,p.answer);
      addToLog('STUDENT','Mengirim jawaban attempt '+p.attempt_no,'student');
      break;

    // ─── LIVE PROGRESS: streaming jawaban ───
    case'student_progress':
      showTyping('student','HERMES · LIVE',p.buffer||p.line||'');
      break;

    // ─── LOG: status aktivitas ───
    case'session_started':
      document.querySelector('#meta').textContent=`Teacher ${p.teacher_model} · Hermes ${p.student_model} · ${p.hermes_binary}`;
      addToLog('SYSTEM',`Sesi dimulai: ${(p.topic||'').slice(0,60)}…`,'system');
      break;
    case'teacher_thinking':
      addToLog('TEACHER','Sedang menyusun pelajaran round '+p.round_no+'…','teacher');
      showTyping('teacher','JENY TEACHER','Sedang menyusun materi pelajaran…');
      break;
    case'teacher_evaluating':
      addToLog('TEACHER','Sedang menilai jawaban Hermes round '+p.round_no+'…','teacher');
      showTyping('teacher','JENY CRITIC','Sedang mengevaluasi jawaban Hermes…');
      break;
    case'student_thinking':
      addToLog('STUDENT','Sedang menyusun jawaban & menjalankan tugas round '+p.round_no+' attempt '+p.attempt_no+'…','student');
      showTyping('student','HERMES','Sedang menyusun jawaban dan menjalankan tugas…');
      break;
    case'student_session_created':
      addToLog('HERMES',`Session dibuat: ${p.hermes_session_id||'-'} · ${p.title||'-'}`,'system');
      break;
    case'student_session_resumed':
      addToLog('HERMES',`Session dilanjutkan: ${p.hermes_session_id||'-'}`,'system');
      break;
    case'student_session_renamed':
      addToLog('HERMES',`Session rename: ${p.title||'-'}`,'system');
      break;
    case'student_session_rename_skipped':
      addToLog('HERMES',`Rename dilewati: ${p.error||''}`,'system');
      break;
    case'session_resume_failed':
      addToLog('HERMES',`Resume gagal: ${p.hermes_session_id||'-'} · ${p.error||''}`,'system');
      break;
    case'student_session_recovered':
      addToLog('HERMES',`Session recovered dari ${p.old_hermes_session_id||'-'}`,'system');
      break;
    case'verification':
      addToLog('VERIFIER',`${p.passed?'✅ PASS':'❌ FAIL'} · ${(p.checks||[]).length} check(s)`,'verifier');
      break;
    case'evaluation':
      addToLog('TEACHER',`Skor ${p.score}/100 — ${p.passed?'✅ LULUS':'❌ TIDAK LULUS'}`,'teacher');
      break;
    case'session_error':
      addToLog('ERROR',`${p.error||'Unknown error'}`,'system');
      break;
    case'session_finished':
      addToLog('SYSTEM',`Sesi selesai · ${p.passed}/${p.total} lulus (${p.status})`,'system');
      break;
    case'session_paused':
      addToLog('SYSTEM',`Sesi di-pause${p.reason?': '+p.reason:''}`,'system');
      break;
    case'memory_consolidation_completed':
      addToLog('MEMORY',`Konsolidasi round ${p.round_no} attempt ${p.attempt_no}`,'system');
      break;
    case'skill_created':
      addToLog('SKILL',`Skill dibuat: ${p.path||'?'}`,'system');
      break;
    case'rule_updated':
      addToLog('RULE',`Rule diupdate: ${p.path||'?'}`,'system');
      break;
    case'memory_consolidation_skipped':
      addToLog('MEMORY',`Konsolidasi dilewati (cost control) round ${p.round_no}`,'system');
      break;
    case'teacher_evaluating_skipped':
      addToLog('TEACHER',`Evaluasi dilewati round ${p.round_no} (verifikasi praktik gagal)`,'teacher');
      break;
    default:
      if(p.round_no||p.attempt_no) break;
      addToLog('EVENT',e.event_type+(p.error?' · '+p.error:''),'system');
  }
}

async function loadStats(){
  const box=document.querySelector('#stats');
  if(!box) return;
  try{
    const r=await fetch('/api/stats');
    const data=await r.json();
    const o=data.overview||{}, c=data.event_counts||{};
    const scores=(data.recent_scores||[]).slice(0,8).map(x=>`<div class="statline"><b>${esc(x.score)}/100</b> ${x.passed?'PASS':'FAIL'} · ${esc(x.topic)} #${esc(x.round_no)}.${esc(x.attempt_no)}</div>`).join('') || '<div class="muted">Belum ada attempt.</div>';
    const failures=(data.failures||[]).slice(0,6).map(x=>`<div class="statline fail">${esc(x.event_type)} · ${esc(x.topic||'')} · ${esc((x.payload&&x.payload.error)||'')}</div>`).join('') || '<div class="muted">Belum ada failure terbaru.</div>';
    box.innerHTML=`
      <div class="gridstats">
        <div><b>${o.total_sessions||0}</b><span>sessions</span></div>
        <div><b>${o.running_sessions||0}</b><span>running</span></div>
        <div><b>${c.supermemory_store_verified||0}</b><span>supermemory verified</span></div>
        <div><b>${c.skill_created||0}</b><span>skills</span></div>
        <div><b>${c.rule_updated||0}</b><span>rules</span></div>
        <div><b>${c.student_session_recovered||0}</b><span>recoveries</span></div>
      </div>
      <h3>Recent scores</h3>${scores}
      <h3>Recent failures</h3>${failures}`;
  }catch(e){box.textContent='stats gagal dimuat: '+e.message;}
}

function renderSessionList(sessions,containerId){
  const box=document.querySelector(containerId);
  if(!box) return;
  const visible=showAllSessions?sessions:sessions.slice(0,8);
  box.innerHTML=visible.map(s=>{
    const pct=Math.max(0,Math.min(100,Number(s.progress_percent||0)));
    return `<div class="session" data-id="${s.id}"><div class="srow">${statusHtml(s.status)}<b>${esc(s.topic)}</b><span class="pct">${pct}%</span></div><div class="bar"><i style="width:${pct}%"></i></div><small>round ${s.current_round||0}/${s.rounds_requested||0} · pass ${s.passed_lessons||0} · avg ${Math.round(s.avg_score||0)}${s.hermes_session_id?' · Hermes '+esc(s.hermes_session_id):''}</small></div>`
  }).join('')+(sessions.length>8?`<button class="ghost showmore" id="showMoreSessions${containerId.replace(/[^a-z]/g,'')}">${showAllSessions?'Show less':'Show more'} (${sessions.length})</button>`:'');
  box.querySelectorAll('.session').forEach(x=>x.onclick=()=>{goToBeranda();openSession(x.dataset.id);});
  const btnId=`showMoreSessions${containerId.replace(/[^a-z]/g,'')}`;
  document.getElementById(btnId)?.addEventListener('click',()=>{showAllSessions=!showAllSessions;loadSessions();});
}

async function loadSessions(){
  const r=await fetch('/api/sessions?limit=100');
  const data=await r.json();
  renderSessionList(data,'#sessions');
  renderSessionList(data,'#sessions-sidebar');
}

function goToBeranda(){
  document.querySelectorAll('.nav-item').forEach(n=>n.classList.toggle('active',n.dataset.page==='beranda'));
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
  document.querySelector('#page-beranda').classList.add('active');
}

async function openSession(id){
  active=id; if(es){es.close();es=null;}
  timeline.innerHTML='<div class="empty-chat">Memuat percakapan…</div>';
  logBox.innerHTML='';
  goToBeranda();
  const r=await fetch(`/api/sessions/${id}`),s=await r.json();
  document.querySelector('#roomTitle').textContent=s.topic;
  setRoomStatus(s.status);
  document.querySelector('#stop').disabled=s.status!=='running';
  document.querySelector('#resume').disabled=!['paused','stopped','failed'].includes(s.status);
  document.querySelector('#export').disabled=!['completed','completed_with_failures'].includes(s.status);
  timeline.innerHTML='';
  const old=await (await fetch(`/api/sessions/${id}/events?limit=200`)).json();
  // Chat: 50 event terakhir
  old.slice(-50).forEach(renderEvent);
  // Log: event signifikan (bukan student_progress) dari yang tersedia
  const logEvents=old.filter(e=>e.event_type!=='student_progress').slice(-20);
  logEvents.forEach(renderEvent);
  let last=old.length?old[old.length-1].id:0;
  if(s.status==='running'){
    es=new EventSource(`/api/sessions/${id}/stream?after=${last}`);
    es.onmessage=x=>renderEvent(JSON.parse(x.data));
    es.addEventListener('done',()=>{es.close();loadSessions();});
  }
  if(s.status!=='running') timeline.innerHTML+='<div class="empty-chat">Sesi sudah selesai.</div>';
}

// Navigation routing
document.querySelectorAll('.nav-item').forEach(item=>{
  item.addEventListener('click',()=>{
    const page=item.dataset.page;
    document.querySelectorAll('.nav-item').forEach(n=>n.classList.remove('active'));
    item.classList.add('active');
    document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
    const target=document.querySelector('#page-'+page);
    if(target) target.classList.add('active');
  });
});

const startForm = document.getElementById('startForm');
const topicInput = document.getElementById('topic');
const levelInput = document.getElementById('level');
const roundsInput = document.getElementById('rounds');

startForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const submitButton = startForm.querySelector('button[type="submit"], button');
  const originalText = submitButton.textContent;
  const topics = topicInput.value.split('\n').map(x => x.trim()).filter(Boolean);
  const rounds = Number(roundsInput.value);
  if (!topics.length) {alert('Topik pembelajaran belum diisi.');return;}
  if (!Number.isInteger(rounds) || rounds < 1 || rounds > 500) {alert('Jumlah pelajaran harus antara 1 sampai 500.');return;}
  const isBatch = topics.length > 1;
  const body = isBatch ? { topics, level: levelInput.value, rounds } : { topic: topics[0], level: levelInput.value, rounds };
  try {
    submitButton.disabled = true;
    submitButton.textContent = 'Memulai...';
    const response = await fetch(isBatch ? '/api/batch-sessions' : '/api/sessions', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    const result = await response.json();
    if (!response.ok) {throw new Error(result.detail ? JSON.stringify(result.detail) : `HTTP ${response.status}`);}
    await loadStats();
    await loadSessions();
    const firstSession = result.session_id || (result.session_ids && result.session_ids[0]);
    if (!firstSession) {throw new Error('Backend tidak mengembalikan session_id.');}
    await openSession(firstSession);
  } catch (error) {
    console.error('Gagal memulai sesi:', error);
    alert(`Gagal memulai pembelajaran:\n${error.message}`);
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = originalText;
  }
});

// Refresh
document.getElementById('refresh')?.addEventListener('click', () => { loadStats(); loadSessions(); });

// Health
fetch('/api/health')
  .then(r => r.json())
  .then(x => {
    document.querySelector('#health').textContent = x.ok
      ? `ONLINE · ${x.student_model} · Teacher ${x.teacher_model}/${x.teacher_mode} · ${x.explicit_supermemory ? 'SMEM' : 'NO-SMEM'}`
      : 'OFFLINE';
  })
  .catch(e => { document.querySelector('#health').textContent = 'OFFLINE'; console.error(e); });
loadStats();
loadSessions();

// Auto-buka sesi yang PALING AKTIF (event terbaru)
(async()=>{
  try{
    const r=await fetch('/api/sessions?limit=20');
    const data=await r.json();
    // Cari sesi running dengan event terbaru (last_event_id tertinggi)
    const running=data.filter(s=>s.status==='running');
    running.sort((a,b)=>(b.last_event_id||0)-(a.last_event_id||0));
    if(running.length) await openSession(running[0].id);
  }catch(e){console.error('auto-open failed',e);}
})();

// Knowledge
async function loadKnowledge(){const box=document.querySelector('#knowledge');if(!box)return;try{const r=await fetch('/api/knowledge');const data=await r.json();box.innerHTML=data.slice(0,80).map(x=>`<div class="statline"><b>${esc(x.title)}</b><br>${esc(x.category)} · ${esc(x.supermemory_status)}</div>`).join('')||'Kosong';}catch(e){box.textContent='knowledge gagal: '+e.message;}}
document.getElementById('ingestKnowledge')?.addEventListener('click',async()=>{const r=await fetch('/api/knowledge/ingest',{method:'POST'});const x=await r.json();alert(`Ingest started: ${x.count} modules`);setTimeout(loadKnowledge,1000);});
loadKnowledge();

// Stop / Resume
document.querySelector('#stop').onclick=async()=>{if(!active)return;await fetch(`/api/sessions/${active}/pause`,{method:'POST'});loadStats();loadSessions();};
document.querySelector('#resume').onclick=async()=>{if(!active)return;await fetch(`/api/sessions/${active}/resume`,{method:'POST'});await openSession(active);loadStats();loadSessions();};

// Memory
async function loadMemoryLayer(){const box=document.querySelector('#memoryLayer');if(!box)return;try{const r=await fetch('/api/memory?limit=500');const data=await r.json();const statusDot=s=>{if(s==='verified'||s==='stored')return'🟢';if(s==='unverified')return'🟡';if(s==='pending')return'🔴';return'⚪'};box.innerHTML=data.length?data.map(x=>`<div class="statline"><b>${statusDot(x.supermemory_status)} #${x.id} ${esc(x.category)}</b> <span class="mem-status mem-${x.supermemory_status}">${esc(x.supermemory_status)}</span><br>${esc((x.content||'').slice(0,120))}</div>`).join(''):'<div class="muted">Belum ada memory.</div>';}catch(e){box.textContent='memory gagal: '+e.message;}}
document.getElementById('retryMemory')?.addEventListener('click',async()=>{const r=await fetch('/api/memory/retry-pending',{method:'POST'});const x=await r.json();alert(`Retry started: ${x.count}`);setTimeout(loadMemoryLayer,1000);});
loadMemoryLayer();

// Teacher Mode
async function loadTeacherMode(){try{const r=await fetch('/api/settings/teacher-mode');const x=await r.json();const sel=document.querySelector('#teacherMode');if(sel)sel.value=x.mode;}catch(e){console.error(e);}}
document.querySelector('#saveTeacherMode')?.addEventListener('click',async()=>{const mode=document.querySelector('#teacherMode').value;const r=await fetch('/api/settings/teacher-mode',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})});const x=await r.json();if(!r.ok){alert('Gagal set mode: '+JSON.stringify(x));return;}alert(`Teacher mode: ${x.mode}`);fetch('/api/health').then(r=>r.json()).then(x=>document.querySelector('#health').textContent=x.ok?`ONLINE · ${x.student_model} · Teacher ${x.teacher_model}/${x.teacher_mode} · ${x.explicit_supermemory?'SMEM':'NO-SMEM'}`:'OFFLINE');});
loadTeacherMode();
