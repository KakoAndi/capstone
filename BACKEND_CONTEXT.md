# BACKEND_CONTEXT.md — Dokumentasi Teknis Back-End VEKTORIS

Dokumen ini disusun khusus sebagai referensi teknis dan konteks penulisan laporan Capstone Project untuk **peran (role) Back-End Developer** pada aplikasi web **VEKTORIS (*Prediksi Saham*)** di folder `capstone-lstm-backup`.

> **Judul Proyek:**
> *Penerapan Bidirectional Long Short-Term Memory (BiLSTM) Multivariat dengan Variasi Lookback Window untuk Prediksi Harga Penutupan Saham Sektor Perbankan Berbasis Dashboard*
>
> **Ruang Lingkup Dokumen:**
> Menjelaskan keseluruhan arsitektur back-end yang menopang fitur dan isian **yang terlihat pada halaman UI** untuk **4 emiten sektor perbankan** (`BBCA`, `BBRI`, `BMRI`, `BBNI`), yaitu Landing Page, Autentikasi & Verifikasi Akun (OTP), Dashboard Prediksi & Analisa Teknikal, serta Ekspor Laporan (CSV & PDF). Fitur back-end yang disembunyikan dari UI pengguna (seperti panel admin kelola model/dataset, penarikan data real-time Yahoo Finance, dan watchlist) tidak dibahas dalam dokumen ini.

---

## 1. Peran & Tanggung Jawab Back-End dalam Sistem

Bagian Back-End bertanggung jawab merancang dan mengimplementasikan arsitektur server, skema basis data, sistem autentikasi dan verifikasi akun, logika penyajian data deret waktu dan metrik evaluasi, integrasi antarlayanan (*microservice communication*) dengan layanan Machine Learning Python, mekanisme *caching* dan *graceful degradation*, serta layanan ekspor laporan.

### Stack Teknologi Back-End
Berdasarkan `composer.json`, `config/services.php`, `.env.example`, dan `ml_services/requirements.txt`:
- **Web Framework:** **PHP `^8.2`** + **Laravel Framework `^12.0`**.
- **Server-Driven Reactive Layer:** **Livewire `^4.4`** (`App\Livewire\StockPrediction`) untuk menangani pemuatan data bertahap, pergantian emiten, dan pembaruan slider horizon tanpa *full-page reload*.
- **Basis Data & Penyimpanan Sesi/Cache:** **SQLite** (`database/database.sqlite`), dengan `SESSION_DRIVER=database` dan `CACHE_STORE=database`.
- **Ekspor Dokumen:** **`barryvdh/laravel-dompdf` `^3.1`** untuk generasi PDF serta `response()->streamDownload()` PHP untuk generasi CSV hemat memori.
- **ML Inference Microservice (`ml_services/`):** **Python `3.10–3.12`**, **FastAPI `>=0.110`**, **Uvicorn `>=0.29`**, **TensorFlow/Keras `>=2.16`** (format model `.keras`), **scikit-learn**, **joblib**, **pandas**, dan **numpy**.

---

## 2. Arsitektur Back-End (*Two-Service Architecture*)

Sistem menggunakan arsitektur **dua layanan terpisah** (*decoupled*) untuk memisahkan tanggung jawab web application (PHP/Laravel) dengan komputasi inferensi jaringan saraf tiruan (Python/TensorFlow):

```mermaid
flowchart LR
    Browser["Browser (Blade + Livewire 4 + Alpine.js + ApexCharts)"] -->|"HTTP / Livewire AJAX"| Laravel["Laravel 12 Web Backend (Port 8000)"]
    Laravel -->|"Eloquent ORM (Read/Write)"| DB[("SQLite database/database.sqlite")]
    Laravel -->|"Database Cache (10 menit)"| DB
    Laravel -->|"HTTP GET /predict (Timeout 45s)"| FastAPI["Python FastAPI ML Service (Port 8001)"]
    FastAPI -->|"SQLite URI Read-Only (?mode=ro)"| DB
    FastAPI -->|"Load & LRU Cache (.keras, .pkl, .json)"| Artifacts["ml_services/models/"]
```

