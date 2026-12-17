# PROJECT_CONTEXT.md — VEKTORIS: Dashboard Prediksi Saham Perbankan (LSTM Multivariat)

> **Nama Aplikasi:** VEKTORIS (*Prediksi Saham*)
> **Judul Capstone Project:**
> *Penerapan LSTM Multivariat dengan Variasi Lookback Window untuk Prediksi Harga Penutupan Saham Sektor Perbankan Berbasis Dashboard*

Dokumen ini merupakan referensi teknis lengkap yang menjelaskan konteks proyek, identitas visual, arsitektur sistem, alur fitur, layanan Machine Learning (FastAPI), struktur database, hingga konfigurasi model aktif pada aplikasi web di folder `capstone-lstm-backup`.

---

## 1. Konteks Utama & Ruang Lingkup Aplikasi

Aplikasi web **VEKTORIS** dirancang sebagai dashboard akademik untuk memprediksi harga penutupan harian pada **4 emiten perbankan utama Indonesia (IDX)**:
- **`BBCA`** — PT Bank Central Asia Tbk
- **`BBRI`** — PT Bank Rakyat Indonesia (Persero) Tbk
- **`BMRI`** — PT Bank Mandiri (Persero) Tbk
- **`BBNI`** — PT Bank Negara Indonesia (Persero) Tbk

### Prinsip Kerja Model di Web
- **Purely Pre-Trained Base Model dari Google Colab:** Website ini tidak melakukan proses *training* di server web. Seluruh prediksi menggunakan *base model* **Bidirectional LSTM Multivariat** yang telah dilatih dan divalidasi di Google Colab, lalu diekspor menjadi artefak `.keras`, scaler `.pkl`/`.joblib`, dan metadata `.json`.
- **Satu Lookback Terbaik per Emiten (Bukan Eksperimen Perbandingan di Web):** Dari variasi eksperimen *lookback window* (`21`, `42`, `63`, `126` hari perdagangan), setiap emiten pada website hanya mengaktifkan dan menggunakan **satu lookback window terbaik** hasil eksperimen:
  - `BBCA`: **42 hari** perdagangan
  - `BBRI`: **42 hari** perdagangan
  - `BMRI`: **42 hari** perdagangan
  - `BBNI`: **126 hari** perdagangan

---

## 2. Arsitektur Sistem & Stack Teknologi

```mermaid
flowchart LR
    User["Browser (Blade + Livewire 4 + Alpine.js + ApexCharts)"] -->|"HTTP / Livewire AJAX"| Laravel["Backend Laravel 12 (Port 8000)"]
    Laravel -->|"Eloquent Read/Write"| DB[("SQLite database/database.sqlite")]
    Laravel -->|"HTTP REST (PredictionService & YfinanceClient)"| FastAPI["ML Service FastAPI (Port 8001)"]
    FastAPI -->|"Read-Only SQLite URI (?mode=ro)"| DB
    FastAPI -->|"Load .keras, .pkl/.joblib, .json"| Models["ml_services/models/"]
    FastAPI -->|"yfinance.download()"| YF["Yahoo Finance API (.JK)"]
```

### Stack Teknologi
- **Backend Web:** PHP `^8.2`, Laravel Framework `^12.0`, Livewire `^4.4`, `barryvdh/laravel-dompdf` `^3.1`.
- **Frontend:** Blade Templates, Alpine.js (bawaan Livewire), Tailwind CSS `^4.3.5` (`@tailwindcss/vite`), Vite `^7.0.7`, ApexCharts `^8.8.2`.
- **Database:** SQLite (`database/database.sqlite`).
- **ML Microservice (`ml_services/`):** Python `3.10–3.12`, FastAPI `>=0.110`, Uvicorn `>=0.29`, TensorFlow/Keras `>=2.16` (format `.keras` Keras 3), scikit-learn, joblib, pandas, numpy, yfinance.

---

## 3. Branding, Palet Warna & Aset Visual

