# Jeny–Hermes Teacher Loop

MVP untuk membuat **Jeny/OpenAI sebagai teacher** dan **Hermes Agent sebagai student**.

Sistem menjalankan alur:

1. Teacher membuat satu pelajaran terukur.
2. Hermes menerima materi, pertanyaan, dan tugas praktik.
3. Verifier memeriksa artifact nyata secara aman.
4. Teacher memberi skor, koreksi, dan instruksi ulang.
5. Hermes mengulang hingga lulus atau mencapai batas percobaan.
6. Semua sesi disimpan di SQLite.
7. Hanya pelajaran yang lulus dapat diekspor manual menjadi `SKILL.md`.

## Batas MVP

Ini adalah program siap jalan, tetapi bukan “training bobot model”. Ia membangun kemampuan Hermes lewat:

- pembelajaran terstruktur,
- evaluasi,
- koreksi,
- verifikasi,
- database pengalaman,
- dan Hermes Skills.

MVP belum menyediakan dashboard web. Semua fungsi utama tersedia lewat CLI.

## Arsitektur

```text
Bos Alif
   |
   v
Learning Engine
   |----> Jeny Teacher API
   |         - membuat materi
   |         - membuat soal
   |         - menilai
   |
   |----> Hermes Agent
   |         - menjawab
   |         - menggunakan tools
   |         - mengerjakan tugas
   |
   |----> Safe Verifier
   |         - file_exists
   |         - file_contains
   |         - command_exit allowlist
   |         - http_status opt-in
   |
   +----> SQLite + approval-gated SKILL.md
```

## 1. Instalasi di VPS

Persyaratan:

- Linux VPS
- Python 3.11+
- Hermes Agent sudah berfungsi
- API key teacher

```bash
unzip jeny-hermes-teacher-loop.zip
cd jeny-hermes-teacher-loop
chmod +x scripts/*.sh
./scripts/install.sh
```

Edit konfigurasi:

```bash
nano .env
```

Minimal:

```env
TEACHER_API_KEY=ISI_API_KEY_TEACHER
TEACHER_MODEL=gpt-5.2

STUDENT_MODE=hermes_cli
HERMES_MODEL=deepseek-v4-flash

VERIFY_ROOT=/opt/hermes-learning-workspace
HERMES_SKILLS_ROOT=/root/.hermes/skills
```

Jangan mengirim atau memasukkan API key ke chat publik.

## 2. Diagnosis

```bash
source .venv/bin/activate
python -m app.main doctor
```

Status harus `SIAP`.

Hermes juga perlu dites sendiri:

```bash
hermes status
hermes -z "Jawab hanya: HERMES_OK"
```

## 3. Menjalankan sesi belajar

```bash
python -m app.main learn \
  --topic "Technical SEO untuk audit dan perbaikan website" \
  --level "beginner" \
  --rounds 5
```

Contoh topik lain:

```bash
python -m app.main learn \
  --topic "Disiplin eksekusi coding: build, test, dan bukti hasil" \
  --level "intermediate" \
  --rounds 5
```

## 4. Melihat hasil

```bash
python -m app.main sessions
python -m app.main show SESSION_ID
```

## 5. Approval gate: menjadikan hasil sebagai Hermes Skill

Program tidak langsung memasukkan semua pembelajaran ke Hermes.

Periksa detail sesi terlebih dahulu:

```bash
python -m app.main show SESSION_ID
```

Setelah yakin:

```bash
python -m app.main export-skill SESSION_ID --name technical-seo
```

Hasil:

```text
~/.hermes/skills/jeny-technical-seo/SKILL.md
```

Mulai sesi Hermes baru agar skill baru terbaca.

## 6. Pilihan cara memanggil Hermes

### A. `hermes_cli` — direkomendasikan untuk pemasangan awal

```env
STUDENT_MODE=hermes_cli
HERMES_BINARY=hermes
HERMES_MODEL=deepseek-v4-flash
```

Program memakai mode one-shot:

```bash
hermes -z "prompt..."
```

Keuntungan: memakai konfigurasi, tools, memory, dan skills Hermes yang sudah ada.

### B. `hermes_library`

```bash
INSTALL_HERMES_LIBRARY=true ./scripts/install.sh
```

Lalu:

```env
STUDENT_MODE=hermes_library
```

Mode ini mengimpor `AIAgent` secara langsung.

### C. `openai_compat`

Hanya untuk menguji DeepSeek secara langsung tanpa agent tools Hermes:

```env
STUDENT_MODE=openai_compat
STUDENT_API_KEY=...
STUDENT_BASE_URL=https://api.deepseek.com
STUDENT_MODEL=deepseek-v4-flash
```

Mode ini **bukan pengganti Hermes** untuk tugas yang membutuhkan terminal/tools.

## 7. Keamanan verifier

Verifier sengaja dibatasi:

- semua path harus berada di bawah `VERIFY_ROOT`;
- command dijalankan tanpa shell;
- executable harus masuk allowlist;
- HTTP verification default mati;
- tidak ada `sudo`, `rm`, `chmod`, `chown`, atau package installation;
- skill tidak diekspor otomatis secara default.

Untuk mengaktifkan pemeriksaan HTTP:

```env
ALLOW_HTTP_VERIFICATION=true
```

## 8. Menjalankan test

```bash
source .venv/bin/activate
python -m pip install pytest
pytest -q
```

## 9. Otomatisasi

Contoh cron tersedia di:

```text
scripts/daily-learning-cron.example
```

Sebaiknya jangan menjalankan sesi tanpa batas. Mulai dari 3–5 pelajaran per hari dan audit hasilnya sebelum menambah frekuensi.

## Struktur folder

```text
app/
  config.py      konfigurasi
  db.py          database SQLite
  teacher.py     koneksi Jeny/OpenAI
  student.py     koneksi Hermes
  verifier.py    pemeriksaan artifact
  engine.py      loop pembelajaran
  skills.py      ekspor SKILL.md
  main.py        CLI

data/             database runtime
workspace/        sandbox tugas praktik
scripts/          installer dan contoh cron
tests/            test dasar
```

## Catatan model DeepSeek

Nama model dan provider harus sama dengan konfigurasi Hermes pada VPS. Periksa menggunakan:

```bash
hermes model
hermes status
```

Apabila `HERMES_MODEL=deepseek-v4-flash` tidak dikenali oleh Hermes, kosongkan dahulu nilainya agar program memakai model default yang sudah dipilih melalui `hermes model`.


## v0.2 Live Dashboard
Lihat `INSTALL-DASHBOARD.md` untuk pemasangan `learn.sixbro.web.id`.