### Mengapa Dipisah Menjadi Dua Layanan?
1. **Isolasi Ekosistem Runtime:** Model **Bidirectional LSTM Multivariat** dilatih di Google Colab menggunakan Python (TensorFlow/Keras + scikit-learn). Menyajikan inferensi melalui FastAPI memungkinkan pemuatan file asli `.keras` dan `scaler_*.pkl` secara langsung tanpa perlu konversi ke bahasa PHP.
2. **Non-Blocking & Graceful Degradation:** Halaman dashboard tetap dapat memuat grafik harga aktual, garis prediksi historis, metrik evaluasi, dan data analisa teknikal langsung dari SQLite meskipun layanan Python sedang dimatikan atau mengalami *timeout*.
3. **Akses SQLite Aman (`?mode=ro`):** FastAPI membuka koneksi SQLite dalam mode *read-only* (`sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)`), sehingga tidak menimbulkan *file lock* saat Laravel menulis sesi, cache, atau data pengguna.

---

## 3. Skema Basis Data (`database/migrations/` & `app/Models/`)

Basis data SQLite menyimpan 5 tabel utama yang menopang seluruh tampilan UI publik, autentikasi, dan dashboard:

### A. Tabel `users` (`App\Models\User`)
Ditambah kolom khusus melalui migrasi `2026_11_13_000001_add_role_and_otp_to_users_table.php` dan mengimplementasikan kontrak `MustVerifyEmail`:
| Kolom | Tipe | Keterangan |
|---|---|---|
| `id`, `name`, `email`, `password` | Standar Laravel | Password otomatis di-hash melalui cast `'password' => 'hashed'`. |
| `role` | `enum('administrator', 'visitor')` | Default `'visitor'` saat pengguna mendaftar lewat UI. |
| `email_verified_at` | `timestamp` (nullable) | Penanda bahwa proses verifikasi akun OTP telah berhasil. |
| `otp_code` | `string` (nullable) | Menyimpan **hash** dari kode OTP 6 digit (`Hash::make`), bukan teks asli. |
| `otp_expires_at` | `timestamp` (nullable) | Batas waktu kedaluwarsa OTP (10 menit). |
| `otp_attempts` | `unsignedTinyInteger` | Penghitung percobaan salah input OTP (maksimal 5 kali). |

### B. Tabel `stocks` (`App\Models\Stock`)
Dibuat oleh `2026_11_13_000002_create_stocks_table.php` dan diisi melalui `Database\Seeders\StockSeeder`. Berisi **4 emiten sektor perbankan**:
| Kolom | Nilai / Keterangan |
|---|---|
| `ticker` (`unique`, varchar 10) | `BBCA`, `BBRI`, `BMRI`, `BBNI` |
| `name` | Nama lengkap emiten (mis. `PT Bank Central Asia Tbk`) |
| `sector` | Default `'Perbankan'` |
| `data_start_date`, `data_end_date`, `total_observations` | Metadata rentang observasi master (`2021-11-10` s.d. `2026-11-06`, `1198` observasi) |

Method `Stock::logoPath()` memetakan masing-masing kode ticker ke aset logo pada `public/images/banks/{bbca,bbri,bmri,bbni}.png`.

### C. Tabel `stock_prices` (`App\Models\StockPrice`)
Dibuat oleh `2026_11_16_000001_create_stock_prices_table.php`. Menyimpan data pasar harian OHLCV untuk 4 bank (total **4.822 baris**):
- Kolom: `stock_id` (FK cascade ke `stocks`), `date`, `open`, `high`, `low`, `close`, `volume`, dengan indeks unik `unique(['stock_id', 'date'])`.
- **Peran Back-End:**
  1. Sumber deret **Harga Aktual** (`close`) pada grafik utama LSTM.
  2. Sumber data mentah **OHLCV** untuk grafik **Analisa Teknikal** di dashboard.
  3. Sumber input historis (`lookback + 30` hari terakhir) bagi layanan Python FastAPI untuk membentuk 12 fitur multivariat saat melakukan proyeksi ke depan.

### D. Tabel `pre_trained_models` (`App\Models\PreTrainedModel`)
Dibuat oleh `2026_11_13_000003_create_pre_trained_models_table.php` (+ migrasi `model_type`). Menyimpan model terlatih terbaik yang aktif per emiten:
- Kolom kunci: `stock_id`, `lookback_window` (konstanta valid `PreTrainedModel::LOOKBACKS = [21, 42, 63, 126]`), `file_path`, `file_format` (`keras`/`h5`), `is_active` (`boolean`), `trained_at`.
- Kolom metrik evaluasi tersimpan (agar dashboard tidak perlu menghitung ulang tiap request):
  - **Walk-Forward Validation:** `wfv_folds` (default `3`), `wfv_mae`, `wfv_rmse`, `wfv_mape` (dalam persen).
  - **Final Holdout:** `holdout_mae`, `holdout_rmse`, `holdout_mape` (dalam persen).