### A. Identitas VEKTORIS
- **Logo Utama:** `public/images/vektoris-logo.png` (ikon huruf **V** bergradasi biru tua ke hijau terang dengan panah naik-turun, teks **VEKTORIS**, dan subteks **Prediksi Saham**). Digunakan di Navbar (`<header>`) dan Footer (`<footer>`) pada `resources/views/components/layouts/app.blade.php`.
- **Ikon & Favicon:** `public/favicon.png` (favicon browser) dan `public/images/vektoris-icon.png` (`apple-touch-icon`).
- **Footer:** Menggunakan perataan tengah (`text-center` dengan `flex-col items-center justify-center`) menampilkan logo VEKTORIS serta disclaimer akademik bahwa hasil prediksi bukan merupakan saran investasi.

### B. Palet Warna & Tipografi (`resources/css/app.css`)
- **Font Display:** `'Bricolage Grotesque'`
- **Font Body:** `'IBM Plex Sans'`
- **Token Warna Tailwind v4 (`@theme`):**
  - `--color-ink: #051336` — Dark Navy (teks utama, judul, garis harga aktual, section gelap `#fitur`)
  - `--color-harbor: #0066CC` — Biru Elektrik (tombol aksi utama, border hover/aktif, garis prediksi LSTM, penanda *Final holdout*)
  - `--color-growth: #00E676` — Hijau Cerah (aksen indikator kenaikan harga/prediksi positif, status aktif)
  - `--color-signal: #F2A93B` — Amber (peringatan catatan teknis/SMA 7)
  - `--color-mist: #EEF4FA` — Latar section biru sangat muda & highlight baris aktif
  - `--color-paper: #F8FAFC` — Latar belakang halaman bersih

### C. Aset Logo Emiten Perbankan
Pemetaan logo ditangani oleh method `Stock::logoPath()` di `app/Models/Stock.php`:
- `BBCA` -> `public/images/banks/bbca.png`
- `BBRI` -> `public/images/banks/bbri.png`
- `BMRI` -> `public/images/banks/bmri.png`
- `BBNI` -> `public/images/banks/bbni.png`

Seluruh logo emiten ditempatkan di dalam wadah berlatar putih bersih (`bg-white` dengan border halus) dan transparan proporsional agar teks biru tua pada logo BCA, BRI, dan Mandiri tetap kontras dan jelas meskipun kartu atau baris tabel sedang dalam status aktif. Logo tampil dinamis pada:
1. Kartu emiten di Landing Page (`#saham`).
2. Dropdown pencarian emiten (Alpine.js) di Dashboard.
3. Kartu pilihan 4 emiten di Dashboard.
4. Header halaman detail emiten terpilih di Dashboard.
5. Tabel perbandingan model aktif 4 emiten di Dashboard.
6. Halaman Watchlist (`resources/views/watchlists/index.blade.php`), Kelola Model (`admin/models/index.blade.php`), dan Kelola Dataset (`admin/datasets/index.blade.php`).

---

## 4. Rute, Autentikasi & Fitur Website (`routes/web.php`)

### A. Halaman Publik & Autentikasi
1. **Landing Page (`GET /`, view `landing.blade.php`):**
   - **Hero:** Penjelasan fokus prediksi 4 bank utama Indonesia dengan base model LSTM terbaik + widget ilustrasi interaktif pemilih emiten (`BBCA · 42 hari`, `BBRI · 42 hari`, `BMRI · 42 hari`, `BBNI · 126 hari`) yang memvisualisasikan lebar area *lookback* dan titik prediksi berikutnya.
   - **Tentang Proyek (`#tentang`):** 3 kartu penjelasan (*Base model dari Google Colab*, *Arsitektur microservice*, dan *Lookback terbaik per emiten*).
   - **Saham yang Didukung (`#saham`):** 4 kartu emiten perbankan lengkap dengan logo dan tautan langsung ke `/dashboard/{ticker}`.
   - **Yang Membuat Hasilnya Bisa Dipercaya (`#fitur`):** Section dark navy (`#051336`) dengan 4 kartu (*Evaluasi walk-forward & holdout*, *Metrik & akurasi terbuka*, *Proyeksi & analisa teknikal*, serta *Ekspor CSV dan PDF*).
