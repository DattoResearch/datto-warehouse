# Datto Data Warehouse — Competitive Advantage Blueprint

_Riset: 2026-12-10 · Status: **DRAFT — menunggu persetujuan, belum ada kode/dataset yang diubah**_

Dokumen ini menjawab satu pertanyaan: **di mana kompetitor secara struktural gagal melayani AI engineer solo, dan bagaimana Datto memenangkan ceruk itu dengan biaya ~nol?**

---

## 0. Metodologi & status verifikasi

Riset dijalankan 3 subagent paralel (enterprise vendors · open/community benchmarks · niche marketplaces), masing-masing wajib menyertakan URL sumber dan menulis `unknown` bila tidak ada bukti.

Supaya jujur soal keandalan, klaim dibagi dua:

| Tanda | Arti |
|---|---|
| **[V]** | Saya verifikasi sendiri langsung (HTTP/fetch) saat menulis dokumen ini |
| **[C]** | Dikutip subagent beserta URL sumber; **belum** saya verifikasi ulang |

Yang **[V]** sejauh ini:
- `scale.com/pricing` → **HTTP 301 → `/demo`** (tidak ada halaman harga).
- Bright Data docs: **"Dataset Marketplace purchases have a minimum order of $250"**, media **$2.00/GB**, Parquet dikirim via email/API/webhook/cloud destination.
- `datarade`/`defined.ai`/`surgehq` detail lain: **[C]** (fetch saya tidak menemukan angka yang sama — halaman berbasis JS), jadi diperlakukan sebagai klaim bersumber, bukan fakta terverifikasi.

**Angka internal Datto (terukur dari `data/datasets.json`, bukan estimasi):**

| Metrik | Nilai |
|---|---|
| Dataset live | 17 pack + 1 bundle |
| Total baris | **47.775** |
| Total anotasi | **509.806** |
| Nilai katalog satuan | **$1.203** |
| Harga All-Access | **$199** (83% diskon vs beli satuan) |
| Biaya per 1.000 baris | **$25,18** (satuan) → **$4,17** (bundle) |
| Biaya per 1.000 anotasi | **$2,36** (satuan) → **$0,39** (bundle) |
| Pembayaran | PayPal (live) + Solana USDC/USDT; Stripe dimatikan (Indonesia) |
| Pengiriman | R2 signed grant, detik, 0 biaya egress keluar |

---

## 1. Executive Matrix — Competitor Teardown

### 1A. Enterprise data vendors

| Kompetitor | Kelebihan | Celah / Kelemahan Fatal | Peluang untuk Datto |
|---|---|---|---|
| **Scale AI** | Merek & kapasitas program besar; dipakai frontier lab | `scale.com/pricing` **301 → /demo** [V]; tidak ada katalog dataset yang bisa dibeli; estimasi kontrak minimum ~$50K (data pihak ketiga, bukan publik) [C] | Jadi "anti-Scale": harga tampil, bayar kartu/USDC, file dalam detik, tanpa rapat |
| **Surge AI** | Kualitas data RLHF untuk lab besar | `surgehq.ai/pricing` **404** [C]; tidak ada format/lisensi/ETA publik; jalur = kontak tim | Publikasikan semua yang mereka sembunyikan: harga, skema, sample rows, lisensi |
| **Labelbox** | Reposisi ke agent sessions (Recursion) | Tidak menjual dataset sama sekali; billing per jam sesi; harus punya role admin/billing | Jual **artefak** (Parquet + schema card), bukan platform |
| **Turing** | Katalog OTS dengan jumlah task & skor benchmark | Katalog menampilkan jumlah task **tanpa harga & tanpa tombol beli**; satu-satunya CTA "Request dataset samples" [C] | Taruh harga di sebelah jumlah baris — pembeli yang kabur dari form itu milik kita |
| **Defined.ai** | Sample gratis dengan struktur identik dataset; lisensi perpetual untuk model komersial | Pembayaran **ACH/bank**, dana cair 2–3 hari sebelum kirim [C]; katalog di balik login; quote-only | Kecepatan: PayPal/USDC cair dalam detik, harga publik, preview publik |
| **Bright Data** | Satu-satunya yang transparan: **minimum order $250** [V], 5 format termasuk Parquet [V], pengiriman instan | Menjual **record mentah hasil scrape** (bukan data task-ready); harga per record (slider volume); $250 floor > bundle Datto $199 | Bundle $199 **lebih murah daripada minimum order kompetitor**, dan sudah teranotasi |