- *Unique constraint:* `unique(['stock_id', 'lookback_window'])`.

### E. Tabel `predictions` (`App\Models\Prediction`)
Dibuat oleh `2026_11_13_000004_create_predictions_table.php`. Menyimpan hasil prediksi evaluasi historis dari model aktif (total **960 baris**, yaitu `240` hari *final holdout* × 4 emiten):
- Kolom: `pre_trained_model_id` (FK cascade), `stock_id` (FK cascade untuk filter cepat), `date`, `phase` (`enum: 'validation', 'holdout', 'forecast'`), `fold`, `actual_price`, `predicted_price`, `abs_error`, `pct_error`.
- *Unique constraint:* `unique(['pre_trained_model_id', 'date'])` dan indeks `['stock_id', 'date']`.

---

## 4. Routing, Middleware & Keamanan (`routes/web.php`)

Seluruh rute yang terlihat dan digunakan oleh pengguna pada UI dibagi menjadi 4 lapisan akses:

| Grup Akses | Middleware | Rute & Handler | Fungsi |
|---|---|---|---|
| **Publik** | — | `GET /` -> `view('landing')` | Menampilkan Landing Page (`landing.blade.php`). |
| **Tamu (Guest)** | `guest` | `GET /login`, `POST /login` (`throttle:5,1`) -> `LoginController`<br>`GET /signup`, `POST /signup` -> `SignupController` | Form login (dibatasi 5 percobaan per menit) dan pendaftaran akun baru. |
| **Login Belum Verifikasi** | `auth` | `POST /logout` -> `LoginController@destroy`<br>`GET /verify-account` -> `OtpVerificationController@show`<br>`POST /verify-account` (`throttle:6,1`) -> `@verify`<br>`POST /verify-account/resend` (`throttle:3,1`) -> `@resend` | Keluar sesi serta alur verifikasi OTP 6 digit sebelum masuk dashboard. |
| **Pengguna Terverifikasi** | `auth`, `verified` | `GET /dashboard/{ticker?}` (`where('ticker', '[A-Za-z]{4}')`) -> `StockPrediction`<br>`GET /export/{ticker}/{lookback}/{format}` -> `ExportController` | Mengakses dashboard prediksi 4 bank dan mengunduh laporan CSV/PDF. |

---

## 5. Rincian Modul Back-End Laravel

### A. Autentikasi & Verifikasi OTP
1. **Pendaftaran (`App\Http\Controllers\Auth\SignupController`):**
   - Memvalidasi `name` (max 100), `email` (unik di tabel `users`), dan `password` (minimal 8 karakter + `confirmed`).
   - Membuat record `User` dengan peran bawaan `visitor`, langsung mengautentikasi sesi via `Auth::login($user)`, lalu mengarahkan ke rute `verification.notice`.
2. **Penerbitan & Validasi OTP (`App\Http\Controllers\Auth\OtpVerificationController` & `App\Services\OtpService`):**
   - Saat halaman verifikasi dibuka (`show()`), sistem hanya menerbitkan OTP baru jika pengguna belum memiliki OTP atau OTP sebelumnya sudah kedaluwarsa (`isPast()`).
   - `OtpService::issue()` membangkitkan angka acak 6 digit (`random_int(0, 999999)` dengan `str_pad`), menyimpannya sebagai **bcrypt hash** (`Hash::make($code)`), menetapkan masa berlaku **10 menit** (`TTL_MINUTES = 10`), mereset `otp_attempts` ke `0`, dan mengirimkannya via `Mail::raw()`. (Pada lingkungan lokal dengan `MAIL_MAILER=log`, isi email tercatat di `storage/logs/laravel.log`).
   - `OtpService::verify()` memeriksa kedaluwarsa, memeriksa batas maksimal **5 kali percobaan salah** (`MAX_ATTEMPTS = 5`), memverifikasi kecocokan hash (`Hash::check`), menaikkan `otp_attempts` jika salah, dan bila cocok memanggil `$user->markEmailAsVerified()` serta mengosongkan kolom OTP.