2. **Login & Signup (`GET/POST /login`, `GET/POST /signup`):**
   - `LoginController`: Validasi form, proteksi rate-limiting (`throttle:5,1`), regenerasi session (`$request->session()->regenerate()`), serta pesan error terstruktur di form.
   - `SignupController`: Mendaftarkan akun baru dengan role bawaan `visitor` dan password di-*hash* otomatis; langsung mengarahkan ke halaman verifikasi OTP.
3. **Verifikasi Akun OTP (`GET/POST /verify-account`, `POST /verify-account/resend`):**
   - `OtpVerificationController` & `OtpService`: Mengirim OTP 6 digit ke email pengguna (disimpan dalam bentuk *hash* di kolom `otp_code`), disertai batas kedaluwarsa (`otp_expires_at`), batas percobaan (`otp_attempts`), serta rate-limiter verifikasi (`throttle:6,1`) dan kirim ulang (`throttle:3,1`).
   - Seluruh rute dashboard, ekspor, dan watchlist dilindungi middleware `['auth', 'verified']`.

### B. Dashboard Prediksi Saham (`GET /dashboard/{ticker?}`)
Diimplementasikan oleh komponen Livewire `App\Livewire\StockPrediction` dan view `resources/views/livewire/stock-prediction.blade.php`.

#### Alur Pemuatan Dua Tahap (Non-Blocking UX)
1. Saat halaman dibuka, Livewire memanggil `mount(?string $ticker)` (default `'BBCA'`, otomatis memilih model aktif dengan `wfv_mape` terendah via `alignLookback()`) dan merender kerangka *skeleton*.
2. `wire:init="init"` memuat data historis dari SQLite via `PredictionService::series()` dan `PredictionService::technical()`, lalu mengirim event browser `prediction-loaded` dan `technical-loaded`.
3. Setelah ApexCharts selesai menggambar grafik utama (`chart.render()`), Alpine memanggil `$wire.loadForecast()`. Laravel kemudian memanggil FastAPI `/predict` dengan `horizon = 20` (disimpan di cache Laravel selama 10 menit dengan kunci `lstm:forecast:{ticker}:{lookback}:{horizon}`). Menggeser slider horizon `1–20` hari tidak memanggil API ulang karena data 20 hari dipotong langsung di sisi backend (`array_slice`).
4. Jika layanan Python tidak aktif, grafik historis, metrik evaluasi, dan analisa teknikal tetap berjalan normal dari SQLite.

#### Komponen Dashboard
- **Dropdown Pencarian & Kartu Pilihan Emiten:** Memfilter daftar 4 emiten (`BBCA`, `BBRI`, `BMRI`, `BBNI`) berdasarkan kode ticker atau nama bank secara instan di browser, disertai kartu 4 emiten berlogo.
- **Header Detail Saham & Ekspor:** Menampilkan logo bank, ticker, nama perusahaan, badge lookback model aktif, serta tombol **Unduh CSV** dan **Unduh PDF**.
- **Grafik Interaktif LSTM (ApexCharts):**
  - **Harga Aktual** (`#051336`, garis solid) — seluruh riwayat `close` dari `stock_prices` (atau fallback `predictions.actual_price`).
  - **Prediksi LSTM** (`#0066CC`, garis solid) — prediksi historis fase `holdout` dari tabel `predictions`.
  - **Proyeksi ke Depan** (`#00C853`, garis putus-putus) — tersambung dari harga penutupan aktual terakhir untuk 1–20 hari bursa ke depan.
  - **Garis Penanda `Final holdout`:** Anotasi vertikal pada awal periode pengujian *holdout*.
  - **Custom Hover Tooltip:** Menampilkan tanggal, Harga Aktual, Prediksi LSTM, Proyeksi ke depan, serta perhitungan **Selisih (Rp)** dan **Akurasi (%)** ($100\% - \text{APE}$) jika data aktual dan prediksi tersedia pada tanggal tersebut.
- **Prediksi Hari Bursa ke Depan (Slider Horizon 1–20 Hari):**
  - 4 Kartu Ringkasan: (1) Prediksi harga hari ke-$N$ & tanggalnya, (2) Penutupan aktual terakhir, (3) Perubahan Rp & % terhadap penutupan terakhir (indikator hijau cerah untuk kenaikan), (4) Akurasi model ($100\% - \text{MAPE}$) beserta nilai `MAPE` dan `MAE`.
  - Tabel Rincian Harian: Proyeksi step `1..N`, tanggal bursa, harga prediksi, dan selisih persen terhadap penutupan terakhir.