### 1B. Open / community

| Kompetitor | Kelebihan | Celah / Kelemahan Fatal | Peluang untuk Datto |
|---|---|---|---|
| **Hugging Face Datasets** | Distribusi gratis, viewer, `load_dataset()` | Tidak ada skema wajib; lisensi opsional (~39% dari 300 dataset terpopuler tanpa tag lisensi) [C]; repo mutasi in-place tanpa revision id; viewer rusak untuk screenshot resolusi tinggi [C] | Rilis Parquet **ber-hash, ber-revisi, ber-skema** — hal yang git host tidak bisa jamin |
| **Kaggle Datasets** | Jangkauan besar, API/CLI | Lisensi dropdown + free-text (~16,5% sampel GUI-adjacent "Unknown/Other") [C]; tak ada konsep split/koordinat; kualitas = skor self-reported | Kontrak skema + split group-safe + field lisensi machine-readable |
| **OSWorld** | Benchmark computer-use paling diakui | **Tidak punya anotasi grounding sama sekali** (tak ada bbox/point) [C]; 1 task = 1 evaluator kustom; validitas bergantung situs live yang lapuk (~26% URL sampel tak reachable) [C] | Datto menyediakan **label per-elemen + state beku** yang OSWorld sengaja tidak punya |
| **Mind2Web** | Skala & variasi domain bagus | Bbox disimpan sebagai **string** (`"x,y,w,h"`) di dalam field JSON-string [C]; `pos_candidates` bisa kosong (baris tanpa label); snapshot 2023, target sudah tutup/redirect [C] | Kolom bbox bertipe, jaminan tiap baris punya label, split per-situs |
| **ScreenSpot / -Pro** | Standar de-facto GUI grounding | Label salah masih terbuka di issue tracker (3 label salah, 1 pasangan kontradiktif, 2 near-duplicate) [C]; piksel absolut tergantung resolusi/DPI; 6 mirror, 3 tanpa lisensi [C] | SHA-256 dedupe + **erratum log** + ruang koordinat 0–1000 = jawaban langsung atas keluhan itu |
| **WebLINX** | 100K interaksi, 150+ situs | Lisensi **CC BY-NC-SA** → tak boleh dipakai komersial [C]; label aksi string `click(uid=None)`; dua rilis (1.0/1.1) tanpa mapping baris | Dataset GUI berlisensi permisif dengan koordinat ternormalisasi — persis yang lisensi mereka larang dibuat |

### 1C. Niche / paid marketplaces

| Kompetitor | Kelebihan | Celah / Kelemahan Fatal | Peluang untuk Datto |
|---|---|---|---|
| **Datarade** | Direktori 2.600+ provider, taksonomi dalam | Tanpa checkout; sel sample **disensor** + "Sign In To Preview" [C]; harga sering "upon request" | Harga publik + grid baris nyata tanpa login + URL unduh saat bayar |
| **AWS Data Exchange** | Ekosistem & docs platform kelas atas | Butuh akun AWS + IAM + region; verifikasi langganan bisa sampai **45 hari** [C]; export async ke S3 + biaya egress; refund lewat provider | "Tanpa akun, tanpa IAM, tanpa 45 hari, tanpa tagihan egress" |
| **Gumroad seller (contoh: POI $149)** | Harga publik, pengiriman instan | Klaim "SHA-256 cryptographically verified" **tanpa nilai hash** [C]; API key kedaluwarsa 30 hari [C]; `refund_policy: null` [C] | Publikasikan hash yang benar-benar ada; akses tidak kedaluwarsa; kebijakan tertulis |
| **data.world** | Katalog enterprise & integrasi | Tanpa harga publik ("Let's get started") [C]; model seat/enterprise | Halaman yang menjawab harga + sample + lisensi tanpa manusia |

