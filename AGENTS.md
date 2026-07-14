

<!-- AI-LEARN-RULES:START -->
## AI-Learn rules — AIDA Stage Analysis: Post-Write Verification Protocol

- R-FILE-VERIFY-AFTER-WRITE: Setelah write_file untuk tugas praktik,
- WAJIB baca balik file dengan read_file + validasi struktur dan konten
- (python3 assertion atau json.tool). Jika verifier gagal meski konten
- file sudah benar, periksa alternatif path (nested workspace/) dan
- command_exit dalam verification plan. Jangan hanya tambah konten —
- masalah mungkin di eksekusi, bukan isi file.
- R-AIDA-DIAGNOSIS: Diagnosis funnel bocor WAJIB melalui 4 langkah:
- (1) kalkulasi % konversi per transisi, (2) identifikasi bottleneck
- dengan drop rate tertinggi, (3) evaluasi klaim owner terhadap data
- funnel (bukan asumsi), (4) rekomendasi perbaikan untuk stage yang
- benar-benar bocor dengan format before/after + label stage AIDA.
- R-AIDA-EVALUATE-OWNER-CLAIM: Setiap klaim owner ("Awareness kurang")
- WAJIB diuji terhadap bukti angka funnel. Jika data menunjukkan
- bottleneck di Desire→Action bukan Awareness→Interest, claim ditolak
- dengan penjelasan berbasis data. Jangan setujui solusi tanpa diagnosis.
<!-- AI-LEARN-RULES:END -->

<!-- AI-LEARN-RULES:START -->
## AI-Learn rules — Digital Analytics & Tracking: Google Analytics 4, Tag Manager, metrik: GA4 Reporting API vs BigQuery Export: Query Cost Model & Cardinality Limit Diagnosis

- R-API-CARDINALITY-HARD-LIMIT: GA4 Reporting API cardinality threshold
- (~50k-100k unique combinations) adalah hard server-side limit. Tidak ada
- dimension reordering, quota increase, atau workaround yang bisa
- menghindari (other) untuk query high-cardinality. API tidak dirancang
- untuk item-level multi-dimension analysis. Jika dimensi permintaan
- menghasilkan >50k unique tuples → (other) tidak bisa dihindari.
- R-API-OTHER-THRESHOLD-10: Jika (other) >10% dari total revenue/metric,
- migrasi ke BigQuery WAJIB. (other) >10% berarti setidaknya 10% data tidak
- dapat diatribusikan — error rate tidak acceptable untuk keputusan bisnis.
- Immediate migration mandatory.
- R-BQ-PARTITION-PRUNING-MANDATORY: Setiap query terhadap GA4 BigQuery
- export WAJIB memiliki partition filter (_TABLE_SUFFIX BETWEEN atau
- WHERE event_date BETWEEN). Tanpa filter, query bisa scan seluruh
- dataset (terabytes) → biaya $600+/query. Enforce via BigQuery Admin
- custom roles + budget alert. Single analyst mistake bisa = $18,000+/bulan.
- R-BQ-STALE-DATA-ALERT: Scheduled query untuk refresh BigQuery wajib
- memiliki staleness monitor: SELECT MAX(event_date) FROM table → jika <
- kemarin → alert Slack/email. Jika failure tidak terdeteksi, analyst bisa
- menggunakan data basi 3+ hari tanpa sadar → keputusan salah.
- R-API-AGGREGATE-JOIN-BROKEN: API aggregate-then-join approach TIDAK
- bisa recover attribution untuk items yang masuk (other). Item X yang
- terjual di multi-campaign tidak bisa di-split per campaign dari API
- totals. Join menghasilkan ambiguous mapping. Satu-satunya cara: query
- langsung dari BigQuery dengan event-level granularity.
<!-- AI-LEARN-RULES:END -->

<!-- AI-LEARN-RULES:START -->
## AI-Learn rules — Digital Analytics & Tracking: Google Analytics 4, Tag Manager, metrik: GA4 Anomaly Detection & Data Quality Audit: Spike Diagnosis, Cardinality Explosion, & Bot Traffic Filtering