- **Metrik Evaluasi & Tabel Perbandingan:**
  - 3 Kartu Metrik: `MAE (Rp)`, `RMSE (Rp)`, dan `MAPE (%)` (mengutamakan *walk-forward* dengan fallback otomatis ke *holdout* + keterangan nilai *Final holdout*).
  - Tabel **Model terbaik untuk `{ticker}`** (detail model aktif saham terpilih).
  - Tabel **Perbandingan model aktif 4 emiten perbankan** (logo, kode, nama bank, lookback aktif, MAE, RMSE, MAPE *walk-forward*, MAPE *holdout*, dan status/tombol pilih cepat).
- **Analisa Teknikal Client-Side (`resources/js/technical-analysis.js`):**
  - Dihitung sepenuhnya di browser dari deret `[t_ms, open, high, low, close, volume]` tanpa request ulang ke server saat mengganti filter.
  - 3 panel chart tersinkron (`group: 'ta'`):
    1. **Harga (`ta-price`):** Candlestick OHLC (atau garis penutupan pada mode `close_only`), garis **SMA 7, 14, 20, 50** yang dapat di-toggle, dan deteksi otomatis garis **Support (S)** & **Resistance (R)** berbasis *pivot clustering* (toleransi `1%`, maksimal 3 level masing-masing).
    2. **Volume (`ta-volume`):** Bar volume hijau/merah + garis **Volume MA 20**.
    3. **MACD (`ta-macd`):** MACD `(12, 26, 9)` dengan histogram, garis MACD, dan garis Signal.
  - Filter rentang waktu: `3M`, `6M`, `1Y`, `All`.

### C. Ekspor Laporan (`GET /export/{ticker}/{lookback}/{format}`)
Diimplementasikan oleh `App\Http\Controllers\ExportController`:
- **CSV:** Menggunakan *streaming download* (`cursor()`), diawali UTF-8 BOM agar terbaca rapi di Excel, menyertakan metadata metrik pada baris komentar `#` (kompatibel dengan `pandas.read_csv(file, comment='#')`), serta seluruh baris `tanggal, fase, fold, harga_aktual, harga_prediksi, abs_error, pct_error`.
- **PDF:** Menggunakan `barryvdh/laravel-dompdf` dengan view `resources/views/exports/prediction.blade.php` yang merangkum metrik WFV/Holdout serta daftar prediksi fase `holdout` dan `forecast`.

### D. Panel Administrator (`middleware: admin`)
1. **Kelola Pre-Trained Model (`/admin/models` — `PreTrainedModelController`):**
   - Daftar model aktif/nonaktif lengkap dengan logo emiten, lookback, path file, MAPE, dan status.
   - Tambah & Ubah model: mengunggah file `.keras`/`.h5` (maks 50 MB), scaler `.joblib` (maks 10 MB), dan opsional metadata `.json` (maks 1 MB) ke `ml_services/models/`.
   - `ModelMetadataReader` otomatis mengekstrak metrik `wfv_*` dan `holdout_*` dari struktur JSON bertingkat.
   - Setelah simpan/update, sistem otomatis menghapus cache proyeksi (`forgetForecasts`) dan memanggil `/evaluate` (`syncHoldoutPredictions`) untuk mengisi tabel `predictions` serta metrik *holdout*.
   - Hapus model menghapus record database (cascade ke `predictions`) sekaligus menghapus berkas fisiknya (khusus model per emiten `price_scaled`).
2. **Kelola Dataset OHLCV (`/admin/datasets` — `DatasetController` & `YfinanceClient`):**
   - Tabel status dataset untuk keempat bank (logo, tanggal awal, tanggal akhir, total baris OHLCV, model aktif).
   - **Tombol Update (`POST /admin/datasets/{stock}/refresh`):** Menarik data OHLCV terbaru dari Yahoo Finance lewat endpoint `/fetch-ohlcv` dimulai dari `data_end_date - 7 hari` hingga tanggal hari ini agar nilai penutupan sementara hari terakhir ikut terkoreksi, lalu melakukan `upsert` ke `stock_prices` dan memperbarui kolom ringkasan di `stocks`.
   - Proteksi penghapusan: emiten dengan model `price_scaled` tidak dapat dihapus penuh sebelum modelnya dihapus terlebih dahulu.