**Kesimpulan pasar:** tidak ada satu pun kompetitor yang menawarkan **harga publik + preview baris nyata tanpa login + pengiriman instan + lisensi jelas + jalur CLI + komitmen perbaikan**. Itu lima hal yang bisa dimiliki Datto minggu ini dengan biaya ~nol.

---

## 2. Top 7 Unfair Advantages untuk Datto

Diurutkan **Impact Tinggi / Effort Rendah** lebih dulu.

| # | Unfair advantage | Celah kompetitor yang ditembak | Impact | Effort | Biaya |
|---|---|---|---|---|---|
| 1 | **`manifest.json` + `checksums.json` (SHA-256/baris & per-file) + `README_SCHEMA.md` per pack** | TechplayGround klaim hash tanpa nilai [C]; HF/Kaggle tak punya skema wajib | Tinggi | **Rendah** (script packer sudah punya bytes; tambah hash) | $0 |
| 2 | **Live row preview tanpa login** (20 baris nyata per pack: thumbnail + bbox + instruction) | Datarade menyensor sel & minta login [C]; AWS sample opsional | Tinggi | **Rendah** (baca dari sample HF → `preview_rows.json`) | $0 |
| 3 | **`pip install datto-data` + `datto pull <slug>`** (verifikasi hash → simpan) | Tak ada CLI di Datarade/Gumroad/AWS-DX utk solo buyer | Tinggi | **Sedang** (CLI tipis, pakai API yang sudah ada) | $0 |
| 4 | **Erratum log + Weekly Changelog ber-revisi** (`revision: 2026-W50`) | ScreenSpot issue #32 terbuka berbulan-bulan [C]; tak ada kanal perbaikan | Tinggi | **Rendah** (CHANGELOG + field `revision`) | $0 |
| 5 | **Kontrak koordinat tunggal 0–1000 + `bbox_px` opsional + `eval_grounding.py`** | Piksel absolut (ScreenSpot) vs string-dalam-string (Mind2Web) vs tanpa bbox (OSWorld) [C] | Tinggi | **Sedang** (dokumen + konverter; renderer sudah ada) | $0 |
| 6 | **Negative / failure-recovery rows** (modal menghalangi, tombol disabled, error state) | Tak ada benchmark GUI yang mengirim hard negative [C] | Tinggi | **Sedang** (generator 002/005/006 sudah menghasilkan state ini) | $0 |
| 7 | **Komposabilitas: 1 skema 17 kolom untuk 17 pack** → "latih 3 pack dengan satu loader" | HF/Kaggle: skema beda per uploader [C] | Sedang-Tinggi | **Rendah** (verifikasi + dokumentasi, bukan rewrite) | $0 |

**Kenapa ini "unfair":** kompetitor besar tidak bisa meniru #1–#4 tanpa mengubah model bisnis mereka (quote-based, enterprise-gated), dan repo open-source tidak punya insentif memelihara erratum. Datto bisa melakukannya dalam satu sprint karena semua asetnya sudah berupa Parquet terkontrol.

---

## 3. Upgrade Spesifikasi 17 Dataset Eksisting

Prinsip: **aditif, bukan destruktif.** Tidak ada perubahan kolom wajib → pipeline lama & Red-Team tetap hijau. Semua file baru masuk ke paket R2 sebagai *companion files*.

### 3.1 Companion files (semua 17 pack)

| File | Isi | Kenapa menang |
|---|---|---|
| `manifest.json` | `slug`, `revision`, `generated_at`, `rows`, `annotations`, `bytes`, `sha256_file`, `schema_version`, `coordinate_system`, `licenses[]`, `task_type` | Satu file yang menjawab "apakah file ini yang saya harapkan?" |
| `checksums.json` | `sha256` per part + `sha256` baris pertama/terakhir (spot-check) | Menutup klaim hash kosong kompetitor |
| `README_SCHEMA.md` | tipe kolom, nullability, rentang nilai, contoh 3 baris, cara split dibuat | Menggantikan "bare column list" [C] |
| `load_sample.py` | 15 baris: baca Parquet → render 5 thumbnail + bbox | "Train dalam <5 menit" |
| `LICENSE_AUDIT.csv` | (sudah ada) provenance per sumber | Kepatuhan komersial |
| `QUALITY_REPORT.json` | (sudah ada) hasil audit nyata | Bukti, bukan klaim |