3. **Login & Logout (`App\Http\Controllers\Auth\LoginController`):**
   - Memvalidasi `email` dan `password`, mendukung *remember me* (`$request->boolean('remember')`).
   - Jika gagal, melempar `ValidationException` agar pesan error tampil di form.
   - Jika berhasil, memanggil `$request->session()->regenerate()` untuk mencegah *session fixation* dan mengarahkan ke `intended(route('dashboard'))`.
   - Saat logout, menjalankan `Auth::logout()`, `session()->invalidate()`, dan `session()->regenerateToken()`.

### B. Komponen Dashboard (`App\Livewire\StockPrediction`)
Komponen Livewire ini menjadi pengendali utama halaman `/dashboard/{ticker?}`:

1. **Pembatasan 4 Emiten & Pemilihan Lookback Terbaik:**
   - Konstanta `BANK_TICKERS = ['BBCA', 'BBNI', 'BBRI', 'BMRI']` mengunci daftar saham yang di-query oleh `stocks()`.
   - Properti default `$ticker = 'BBCA'` (bisa ditimpa oleh parameter URL `/dashboard/{ticker}` jika ditemukan di database).
   - Method `alignLookback()` otomatis memilih `lookback_window` dari model aktif (`is_active = true`) yang memiliki `wfv_mape` terendah, tanpa perlu dipilih manual oleh pengguna.
2. **Alur Pemuatan Dua Tahap (*Non-Blocking*):**
   - **Tahap 1 — `init()` & `selectStock(string $ticker)`:**
     - Mengaktifkan `$ready = true` (atau saat berganti saham, membuang cache computed property `unset($this->stock, $this->models, $this->forecast)` dan mereset `$forecastReady = false`).
     - Memanggil `pushChart()`, yang men-dispatch 2 event Livewire ke browser:
       1. `prediction-loaded`: berisi hasil `PredictionService::series($this->stock, $this->lookback)`.
       2. `technical-loaded`: berisi hasil `PredictionService::technical($this->stock, $this->lookback)`.
   - **Tahap 2 — `loadForecast()`:**
     - Dipanggil otomatis oleh frontend setelah grafik ApexCharts selesai dirender.
     - Mengubah `$forecastReady = true` dan men-dispatch event `forecast-updated` berisi titik sambungan dari harga aktual terakhir hingga proyeksi hari ke-$N$.
3. **Kontrol Slider Horizon (`updatedHorizon()`):**
   - Properti `$horizon` (default `1`) dibatasi pada rentang `1..20` (`MAX_HORIZON = 20`).
   - Computed property `forecast()` selalu meminta `MAX_HORIZON` (20 hari) ke `PredictionService::nextDay()`, lalu memotong array sesuai nilai slider (`array_slice($all['forecasts'], 0, $this->horizon)`).
   - Menghitung harga target hari ke-$N$ (`$target`), selisih nominal terhadap penutupan aktual terakhir (`$delta = predicted_close - last_close`), dan persentase perubahan (`$pct = $delta / $last_close * 100`).

### C. Lapisan Layanan Data & Integrasi API (`App\Services\PredictionService`)
Kelas `PredictionService` bertindak sebagai jembatan antara controller/Livewire, database SQLite, dan FastAPI:

1. **`series(Stock $stock, int $lookback): array`**
   - Mengambil data dari `predictions` milik model (`date`, `phase`, `actual_price`, `predicted_price`) urut kronologis.
   - Mengambil deret harga aktual (`actual`) dari tabel `stock_prices` (atau fallback dari `predictions.actual_price` jika `stock_prices` kosong).
   - Mengonversi setiap tanggal `YYYY-MM-DD` menjadi timestamp milidetik UTC (`strtotime($date . ' 00:00:00 UTC') * 1000`) agar kompatibel dengan sumbu `datetime` ApexCharts.
   - Mengembalikan `['actual' => [...], 'predicted' => [...], 'holdoutStart' => <ms|null>]`.
2. **`nextDay(Stock $stock, int $lookback, int $horizon = 1): ?array`**
   - Mengecek cache Laravel terlebih dahulu menggunakan kunci `lstm:forecast:{$ticker}:{$lookback}:{$horizon}`.
   - Jika *cache miss*, mengirim request HTTP `GET` ke `{services.lstm.url}/predict` dengan `timeout(45)` detik dan query parameter `ticker`, `lookback`, `horizon`.
   - Jika HTTP `200 OK`, respons disimpan ke cache selama **10 menit** (`now()->addMinutes(10)`).
   - Jika layanan Python mati atau terjadi `Throwable`, method mengembalikan `null` tanpa mematahkan halaman dashboard.