### E. Fitur Tersedia di Backend (Disembunyikan Sementara di UI)
Fitur berikut sudah lengkap secara controller, rute, dan view, namun tautannya di UI sementara dikomentari agar fokus pengujian tertuju pada 4 emiten bank inti:
1. **Watchlist (`WatchlistController`, `resources/views/watchlists/index.blade.php`):** Menyimpan dan memantau daftar saham pilihan user (sudah dilengkapi logo bank).
2. **Tambah Emiten Baru via Yahoo Finance (`POST /admin/datasets/fetch`) & Unggah CSV Manual (`POST /admin/datasets`):** Tersedia di controller dan di-hidden di tampilan admin dataset.
3. **Model General Multi-Emiten (`general_return`) & Transfer Learning:** Didukung di skema DB (`is_transfer`, `base_model_id`, `model_type`), `PreTrainedModelController`, dan `ml_services/main.py`.

---

## 5. Layanan Machine Learning (`ml_services/main.py`)

Layanan Python FastAPI berjalan pada `http://127.0.0.1:8001` (dikonfigurasi lewat `LSTM_API_URL` di `config/services.php`) dan membuka koneksi SQLite dalam mode *read-only* (`?mode=ro`) agar tidak mengunci database saat Laravel melakukan transaksi tulis.

### Arsitektur & Rekayasa Fitur Model Aktif
Berdasarkan `ml_services/models/metadata_{TICKER}.json`:
- **Arsitektur:** `Bidirectional(LSTM 64, return_sequences) -> Dropout 0.2 -> LSTM 32 -> Dense 16 relu -> Dense 1`
- **Loss & Optimizer:** `huber` loss, `Adam(lr=0.001)`
- **Training Multi-Seed:** Dilatih menggunakan 3 seed (`[42, 52, 62]`) pada data historis `2021-12-07` s.d. `2025-11-05` dan periode holdout `2025-11-06` s.d. `2026-11-06` (`240` hari perdagangan).
- **12 Fitur Multivariat (`_build_ohlcv_features`):**
  1. `Open`
  2. `High`
  3. `Low`
  4. `Close`
  5. `Volume_Log`: $\ln(1 + \text{Volume})$
  6. `Log_Return`: $\ln(\text{Close}_t / \text{Close}_{t-1})$
  7. `HL_Spread`: $(\text{High} - \text{Low}) / \text{Close}$
  8. `OC_Change`: $(\text{Close} - \text{Open}) / \text{Open}$
  9. `SMA_5_Ratio`: $\text{Close} / \text{SMA}_5(\text{Close})$
  10. `SMA_20_Ratio`: $\text{Close} / \text{SMA}_{20}(\text{Close})$
  11. `RSI_14`: Relative Strength Index periode 14
  12. `Volume_Change`: persentase perubahan volume harian
- **Target, Scaling & Rekonstruksi Harga:**
  - Target model adalah `log_return_t+1` yang distandarkan menggunakan `y_scaler` / `target_scaler`.
  - Input fitur di-scale dengan `x_scaler` / `feature_scaler` dan dibatasi oleh `x_clip` (jika ada di bundle scaler).
  - Harga penutupan direkonstruksi dengan rumus:
    $$\widehat{\text{Close}}_t = \text{Close}_{t-1} \times \exp(\alpha \times \hat{r}_t)$$
    dengan $\alpha$ (`return_shrinkage_alpha`) bernilai `1.0` pada metadata keempat bank.
  - Untuk proyeksi rekursif $1..20$ hari ke depan (`/predict`), tanggal bursa berikutnya dimajukan menggunakan `pd.offsets.BDay(1)` (melewati akhir pekan; libur bursa belum diperhitungkan), dan OHLCV sintetis hari prediksi (`Open = prev_price`, `High = max(prev_price, price)`, `Low = min(prev_price, price)`, `Close = price`, `Volume = last_vol`) ditambahkan kembali ke jendela untuk menghitung fitur langkah berikutnya.

