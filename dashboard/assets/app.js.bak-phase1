let active=null, es=null;
const timeline=document.querySelector('#timeline');
const esc=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
function add(actor,title,content,extra=''){const d=document.createElement('div');d.className='msg '+actor;d.innerHTML=`<div class="who"><b>${esc(title)}</b><span>${new Date().toLocaleTimeString()}</span></div><div class="content">${esc(content)}</div>${extra}`;timeline.appendChild(d);timeline.scrollTop=timeline.scrollHeight;}
function renderEvent(e){const p=e.payload||{};switch(e.event_type){case'session_started':document.querySelector('#meta').textContent=`Teacher ${p.teacher_model} · Hermes ${p.student_model} · ${p.hermes_binary}`;add('system','SYSTEM',`Session dimulai\nTopik: ${p.topic}\nLevel: ${p.level}\nProvider student: ${p.provider}`);break;case'teacher_thinking':add('teacher','JENY TEACHER','Sedang menyusun pelajaran…');break;case'lesson':add('teacher',`JENY TEACHER · LESSON ${p.round_no}`,`${p.title}\n\nTujuan:\n${p.objective}\n\nMateri:\n${p.material}\n\nPertanyaan:\n${p.question}${p.practical_task?'\n\nTugas praktik:\n'+p.practical_task:''}`);break;case'student_thinking':add('student','HERMES','Sedang menyusun jawaban dan menjalankan tugas…');break;case'student_answer':add('student',`HERMES · ${p.model} · TRY ${p.attempt_no}`,p.answer);break;case'verification':add('verifier','VERIFIER',JSON.stringify(p.checks,null,2),`<div class="${p.passed?'pass':'fail'}"><b>${p.passed?'VERIFIED PASS':'VERIFICATION FAIL'}</b></div>`);break;case'teacher_evaluating':add('teacher','JENY CRITIC','Sedang menilai jawaban Hermes…');break;case'evaluation':add('teacher','JENY EVALUATION',`Strengths:\n- ${(p.strengths||[]).join('\n- ')}\n\nErrors:\n- ${(p.errors||[]).join('\n- ')}\n\nCorrection:\n${p.correction}\n\nNext instruction:\n${p.next_instruction}`,`<div class="score ${p.passed?'pass':'fail'}">${p.score}/100 · ${p.passed?'LULUS':'RETRY'}</div>`);break;case'session_finished':add('system','SYSTEM',`Selesai: ${p.passed}/${p.total} pelajaran lulus.`);document.querySelector('#stop').disabled=true;document.querySelector('#export').disabled=false;loadSessions();break;case'session_error':add('system','ERROR',p.error);break;case'session_stopped':add('system','SYSTEM','Session dihentikan oleh pengguna.');break;}}
async function loadSessions(){const r=await fetch('/api/sessions');const data=await r.json();document.querySelector('#sessions').innerHTML=data.map(s=>`<div class="session" data-id="${s.id}"><b>${esc(s.topic)}</b><small>${s.status} · ${s.passed_lessons||0}/${s.total_lessons||0} · avg ${Math.round(s.avg_score||0)}</small></div>`).join('');document.querySelectorAll('.session').forEach(x=>x.onclick=()=>openSession(x.dataset.id));}
async function openSession(id){active=id;if(es)es.close();timeline.innerHTML='';const r=await fetch(`/api/sessions/${id}`),s=await r.json();document.querySelector('#roomTitle').textContent=s.topic;document.querySelector('#stop').disabled=s.status!=='running';document.querySelector('#export').disabled=!['completed','completed_with_failures'].includes(s.status);const old=await (await fetch(`/api/sessions/${id}/events`)).json();old.forEach(renderEvent);let last=old.length?old[old.length-1].id:0;if(s.status==='running'){es=new EventSource(`/api/sessions/${id}/stream?after=${last}`);es.onmessage=x=>renderEvent(JSON.parse(x.data));es.addEventListener('done',()=>{es.close();loadSessions();});}}
const startForm = document.getElementById('startForm');
const topicInput = document.getElementById('topic');
const levelInput = document.getElementById('level');
const roundsInput = document.getElementById('rounds');

startForm.addEventListener('submit', async (event) => {
  event.preventDefault();

  const submitButton = startForm.querySelector('button[type="submit"], button');
  const originalText = submitButton.textContent;

  const body = {
    topic: topicInput.value.trim(),
    level: levelInput.value,
    rounds: Number(roundsInput.value)
  };

  if (!body.topic) {
    alert('Topik pembelajaran belum diisi.');
    return;
  }

  if (!Number.isInteger(body.rounds) || body.rounds < 1 || body.rounds > 30) {
    alert('Jumlah pelajaran harus antara 1 sampai 30.');
    return;
  }

  try {
    submitButton.disabled = true;
    submitButton.textContent = 'Memulai...';

    const response = await fetch('/api/sessions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(body)
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(
        result.detail
          ? JSON.stringify(result.detail)
          : `HTTP ${response.status}`
      );
    }

    if (!result.session_id) {
      throw new Error('Backend tidak mengembalikan session_id.');
    }

    await loadSessions();
    await openSession(result.session_id);
  } catch (error) {
    console.error('Gagal memulai sesi:', error);
    alert(`Gagal memulai pembelajaran:\n${error.message}`);
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = originalText;
  }
});