3. **`lastActual(Stock $stock, int $lookback): ?array`**
   - Mengambil pasangan `date` dan `close` terbaru dari `stock_prices` (dengan cadangan `predictions.actual_price`) sebagai titik acuan perhitungan perubahan harga proyeksi.
4. **`technical(Stock $stock, int $lookback): array`**
   - Mengambil seluruh baris `[t_ms, open, high, low, close, volume]` dari `stock_prices` dengan `mode => 'ohlcv'`. Jika `stock_prices` kosong, menggunakan mode cadangan `close_only` dari `predictions`, atau `none` jika belum ada data. Data ini dikirim satu kali ke browser untuk kalkulasi indikator teknikal (SMA, SnR, Volume MA, MACD) di sisi klien.

### D. Ekspor Laporan (`App\Http\Controllers\ExportController`)
Invokable controller untuk rute `GET /export/{ticker}/{lookback}/{format}`:
- **Validasi Input:** Memastikan `$lookback` termasuk dalam `PreTrainedModel::LOOKBACKS` (`[21, 42, 63, 126]`) dan `$format` adalah `csv` atau `pdf` (juga diperketat dengan `whereIn` pada route).
- **Ekspor CSV:**
  - Menggunakan `response()->streamDownload()` dengan `cursor()` Eloquent agar penggunaan RAM tetap rendah meskipun baris prediksi berjumlah ribuan.
  - Menulis UTF-8 BOM (`\xEF\xBB\xBF`) di awal stream agar karakter dan kolom terbaca sempurna di Microsoft Excel.
  - Menyertakan baris komentar `#` di bagian atas berisi identitas saham, lookback, metrik `wfv_*`, dan metrik `holdout_*` (sehingga tetap mudah diparsing oleh Python `pandas.read_csv(file, comment='#')`).
  - Kolom CSV: `tanggal`, `fase`, `fold`, `harga_aktual`, `harga_prediksi`, `abs_error`, `pct_error`.