### Konfigurasi & Metrik Model Aktif Saat Ini (Data SQLite)

| Ticker | Nama Emiten | Lookback Aktif | File Model & Scaler | Data OHLCV (Baris & Rentang) | WFV MAE (Rp) | WFV RMSE (Rp) | WFV MAPE (%) | Holdout MAE (Rp) | Holdout RMSE (Rp) | Holdout MAPE (%) |
|---|---|---|---|---|---|---|---|---|---|---|
| **BBCA** | PT Bank Central Asia Tbk | `42` hari | `model_BBCA.keras`, `scaler_BBCA.pkl`, `metadata_BBCA.json` | 1.213 (`2021-11-10` s.d. `2026-11-27`) | 105,5734 | 137,8884 | 1,2448% | 106,6281 | 148,3595 | 1,7082% |
| **BBRI** | PT Bank Rakyat Indonesia (Persero) Tbk | `42` hari | `model_BBRI.keras`, `scaler_BBRI.pkl`, `metadata_BBRI.json` | 1.198 (`2021-11-10` s.d. `2026-11-06`) | 58,5812 | 77,1718 | 1,6202% | 48,0342 | 69,1214 | 1,5459% |
| **BMRI** | PT Bank Mandiri (Persero) Tbk | `42` hari | `model_BMRI.keras`, `scaler_BMRI.pkl`, `metadata_BMRI.json` | 1.213 (`2021-11-10` s.d. `2026-11-27`) | 75,3679 | 99,5401 | 1,6387% | 63,5480 | 91,6615 | 1,5258% |
| **BBNI** | PT Bank Negara Indonesia (Persero) Tbk | `126` hari | `model_BBNI.keras`, `scaler_BBNI.pkl`, `metadata_BBNI.json` | 1.198 (`2021-11-10` s.d. `2026-11-06`) | 66,9060 | 88,0354 | 1,6931% | 55,7394 | 79,6816 | 1,5322% |

*(Catatan: Folder `ml_services/models/` juga menyimpan artefak `bundle_{TICKER}.joblib` serta cadangan model `bbca_21` dan `bbca_126`, namun yang berstatus aktif di tabel `pre_trained_models` adalah tepat 1 model terbaik per emiten di atas).*

### Endpoint FastAPI
| Endpoint | Parameter | Fungsi |
|---|---|---|
| `GET /health` | — | Mengecek status layanan dan keberadaan file `database.sqlite`. |
| `GET /predict` | `ticker` (4 huruf), `lookback` ($\ge 1$), `horizon` (`1..20`, default `1`) | Menghasilkan proyeksi harga rekursif `1–20` hari bursa ke depan dari `stock_prices` terbaru. |
| `GET /evaluate` | `ticker` (4 huruf), `lookback` ($\ge 1$) | Menghitung prediksi *holdout* (20% data terakhir) dan metrik `mae`, `rmse`, `mape`. |
| `GET /fetch-ohlcv` | `symbol` (otomatis tambah `.JK` jika 4 huruf), `start`, `end` (`YYYY-MM-DD`) | Mengambil data OHLCV harian mentah (`auto_adjust=False`) dan nama perusahaan dari Yahoo Finance (`yfinance`). |

*Cache model (`maxsize=8`) dan scaler (`maxsize=16`) memakai kunci `(path, mtime)`, sehingga pembaruan berkas di `ml_services/models/` otomatis dimuat ulang tanpa restart Uvicorn.*

---

## 6. Struktur Skema Database (`database/migrations/`)

1. **`users`** (ditambah kolom di `2026_11_13_000001_add_role_and_otp_to_users_table.php`):
   - `role` (`enum: 'administrator', 'visitor'`, default `'visitor'`), `otp_code` (hash), `otp_expires_at`, `otp_attempts`, dan `email_verified_at`.
2. **`stocks`**:
   - `ticker` (`unique`, panjang 10), `name`, `sector` (default `'Perbankan'`), `data_start_date`, `data_end_date`, `total_observations`.
3. **`stock_prices`**:
   - `stock_id` (FK cascade), `date`, `open`, `high`, `low`, `close`, `volume` (`unique(stock_id, date)`).