- R-ANOMALY-BOT-TRIAD: Jika engagement_rate turun drastis + sessions
- spike + conversions stabil → bot traffic, bukan config change. Real
- campaign affects all three metrics. GTM config change only affects event
- count (2x max), not session count (400% impossible). DebugView sample 10
- sessions quantifies contribution: bot majority (>70%), GTM minor (<20%),
- normal (<10%).
- R-ANOMALY-BASELINE-7DAY: Setiap anomaly threshold harus dibandingkan
- dengan 7-day rolling average, bukan tanggal acak atau "feel." Threshold
- >+300% vs baseline = confirmed anomaly. Baseline period protects against
- false positives from normal campaign fluctuations.
- R-ANOMALY-CARDINALITY-BOT-VS-EVENT: Bot cardinality explosion vs
- legitimate event growth dapat dibedakan: bot punya URL pattern random
- (query string), event_name count stabil. Bandingkan page_location unique
- values spike vs event_name unique values spike. Bot: 15x+ di
- page_location, normal di event_name. Campaign: keduanya naik proporsional.
- R-ANOMALY-MEASUREMENT-PLAN-CHANGELOG: Measurement plan changelog harus
- memiliki: owner (Analytics Lead/named role), format (Git-versioned
- markdown), review gate (pre-deploy PR approval + 24h post-deploy
- validation report with Realtime + DebugView screenshots). Tanpa ini,
- dokumentasi tidak terpakai karena terlalu umum.
<!-- AI-LEARN-RULES:END -->

<!-- AI-LEARN-RULES:START -->
## AI-Learn rules — Funneling & Customer Journey: AIDA, Awareness, Interest, Desire, Action: AIDA Funnel: Multi-Channel Attribution & Stage Contribution Analysis

- R-ATTRIBUTION-TERMINOLOGY: Always use explicit model names: "last-click
- attribution" as the misleading baseline, not "traditional view". Compare
- position-based (40/20/40), linear, and time-decay with rationale for
- which fits the scenario.
- R-BUDGET-REDISTRIBUTION-NEUTRAL: Budget reallocation proposals MUST be
- budget-neutral (total unchanged) and specify source channel, delta
- amount, and percentage for each change. Directional recommendations
- ("increase X, decrease Y") without numbers are insufficient.
- R-INCREMENTALITY-TEST: Before cutting a channel based on attribution
- analysis, require incrementality test: pause channel 2 weeks, measure
- conversion rate drop. If drop <5%, channel is overvalued — execute cut.
- If drop >15%, channel is critical — reverse decision.
<!-- AI-LEARN-RULES:END -->

## AI-Learn rules — Objective Switch Mid-Campaign: Cost-Benefit Diagnosis & Decision Framework

- R-SWITCH-COST-BENEFIT: Setiap analisis switch objective WAJIB sertakan cost-benefit eksplisit: learning phase baru cost (7×daily_budget) vs sunk cost spent. State kesimpulan tegas — switch hemat atau rugi.
- R-SWITCH-50-THRESHOLD: Switch hanya boleh dipertimbangkan jika ≥50 conversions tercapai (Meta statistical significance). Sebelum itu = data insufficient untuk validasi objective salah.
- R-SWITCH-CR-THRESHOLD: Conversion rate <2% persist >14 hari (setelah 50 conv) adalah trigger legitimate untuk switch. CR >5% = bukan objective masalah.
- R-SWITCH-ATTRIBUTION-CONFLICT: Wajib sebutkan bahwa data historis Leads (I→D form submit intent) tidak comparable dengan data Traffic (A→I click curiosity). Analisis long-term biased jika switch.
- R-SWITCH-HIDDEN-COSTS: Wajib hitung hidden costs: trained data loss, lookalike audience loss, attribution conflict — bukan hanya learning phase cost.
- R-SWITCH-TRAFFIC-FALLACY: Koreksi asumsi owner: Traffic optimize CTR/klik murah, bukan lead intent. Form submit rate turun 60-80% dari Leads CR.
- R-SWITCH-EDGE-CASE: Jika CR sehat (>5%) tapi CPL tinggi → masalah bid strategy/audience competition, bukan objective. Cari root cause di CPC/bidding.
<!-- AI-LEARN-RULES:END -->

<!-- AI-LEARN-RULES:START -->
## AI-Learn rules — Riset kompetitor: lihat iklan kompetitor lewat Meta Ads Library (gratis, bisa intip iklan siapa saja yang sedang tayang): Riset Kompetitor: Deteksi Anomali Scaling & Strategic Pivot dari Historical Ad Archive

- R-ANOMALY-VOLUME-NOT-STRATEGY: Volume spike ≠ A/B testing — bandingkan
- dengan gradual rollout pattern
- R-ANOMALY-STOP-NOT-FAILURE: Mass pause ≠ performa — cek rejection
- history dan timing
- R-ANOMALY-OVERLAP-HEDGE: Overlap = revenue insurance. Hard cutover
- tanpa overlap = reactive
- R-ANOMALY-TIMING-PRESSURE: <3 minggu proof window sebelum sunset =
- pressure signal
- R-ANOMALY-DANGEROUS-ASSUMPTIONS: Setiap analisis wajib debunk 5
- inferensi umum
- R-ANOMALY-VERIFICATION-GAPS: Wajib include platform distribution shift,
- budget taper, policy flags, messaging delta, resurrection pattern
<!-- AI-LEARN-RULES:END -->