### 3.2 Upgrade per klaster

| Klaster | Pack | Tambahan spesifik | Effort | Risiko |
|---|---|---|---|---|
| **GUI grounding** | 001, 002, 005, 006, 011, 015 | `bbox_px` (selain `bbox_1000`), `viewport{w,h}`, `element_role`, `negative: bool`, `state` (`default/modal-open/error/disabled`), `action_hint` | Sedang | Rendah (kolom baru) |
| **Modal & form recovery** | 002, 005 | `recovery_action` (cara menutup/memperbaiki), pasangan `before/after` state | Rendah | Rendah |
| **Document parsing** | 007, 012, 016, 018 | `page_number`, `reading_order` tervalidasi, `table_cells[{r,c,text}]`, `dpi`, `structured_extraction` skema-kaku | Sedang | Sedang (validasi wajib) |
| **Chart QA** | 009 | `chart_type`, `axis_ranges`, `tolerance`, jumlah `qa_pairs` di manifest | Rendah | Rendah |
| **Fotografi (tanpa bbox)** | 008, 010, 013, 014, 017, 019 | `class_label`, `source_id`, `attribution`, `caption_style`, tetap `region_annotations: none` | Rendah | Rendah |

### 3.3 Yang **tidak** disentuh tanpa persetujuan
`functions/_lib/catalog.js` (harga), middleware keamanan, endpoint pembayaran, Red-Team suite. Semua perubahan di atas adalah **file pendamping + kolom aditif**.

---

## 4. 5 Rekomendasi Mini-Pack Baru (Phase 2 & 3)

Kriteria: celah pasar lebar + bisa diproduksi di satu laptop + harga impulsif.

| # | Slug usulan | Isi | Celah pasar yang ditembak | Effort (indie) | Harga |
|---|---|---|---|---|---|
| 1 | `020-modal-obstruction-recovery` | 800–1.200 layar: modal/overlay/cookie-wall menghalangi target + `recovery_action` & state before/after | Tidak ada dataset publik yang mengajarkan **cara keluar** dari obstruction; benchmark hanya menilai klik | Rendah (generator 002 + variasi overlay) | $39 |
| 2 | `021-form-validation-error-states` | 1.000+ layar multi-step dengan error validasi inline, pesan per-field, dan aksi perbaikan | Agent gagal di form validasi; tak ada korpus error-state berlabel | Rendah (reuse 005) | $49 |
| 3 | `022-cli-error-fix-traces` | 1.500 pasangan (error terminal → perintah perbaikan), multi-bahasa & multi-shell | Tidak ada dataset publik berisi **fix trace** CLI; semua orang punya log, tak ada label | Sedang (render teks, file kecil) | $49 |
| 4 | `023-gui-element-attributes` | 1.200+ elemen dengan `role`, `state`, `aria`, `text`, `bbox_1000` per elemen | ScreenSpot hanya titik; OSWorld tanpa anotasi [C] — atribut per-elemen kosong di pasar | Sedang (ekstrak DOM dari capture 001/006) | $59 |
| 5 | `024-table-to-json-exact` | 1.000 tabel dokumen → JSON eksak sel-per-sel + bbox sel | Kebutuhan RAG/document-AI tinggi; dataset publik jarang punya **sel-level ground truth** | Sedang (reuse 007/012) | $59 |

**Strategi harga:** mini-pack $39–$59, dan **All-Access tetap $199** (menambah nilai, bukan menaikkan harga) — memperkuat argumen "bundle lebih murah dari minimum order satu kompetitor" [V: $250].

---

## 5. Actionable Implementation Checklist

### Lane A — Data / Product Upgrade (tanpa menyentuh kode pembayaran)
- [ ] **A1.** `datto-factory/build_companions.py`: hasilkan `manifest.json`, `checksums.json`, `README_SCHEMA.md`, `load_sample.py` untuk 17 pack → upload ke R2 di samping `<slug>.parquet`.
      *Acceptance:* 17/17 manifest ada, `sha256` cocok dengan objek R2, `audit_zero_disk.py` tetap 0 failure.