4. **`pre_trained_models`**:
   - `stock_id` (FK cascade), `lookback_window`, `file_path`, `file_format` (`keras`/`h5`), `model_type` (`price_scaled`/`general_return`), `architecture` (JSON), `wfv_folds` (default `3`), `wfv_mae`, `wfv_rmse`, `wfv_mape`, `holdout_mae`, `holdout_rmse`, `holdout_mape`, `trained_at`, `is_active`, `is_transfer`, `base_model_id` (`unique(stock_id, lookback_window)`).
5. **`predictions`**:
   - `pre_trained_model_id` (FK cascade), `stock_id` (FK cascade), `date`, `phase` (`validation`/`holdout`/`forecast`), `fold`, `actual_price`, `predicted_price`, `abs_error`, `pct_error` (`unique(pre_trained_model_id, date)`).
6. **`watchlists`**:
   - Menyimpan relasi `user_id` dan `stock_id` untuk daftar pantauan pengguna.

---

## 7. Struktur Direktori Inti

```text
capstone-lstm-backup/
├── app/
│   ├── Console/Commands/           # ImportLstmResults.php, ImportOhlcv.php
│   ├── Http/Controllers/
│   │   ├── Admin/                  # DatasetController.php, PreTrainedModelController.php
│   │   ├── Auth/                   # LoginController.php, SignupController.php, OtpVerificationController.php
│   │   ├── ExportController.php    # Ekspor CSV & PDF
│   │   └── WatchlistController.php
│   ├── Livewire/
│   │   └── StockPrediction.php     # Komponen utama dashboard prediksi
│   ├── Models/                     # User, Stock (+ logoPath()), StockPrice, PreTrainedModel, Prediction, Watchlist
│   └── Services/                   # PredictionService, ModelMetadataReader, YfinanceClient, OhlcvCsvParser, OtpService
├── database/
│   ├── database.sqlite             # Database SQLite utama
│   └── migrations/                 # Skema tabel & alter migrations
├── ml_services/
│   ├── main.py                     # Server FastAPI ML (/health, /predict, /evaluate, /fetch-ohlcv)
│   ├── requirements.txt
│   └── models/                     # Artefak model .keras, scaler .pkl/.joblib, dan metadata .json
├── public/
│   ├── favicon.png
│   └── images/
│       ├── vektoris-logo.png
│       ├── vektoris-icon.png
│       └── banks/                  # bbca.png, bbri.png, bmri.png, bbni.png
├── resources/
│   ├── css/app.css                 # Tailwind v4 @theme token warna VEKTORIS
│   ├── js/technical-analysis.js    # Kalkulasi & rendering SMA, SnR, Volume, MACD
│   └── views/
│       ├── components/layouts/app.blade.php
│       ├── landing.blade.php
│       ├── livewire/stock-prediction.blade.php
│       ├── admin/{datasets,models}/
│       ├── auth/{login,signup,verify-account}.blade.php
│       ├── exports/prediction.blade.php
│       └── watchlists/index.blade.php
└── routes/web.php
```

---

## 8. Cara Menjalankan & Memelihara Proyek Secara Lokal

Pastikan konfigurasi `.env` mengarah ke SQLite dan layanan Python lokal (`LSTM_API_URL=http://127.0.0.1:8001`). Jalankan **3 terminal terpisah** di direktori `capstone-lstm-backup/`:

1. **Backend Laravel (Port 8000):**
   ```powershell
   php artisan serve
   ```
2. **Frontend Vite (Asset Bundler):**
   ```powershell
   npm run dev
   ```
   *(Untuk build produksi: `npm run build`)*
3. **ML Service Python FastAPI (Port 8001):**
   ```powershell
   cd ml_services
   python -m uvicorn main:app --host 127.0.0.1 --port 8001
   ```

### Perintah Artisan Tambahan
- `php artisan lstm:import-results` — Mengimpor hasil evaluasi/prediksi ke database.
- `php artisan lstm:import-ohlcv` — Mengimpor data harga historis OHLCV ke `stock_prices`.
- `php artisan view:clear` / `php artisan view:cache` — Membersihkan dan mengompilasi ulang cache template Blade.
