# Diagnosis: Traffic + Cold Audience + Off-Platform = CVR Rendah

## 1. Causal Diagram

```
TRAFFIC OBJECTIVE — optimasi LINK CLICKS, bukan form submission
       ↓                           (click ≠ quality visit)
Algoritma cari user "suka klik" — bukan "suka isi form"
       ↓
CTR 2.1% bagus — target algoritma tercapai
       ↓                                (vanity metric — CTR bukan konversi)
4.500 clicks → landing page eksternal → cold audience (belum siap beli)
       ↓
Bounce — hanya 12 form submission (CVR 0.27%)
       ↓
CPL Rp 425.000 — 4.500 clicks ÷ 12 leads = mahal
       ↓
ROOT CAUSE: Traffic optimasi sinyal SALAH (click ≠ intent)
            tanpa pixel maturity, algoritma tidak punya feedback konversi
```

BOTTLENECK ANALYSIS:
- Implication: Increasing Traffic budget tidak akan memperbaiki CVR 0.27% karena bottleneck bukan di volume clicks (A→I) tapi di skipped micro-conversion (I→D dan D→A). Form ads on-platform lebih efektif untuk cold audience daripada landing page eksternal tanpa tracking mature.
- Decision: Do not force all cold traffic to form yet. Gunakan Leads Lead Form on-platform untuk menangkap sinyal I→D.
- Evidence: 4.500 clicks → 12 leads (0.27% click-to-lead). Landing page eksternal tanpa pixel mature = algoritma buta.

## 2. Comparison Table

| objective | signal_quality | tracking_dependency | best_for_temperature | expected_cvr_range | minimum_requirement |
|-----------|---------------|---------------------|---------------------|-------------------|-------------------|
| **Traffic** | Rendah — click only, no post-click data | Minimal — landing page saja | Cold / TOFU | <0.5% | Landing page siap |
| **Leads** | Tinggi — form submission track penuh dalam Meta | Tidak perlu pixel — semua di Meta | Warm / MOFU-BOFU | 3-10% | Lead Form + CRM follow-up |
| **Sales** | Tinggi — purchase event, pixel maturity tinggi | Tinggi — pixel Purchase 50+/minggu | Hot / BOFU | 1-3% | Pixel Purchase 50 event/minggu |

## 3. Decision Tree (audience temperature + pixel maturity + conversion location)

```
START: Apa temperature audiens?
  │
  ├── COLD (belum kenal brand)
  │     ├── Pixel maturity high (≥50 event/minggu)? → Leads (Lead Form on-platform)
  │     └── Pixel maturity low → Engagement (warmup dulu, kumpulkan data)
  │
  └── WARM (website visitor, engaged user)
        ├── Preferred conversion location: di Meta? → Leads (Lead Form on-platform)
        └── Preferred conversion location: landing page eksternal?
              ├── Pixel Lead terverifikasi? → Leads (off-platform + pixel)
              └── Pixel Lead belum → Leads (Lead Form on-platform)
```

## 4. Edge Case

Traffic + off-platform valid hanya jika 3 kondisi terpenuhi:
1. Audience WARM (retarget dari engagement campaign sebelumnya)
2. Landing page eksternal high-trust (testimonial, case study, CTA jelas)
3. Pixel Lead event terverifikasi (algoritma dapat feedback post-click)