- [ ] **A2.** Tambah `revision` (format `YYYY-Www`) + tulis `CHANGELOG.md` mingguan di repo.
      *Acceptance:* setiap paket R2 punya revision yang sama dengan changelog.
- [ ] **A3.** Tambah `preview_rows.json` (20 baris nyata/pack, tanpa login) → dipakai UI preview.
      *Acceptance:* halaman detail menampilkan grid baris tanpa sign-in.
- [ ] **A4.** (Opsional, perlu approval terpisah) kolom aditif `bbox_px`, `negative`, `state` untuk pack GUI.
      *Acceptance:* `test_v5_payments` 30/30, `test_v4_suite` 19/19, Red-Team 9/9 tetap hijau.

### Lane B — DX / CLI Upgrade
- [ ] **B1.** Paket `datto-data` (Python, ~200 baris): `datto list`, `datto info <slug>`, `datto pull <slug> --grant <id>`, verifikasi SHA-256 otomatis.
- [ ] **B2.** `datto validate <file>`: cek skema vs `manifest.json` (kolom wajib, rentang bbox 0–1000, split valid).
- [ ] **B3.** Snippet 3 baris di setiap halaman produk: `pip install datto-data` → `datto pull` → `pd.read_parquet`.
      *Acceptance:* satu perintah menghasilkan file terverifikasi; waktu <5 menit dari checkout.

### Lane C — Positioning / Copywriting Upgrade
- [ ] **C1.** Banner pembanding jujur di `index.html`/`docs.html`: "Bright Data minimum order $250 [V] · AWS DX butuh akun + verifikasi hingga 45 hari [C] · Datto: $79, tanpa akun, file dalam detik".
- [ ] **C2.** Halaman `/trust` (atau seksi): No-Refund + **Full Remediation** (SLA perbaikan 7 hari untuk anomali skema, dicatat di changelog ber-revisi).
- [ ] **C3.** Satu halaman "Coordinate Contract" yang menjelaskan 0–1000, `bbox_px` opsional, dan cara konversi — menyerang langsung kekacauan skema kompetitor.

---

## 6. Risiko & batasan yang harus diakui

1. **Sample kecil ≠ bukti pasar.** 47.775 baris dan 509.806 anotasi masih jauh di bawah dataset enterprise; nilai jual Datto adalah *kesiapan pakai*, bukan volume.
2. **Klaim ber-tanda [C] belum saya verifikasi ulang** — sebelum dipakai di copywriting publik, tiap angka kompetitor wajib dicek ulang satu per satu (terutama harga Datarade/Defined.ai dan persentase lisensi HF/Kaggle).
3. **Mini-pack menambah beban pemeliharaan** — 5 pack baru berarti 5 changelog, 5 manifest, 5 audit. Jalankan maksimal 2 per sprint.
4. **No-Refund tetap berisiko** untuk pembeli baru; kompensasinya harus *bukti* (preview, hash, erratum), bukan janji.
5. **Zero-regression**: semua item Lane A/B/C di atas tidak menyentuh `catalog.js`, middleware keamanan, atau endpoint pembayaran sampai disetujui.

---

## 7. Ringkasan satu paragraf

Kompetitor enterprise menyembunyikan harga di balik `Contact Sales` (Scale: `/pricing` → `/demo` **[V]**), open benchmark tidak punya kontrak skema (bbox sebagai string, label salah menahun, tanpa dedupe), dan marketplace berbayar tidak mengizinkan inspeksi baris nyata sebelum bayar (sample disensor, login dulu). Datto sudah punya tiga hal yang tidak dimiliki mereka: **harga publik + pembayaran instan (PayPal/USDC) + pengiriman R2 dalam detik**. Yang belum dimiliki adalah **bukti** — manifest ber-hash, skema tertulis, preview tanpa login, erratum ber-revisi, dan CLI. Ketujuhnya berbiaya ~$0 dan bisa dikirim dalam satu sprint, dan bersama-sama mengubah "dataset murah" menjadi "satu-satunya dataset yang bisa diverifikasi sebelum dan sesudah dibeli".