- **Ekspor PDF:**
  - Mengambil baris prediksi dengan fase `holdout` dan `forecast` secara kronologis agar ukuran PDF ringkas.
  - Merender template [resources/views/exports/prediction.blade.php](file:///c:/Users/MyBook Hype AMD/Downloads/capstone-lstm-backup-done/capstone-lstm-backup/resources/views/exports/prediction.blade.php) menggunakan `Barryvdh\DomPDF\Facade\Pdf` dan mengunduhnya sebagai `prediksi_{TICKER}_lookback{LOOKBACK}.pdf`.

---

## 6. Layanan Machine Learning Python (`ml_services/main.py`)

Layanan FastAPI (`FastAPI(title="Lookback Bank - LSTM service")`) menyediakan endpoint inferensi real-time yang dipanggil oleh `PredictionService`:

### A. Endpoint yang Digunakan Sistem
| Endpoint | Parameter | Output & Fungsi |
|---|---|---|
| `GET /health` | — | Memeriksa kesiapan server FastAPI dan keberadaan file `database/database.sqlite`. |
| `GET /predict` | `ticker` (regex 4 huruf), `lookback` ($\ge 1$), `horizon` (`1..20`, default `1`) | Menghasilkan proyeksi harga penutupan rekursif untuk `1..horizon` hari bursa ke depan dalam format JSON. |

*(Catatan: `main.py` juga memiliki endpoint `/evaluate` dan `/fetch-ohlcv`, namun kedua endpoint tersebut digunakan oleh alur pemeliharaan/admin di luar tampilan UI utama).*

### B. Resolusi & Caching Artefak Model (`_resolve_model`)
1. Query tabel `pre_trained_models` joined `stocks` untuk mencari model aktif (`is_active = 1`) yang cocok dengan `ticker` dan `lookback`.
2. Memuat file model `.keras`, file scaler `scaler_{TICKER}.pkl`, dan memvalidasi kecocokan `lookback` pada `metadata_{TICKER}.json`.
3. Menggunakan `@lru_cache` pada `load_model(path, mtime)` (`maxsize=8`) dan `load_scaler(path, mtime)` (`maxsize=16`). Penyertaan *modification time* (`mtime`) sebagai kunci cache memastikan pembaruan file model/scaler tidak memerlukan pemuatan ulang pada setiap request.

### C. Rekayasa 12 Fitur Multivariat (`_build_ohlcv_features`)
Keempat model bank aktif (`BBCA`, `BBRI`, `BMRI`, `BBNI`) menggunakan scaler berbentuk `dict` multivariat (`feature_scaler`/`x_scaler`, `target_scaler`/`y_scaler`, `feature_columns`, dan `return_shrinkage_alpha`). FastAPI mengambil **`lookback + 30` baris OHLCV terakhir** dari `stock_prices` (tambahan 30 baris dibutuhkan untuk jendela *rolling* indikator seperti SMA 20 dan RSI 14), lalu menghitung **12 fitur** sesuai metadata training Google Colab:

| No | Nama Fitur | Formula / Definisi di `_build_ohlcv_features` |
|---|---|---|
| 1–4 | `Open`, `High`, `Low`, `Close` | Harga OHLC harian (`float64`) |
| 5 | `Volume_Log` | $\ln(1 + \max(\text{Volume}, 0))$ (`np.log1p`) |
| 6 | `Log_Return` | $\ln(\text{Close}_t / \text{Close}_{t-1})$ |
| 7 | `HL_Spread` | $(\text{High} - \text{Low}) / \text{Close}$ |
| 8 | `OC_Change` | $(\text{Close} - \text{Open}) / \text{Open}$ |
| 9 | `SMA_5_Ratio` | $\text{Close} / \text{SMA}_5(\text{Close})$ |
| 10 | `SMA_20_Ratio` | $\text{Close} / \text{SMA}_{20}(\text{Close})$ |
| 11 | `RSI_14` | $100 - \frac{100}{1 + \text{RS}_{14}}$ (rata-rata gain vs loss 14 hari) |
| 12 | `Volume_Change` | Persentase perubahan volume harian (`pct_change()`) |

### D. Arsitektur Model & Proses Proyeksi Rekursif (`/predict`)
Berdasarkan file metadata (`ml_services/models/metadata_{TICKER}.json`):
- **Arsitektur Jaringan:** `Bidirectional(LSTM 64, return_sequences) -> Dropout 0.2 -> LSTM 32 -> Dense 16 relu -> Dense 1`.
- **Loss & Optimizer saat Training:** `huber` loss dengan `Adam(lr=0.001)`, dilatih multi-seed (`[42, 52, 62]`) pada data latih `2021-12-07` s.d. `2025-11-05` dan dievaluasi pada holdout `2025-11-06` s.d. `2026-11-06` (`240` hari).
- **Langkah Inferensi per Step (`step = 1..horizon`):**
  1. Ambil `lookback` baris fitur terakhir -> bentuk matriks `(lookback, 12)` -> transformasi menggunakan `f_scaler.transform()` (dan *clipping* jika `x_clip` tersedia) -> ubah bentuk ke tensor `(1, lookback, 12)` bertipe `float32`.
  2. Jalankan `model(x, training=False)` -> inverse transform output menggunakan `t_scaler` dan kalikan dengan `alpha` (`return_shrinkage_alpha = 1.0`) untuk memperoleh prediksi **log-return** $\hat{r}$.
  3. Rekonstruksi harga penutupan:
     $$\text{Close}_{t+1} = \text{Close}_t \times \exp(\hat{r})$$
  4. Majukan tanggal menggunakan `pd.offsets.BDay(1)` (melewati Sabtu–Minggu; hari libur nasional bursa belum diperhitungkan).
  5. Untuk iterasi langkah berikutnya (`step > 1`), tambahkan baris OHLCV sintetis ke `df_base` (`Open = prev_price`, `High = max(prev_price, price)`, `Low = min(prev_price, price)`, `Close = price`, `Volume = last_vol`), lalu hitung ulang 12 fitur untuk langkah selanjutnya (*autoregressive recursive forecasting*).

---

## 7. Konfigurasi & Data Aktif 4 Emiten Saat Ini (SQLite)

Berikut adalah ringkasan konfigurasi model aktif dan jumlah data aktual yang tersimpan pada `database/database.sqlite` untuk 4 emiten perbankan:

| Ticker | Nama Emiten | Lookback Terbaik | Artefak Model & Scaler | Baris `stock_prices` & Rentang | WFV MAE (Rp) | WFV RMSE (Rp) | WFV MAPE (%) | Holdout MAE (Rp) | Holdout RMSE (Rp) | Holdout MAPE (%) |
|---|---|---|---|---|---|---|---|---|---|---|
| **BBCA** | PT Bank Central Asia Tbk | `42` hari | `model_BBCA.keras`, `scaler_BBCA.pkl`, `metadata_BBCA.json` | 1.213 (`2021-11-10` s.d. `2026-11-27`) | 105,5734 | 137,8884 | 1,2448% | 106,6281 | 148,3595 | 1,7082% |
| **BBRI** | PT Bank Rakyat Indonesia (Persero) Tbk | `42` hari | `model_BBRI.keras`, `scaler_BBRI.pkl`, `metadata_BBRI.json` | 1.198 (`2021-11-10` s.d. `2026-11-06`) | 58,5812 | 77,1718 | 1,6202% | 48,0342 | 69,1214 | 1,5459% |
| **BMRI** | PT Bank Mandiri (Persero) Tbk | `42` hari | `model_BMRI.keras`, `scaler_BMRI.pkl`, `metadata_BMRI.json` | 1.213 (`2021-11-10` s.d. `2026-11-27`) | 75,3679 | 99,5401 | 1,6387% | 63,5480 | 91,6615 | 1,5258% |
| **BBNI** | PT Bank Negara Indonesia (Persero) Tbk | `126` hari | `model_BBNI.keras`, `scaler_BBNI.pkl`, `metadata_BBNI.json` | 1.198 (`2021-11-10` s.d. `2026-11-06`) | 66,9060 | 88,0354 | 1,6931% | 55,7394 | 79,6816 | 1,5322% |

---

## 8. Peta File Back-End & Perintah Operasional

### A. Peta File Utama Back-End (Sesuai Ruang Lingkup UI)
```text
capstone-lstm-backup/
├── app/
│   ├── Http/Controllers/
│   │   ├── Auth/
│   │   │   ├── LoginController.php            # Autentikasi & manajemen sesi
│   │   │   ├── SignupController.php           # Registrasi visitor baru
│   │   │   └── OtpVerificationController.php  # Endpoint verifikasi & kirim ulang OTP
│   │   └── ExportController.php               # Stream download CSV & render PDF
│   ├── Livewire/
│   │   └── StockPrediction.php                # State & event dashboard 4 emiten
│   ├── Models/
│   │   ├── User.php                           # Model user + MustVerifyEmail + hashed password
│   │   ├── Stock.php                          # Model master emiten + logoPath()
│   │   ├── StockPrice.php                     # Model OHLCV harian
│   │   ├── PreTrainedModel.php                # Model metadata & metrik evaluasi
│   │   └── Prediction.php                     # Model hasil prediksi historis
│   └── Services/
│       ├── OtpService.php                     # Generasi, hashing, pengiriman & validasi OTP
│       └── PredictionService.php              # Query grafik, analisa teknikal, cache & client FastAPI
├── config/
│   └── services.php                           # Konfigurasi services.lstm.url (LSTM_API_URL)
├── database/
│   ├── database.sqlite                        # Penyimpanan SQLite utama
│   ├── migrations/                            # Definisi skema tabel
│   └── seeders/StockSeeder.php                # Seeder 4 emiten perbankan
├── ml_services/
│   ├── main.py                                # Server FastAPI (/health, /predict)
│   ├── requirements.txt                       # Dependensi Python ML
│   └── models/                                # model_{TICKER}.keras, scaler_{TICKER}.pkl, metadata_{TICKER}.json
├── resources/views/exports/
│   └── prediction.blade.php                   # Template PDF untuk DomPDF
└── routes/web.php                             # Definisi route & middleware
```

### B. Menjalankan Layanan Back-End Secara Lokal
Pastikan `.env` menggunakan `DB_CONNECTION=sqlite` dan `LSTM_API_URL=http://127.0.0.1:8001`.

1. **Menjalankan Server Web Back-End Laravel (Port 8000):**
   ```powershell
   php artisan serve
   ```
2. **Menjalankan ML Inference Service FastAPI (Port 8001):**
   ```powershell
   cd ml_services
   python -m uvicorn main:app --host 127.0.0.1 --port 8001
   ```
3. **Perintah Pemeliharaan Cache & Route:**
   - `php artisan cache:clear` — Menghapus cache proyeksi Laravel (`lstm:forecast:*`) dan cache aplikasi.
   - `php artisan route:list` — Memeriksa daftar route aktif dan middleware yang terpasang.
   - `php artisan migrate:status` — Memeriksa status migrasi skema database SQLite.
