# Lesson 11 — Objective Conflict Resolution

## (1) Masalah Pendekatan CEO (148 kata)

CEO menganggap satu campaign Traffic bisa dua tujuan: orang lihat portfolio DAN isi form quote. Ini keliru karena Traffic objective mengoptimalkan **klik murah (CTR tinggi, CPC rendah)** — algoritma Meta mencari audiens paling mungkin klik link, **bukan paling mungkin isi form.** Hasil: banyak traffic, sedikit form. Behavioral: audiens cold yang tertarik klik belum tentu siap komitmen isi quote (A→I terjawab, I→D macet). Metrik: Traffic optimasi **Landing Page Views** sebagai event primer, bukan **Lead** atau **Form Submit.** Tanpa event Lead di optimization signal, algoritma tidak belajar siapa yang cenderung isi form — hanya siapa yang cenderung klik. Landing page dengan dual goal (portfolio + form) membuat friction ambigu: visitor bingung — lihat foto dulu atau langsung isi form? Keduanya melemah. Satu objective tidak bisa maksimalkan dua sinyal berbeda (click vs convert) karena metrik optimization bertentangan.

## (2) Campaign Structure

| Campaign Name | Objective | Audience | Budget % | Landing Page Variant | Key Event |
|---|---|---|---|---|---|
| **Portfolio Discovery** | Traffic | Cold: homeowner Jakarta 30-50, interest interior design/real estate/settle loans, broad 2M+ | 60% | Portfolio gallery + artikel tips desain, tombol quote minimal di bawah | ViewContent (seed untuk retargeting) |
| **Quote Request** | Leads | Warm: engaged dengan Campaign A (ViewContent last 7d) + retargeting website visitor 30d + lookalike 1% dari existing client | 40% | Landing page dedicated: testimonial + form quote singkat (3 field) | Lead (Form Submit) + ViewContent (funnel track) |

**Overlap control:** Exclude audience Campaign B (converters) dari Campaign A. Pasang event `ViewContent` dari Campaign A sebagai **seed audience** untuk Campaign B. Budget split 60:40 favor Traffic untuk bangun awareness dulu.

**Tracking funnel:** 
- Campaign A → pixel `ViewContent` → masuk retargeting pool
- Campaign B → pixel `Lead` (form submit) → primary optimization event
- Cross-campaign: bandingkan `CR Lead / ViewContent` dari Traffic-originated users vs cold Leads

## (3) Koreksi Engagement Objective (97 kata)

Engagement objective mengoptimalkan **interaksi di platform Meta**: like, comment, share, event responses. Bukan klik ke website, apalagi form submit. Pakai Engagement sebagai "jalan tengah" = audiens disuguhi konten yang memancing reaksi sosial, bukan aksi bisnis. CTA (klik site, isi form) tidak dioptimalkan — algoritma bahkan bisa menekan delivery ke orang yang cenderung klik link karena sinyal engagement (like/comment) lebih dominan di model optimasi. Hasil: banyak likes di post, hampir 0 quote. Engagement bukan kompromi antara Traffic dan Leads — ia **mengoptimalkan metrik yang tidak relevan** dengan kedua tujuan bisnis.

## (4) Decision Tree

```
START: Cek engagement dengan Campaign A (ViewContent rate)
│
├── ViewContent rate > 15%?
│   ├── YA → Scale Traffic 10% weekly, Maintain Leads 30%
│   │   └── Cek CPL Leads < Rp200k?
│   │       ├── YA → Scale Leads 15%, shift budget 5% dari Traffic
│   │       └── TIDAK → Optimasi LP Leads + re-evaluate audience
│   │
│   └── TIDAK → Diagnosa: audience terlalu broad? LP mismatch?
│       ├── Ya audience broad → Narrow interest + exclusion
│       └── Ya LP mismatch → Sesuaikan LP variant dengan ad promise
│
├── CPL Leads > Rp300k?
│   ├── YA → Pause ad set termahal, realloc 50% ke Traffic untuk build retargeting pool
│   └── TIDAK → Maintain
│
└── Overlap audience > 10% antar campaign?
    ├── YA → Tambah exclusion list, bedakan interest targeting
    └── TIDAK → OK

Decision table:

| Condition | Action |
|---|---|
| ViewContent rate >15% + CPL <Rp200k | **Scale both** — 10% Traffic, 15% Leads |
| ViewContent rate >15% + CPL >Rp300k | **Pause Leads ad set termahal**, shift 50% budget ke Traffic |
| ViewContent rate <15% | **Diagnosis** — segment audience atau LP variant |
| Overlap audience >10% | **Exclude** — tambah exclusion list antar campaign |
| Semua perform baik + budget sisa >30% | **Shift ke Leads** — maksimalkan form submit |
