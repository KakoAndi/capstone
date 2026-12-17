# FRONTEND_CONTEXT.md — Dokumentasi Teknis Front-End VEKTORIS

Dokumen ini disusun khusus sebagai konteks penulisan laporan Capstone Project untuk **peran (role) Front-End Developer** pada aplikasi web **VEKTORIS (*Prediksi Saham*)** di folder `capstone-lstm-backup`. Seluruh rincian di bawah merujuk langsung pada implementasi aktual di dalam kode sumber.

---

## 1. Peran & Tanggung Jawab Front-End dalam Sistem

Bagian Front-End bertanggung jawab merancang dan mengimplementasikan seluruh antarmuka pengguna (UI/UX), sistem desain (*design system*), interaktivitas reaktif di browser, visualisasi grafik deret waktu & teknikal, serta integrasi komunikasi asinkron dengan backend Laravel + Livewire tanpa memblokir pengalaman pengguna (*non-blocking loading*).

### Stack Teknologi Front-End
Berdasarkan `package.json`, `composer.json`, dan `vite.config.js`:
- **Template Engine & Reaktivitas Server-Driven:** Laravel 12 Blade Templates + **Livewire `^4.4`** (membawa Alpine.js secara bawaan sehingga tidak diimpor ganda di `app.js`).
- **Interaktivitas Client-Side:** **Alpine.js** (mengatur menu mobile, dropdown pencarian emiten, widget lookback interaktif di landing page, toggle password, spinner submit form, dan lifecycle grafik).
- **Styling Framework:** **Tailwind CSS `^4.3.5`** dengan plugin `@tailwindcss/vite` dan pendekatan *CSS-first configuration* (`@theme` di `resources/css/app.css`).
- **Build Tool & Asset Bundler:** **Vite `^7.0.7`** (`laravel-vite-plugin ^2.0.0`) dengan entry point `resources/css/app.css` dan `resources/js/app.js`.
- **Visualisasi Grafik:** **ApexCharts `^8.8.2`** untuk grafik harga aktual vs prediksi LSTM + proyeksi rekursif, serta 3 panel grafik Analisa Teknikal tersinkron.
- **Tipografi Web:** Google Fonts — **`Bricolage Grotesque`** (untuk *display/heading* dan angka metrik besar) dan **`IBM Plex Sans`** (untuk teks isi, tabel, dan label grafik).

---

## 2. Sistem Desain, Branding & Aset Visual

### A. Identitas Visual VEKTORIS
- **Layout Induk (`resources/views/components/layouts/app.blade.php`):**
  - **Favicon & Ikon Aplikasi:** `<link rel="icon" type="image/png" href="{{ asset('favicon.png') }}">` dan `<link rel="apple-touch-icon" href="{{ asset('images/vektoris-icon.png') }}">`.
  - **Navbar (`<header>`):** Menggunakan efek *sticky glassmorphism* (`sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur`), menampilkan logo utama `public/images/vektoris-logo.png` (`h-11 w-auto object-contain`), menu navigasi desktop (`Tentang proyek`, `Saham`, `Fitur`, `Dashboard`, serta menu `Kelola model` & `Kelola dataset` khusus `administrator`), dan menu *drawer* responsif mobile (`md:hidden`) yang dikendalikan oleh `x-data="{ open: false }"`.
  - **Footer (`<footer>`):** Didesain rata tengah (`text-center` dengan `flex flex-col items-center justify-center gap-3`) menampilkan logo VEKTORIS serta catatan disclaimer akademik.

### B. Palet Warna Resmi (`resources/css/app.css`)
Didefinisikan menggunakan blok `@theme` Tailwind CSS v4:
| Token CSS | Kode Hex | Peran Visual |
|---|---|---|
| `--color-ink` | `#051336` | Dark Navy — teks utama, heading, latar section `#fitur`, dan garis **Harga Aktual** pada grafik. |
| `--color-harbor` | `#0066CC` | Biru Elektrik — warna tombol aksi utama, border hover/aktif, fokus ring, garis **Prediksi LSTM**, dan anotasi **Final holdout**. |
| `--color-growth` | `#00E676` | Hijau Cerah — indikator kenaikan harga/prediksi positif, titik prediksi pada ilustrasi hero, dan badge status aktif. |
| `--color-signal` | `#F2A93B` | Amber — tombol varian sekunder, banner informasi khusus, dan garis SMA 7. |
| `--color-mist` | `#EEF4FA` | Biru sangat muda — latar section `#tentang`, background kartu/baris tabel aktif, dan hover menu. |
| `--color-paper` | `#F8FAFC` | Putih keabu-abuan sangat muda — latar belakang halaman utama yang bersih dan kontras dengan logo. |

### C. Aset Logo 4 Emiten Perbankan
Pemetaan aset dilakukan melalui `Stock::logoPath()` (`app/Models/Stock.php`):
- `BBCA` (PT Bank Central Asia Tbk) -> `public/images/banks/bbca.png`
- `BBRI` (PT Bank Rakyat Indonesia (Persero) Tbk) -> `public/images/banks/bbri.png`
- `BMRI` (PT Bank Mandiri (Persero) Tbk) -> `public/images/banks/bmri.png`
- `BBNI` (PT Bank Negara Indonesia (Persero) Tbk) -> `public/images/banks/bbni.png`

**Prinsip Kontras Logo:** Karena logo BCA, BRI, dan Mandiri memiliki teks berwarna biru tua, seluruh logo ditempatkan di dalam wadah berlatar putih bersih (`bg-white`) dengan sudut membulat (`rounded-lg` / `rounded-xl`) dan border halus (`border-slate-100`). Saat kartu emiten atau baris tabel dalam kondisi aktif, penekanan diberikan melalui border biru elektrik (`border-harbor`), latar lembut (`bg-mist`), dan badge hijau (`bg-growth/25`), bukan latar gelap di belakang logo.

### D. Utilitas Animasi & Aksesibilitas (`resources/css/app.css`)
- **Skeleton Shimmer (`.skeleton` & `@keyframes shimmer`):** Animasi kilau horizontal `1.4s ease-in-out infinite` di atas `#DCE6EE` sebagai *placeholder* saat data dimuat.
- **Micro-interaction Tombol (`.btn-fx`):** Efek terangkat saat *hover* (`-translate-y-0.5 hover:shadow-md`) dan tertekan saat klik (`active:scale-[0.97]`).
- **Aksesibilitas (`prefers-reduced-motion: reduce`):** Menonaktifkan animasi shimmer, smooth scroll, dan transisi tombol bagi pengguna yang sensitif terhadap gerakan, serta penggunaan atribut ARIA (`aria-busy`, `aria-expanded`, `aria-invalid`, `role="alert"`, `role="status"`).

---

## 3. Arsitektur Komponen Blade Reusable (`resources/views/components/`)

| Komponen | File | Fungsi & Fitur Teknis |
|---|---|---|
| **App Layout** | `layouts/app.blade.php` | Kerangka HTML5 (`lang="id"`), Google Fonts, Vite assets, Livewire styles/scripts, Navbar responsif, flash status banner (`session('status')`), dan Footer rata tengah. |
| **Button** | `button.blade.php` | Mendukung rendering sebagai `<a href>` atau `<button>`. Memiliki 4 varian (`primary`, `secondary`, `ghost`, `danger`). Khusus `type="submit"`, dilengkapi Alpine `busy` state + validasi `checkValidity()` untuk menampilkan ikon spinner berputar otomatis selama proses pengiriman form. |
| **Card** | `card.blade.php` | Kartu serbaguna (`<a>` jika diberi `href`, atau `<div>`) dengan animasi hover `-translate-y-1.5`, bayangan `shadow-xl`, dan border berubah ke `border-harbor`. |
| **Field** | `field.blade.php` | Input form seragam dengan label, mempertahankan `old()` input, penanda error border merah (`border-red-400`), pesan validasi `@error`, serta tombol toggle **Lihat / Sembunyikan** otomatis untuk `type="password"` via Alpine (`x-data="{ show: false }"`). |
| **Skeleton** | `skeleton.blade.php` | Blok shimmer dasar dengan `aria-hidden="true"`. |
| **Prediction Skeleton** | `prediction-skeleton.blade.php` | Kerangka loading komposit (3 kartu metrik + tabel) yang tampil saat inisialisasi dashboard maupun saat berpindah emiten (`wire:loading wire:target="selectStock"`). |

---

## 4. Rincian Halaman & Antarmuka Pengguna

### A. Landing Page (`resources/views/landing.blade.php`)
Terdiri dari 4 bagian utama dengan navigasi *smooth scroll*:
1. **Hero Section:**
   - Judul utama dan ringkasan fokus proyek pada 4 bank utama Indonesia menggunakan *base model* Bidirectional LSTM Multivariat terlatih dari Google Colab.
   - **Widget Ilustrasi Lookback Interaktif (Alpine.js + SVG Dinamis):** Tombol pilihan 4 emiten beserta lookback terbaiknya (`BBCA · 42 hari`, `BBRI · 42 hari`, `BMRI · 42 hari`, `BBNI · 126 hari`). Mengklik tombol akan menganimasikan lebar `<rect>` area lookback biru elektrik (`#0066CC`) pada grafik SVG skematis dan memperbarui keterangan secara real-time.
2. **Tentang Proyek (`#tentang`):**
   - 3 kartu penjelasan ringkas: *Base model dari Google Colab*, *Arsitektur microservice*, dan *Lookback terbaik per emiten*.
3. **Saham yang Didukung (`#saham`):**
   - Grid 4 kolom responsif (`sm:grid-cols-2 lg:grid-cols-4`) menampilkan kartu logo bank, badge ticker, nama lengkap PT, dan tautan langsung ke `/dashboard/{ticker}`.
4. **Yang Membuat Hasilnya Bisa Dipercaya (`#fitur`):**
   - Section berlatar dark navy (`bg-ink text-white`) dengan 4 kartu transparan (`!bg-white/5 hover:!border-growth`): *Evaluasi walk-forward & holdout*, *Metrik & akurasi terbuka*, *Proyeksi & analisa teknikal*, dan *Ekspor CSV dan PDF*.

### B. Halaman Autentikasi (`resources/views/auth/`)
- **`login.blade.php`:** Form email, password (dengan toggle lihat/sembunyikan), checkbox *Ingat saya*, dan alert error global.
- **`signup.blade.php`:** Form nama, email, kata sandi (min. 8 karakter), konfirmasi kata sandi, dan tautan ke halaman masuk.
- **`verify-account.blade.php`:** Input kode OTP 6 digit dengan gaya `tracking-[0.5em] text-center text-xl` (`inputmode="numeric"`, `autocomplete="one-time-code"`), tombol kirim ulang kode, dan tombol keluar.

### C. Dashboard Prediksi Saham (`resources/views/livewire/stock-prediction.blade.php`)
Halaman inti aplikasi yang terhubung ke komponen Livewire `App\Livewire\StockPrediction`.

#### 1. Mekanisme Loading Dua Tahap (Event-Driven Livewire ↔ Alpine)
- **Tahap 1 (`wire:init="init"`):** Mengubah `$ready = true` dan memicu event `prediction-loaded` serta `technical-loaded` berisi data historis dari SQLite.
- **Tahap 2 (Setelah Grafik Render):** Alpine menggambar grafik utama di dalam blok `wire:ignore` (agar DOM ApexCharts tidak tertimpa oleh *re-render* Livewire). Begitu `await this.chart.render()` selesai, skeleton overlay menghilang (`this.chartReady = true`) dan browser memanggil `$wire.loadForecast()`.
- **Tahap 3 (`forecast-updated`):** Livewire mengirim titik proyeksi rekursif ke browser; Alpine memperbarui seri grafik tanpa menggambar ulang seluruh canvas (`this.chart.updateSeries(..., false)`).
- **Pergantian Emiten:** Saat user memilih saham lain, event browser `prediction-loading` langsung mengaktifkan skeleton grafik dan mereset array proyeksi sambil menunggu respons Livewire `selectStock()`.

#### 2. Elemen UI di Dashboard
- **Dropdown Pencarian Emiten (Alpine.js):** Input pencarian real-time yang memfilter 4 emiten berdasarkan ticker atau nama bank (`BBCA`, `Mandiri`, dll.), lengkap dengan logo tiap bank dan indikator `Aktif`.
- **Kartu Pilihan 4 Emiten:** Grid 4 kartu responsif dengan logo bank dalam wadah putih bersih, status `Aktif`/`Pilih`, ticker, dan nama bank.
- **Header Detail Saham & Tombol Ekspor:** Menampilkan logo emiten terpilih, ticker + nama perusahaan, badge info lookback model aktif, serta tombol **Unduh CSV** dan **Unduh PDF**.
- **Grafik Utama LSTM (ApexCharts):**
  - Tinggi `420px`, tipe `line` dengan zoom & toolbar aktif.
  - 3 Seri: **Harga aktual** (`#051336`, solid), **Prediksi LSTM** (`#0066CC`, solid), dan **Proyeksi ke depan** (`#00C853`, garis putus-putus `dashArray: 6`).
  - **Custom Hover Tooltip:** Merender HTML kustom menggunakan `Map` lookup (`actualMap`, `predMap`, `fcMap`) per timestamp UTC, menampilkan Harga Aktual, Prediksi LSTM, Proyeksi, serta **Selisih (Rp)** dan **Akurasi (%)** ($100\% - \text{APE}$) jika aktual dan prediksi tersedia pada tanggal yang sama.
  - **Anotasi Holdout:** Garis vertikal `Final holdout` berwarna `#0066CC`.
- **Panel Proyeksi Hari Bursa ke Depan (Slider Horizon 1–20):**
  - Input `<input type="range" min="1" max="20">` dengan `wire:model.live.debounce.250ms="horizon"`.
  - 4 Kartu Ringkasan: Prediksi hari ke-$N$, Penutupan aktual terakhir, Perubahan (Naik/Turun dalam Rp dan % dengan aksen hijau cerah + dot `#00E676` saat naik), dan Akurasi model ($100\% - \text{MAPE}$ beserta info `MAPE` & `MAE`).
  - Tabel rincian proyeksi harian (Hari ke-, Tanggal, Prediksi Rp, Selisih %).
- **Metrik Evaluasi & Tabel Perbandingan:**
  - 3 Kartu Metrik: `MAE (Rp)`, `RMSE (Rp)`, dan `MAPE (%)` (menampilkan nilai *walk-forward* atau *holdout* beserta catatan *Final holdout*).
  - Tabel **Model terbaik untuk `{ticker}`** (detail lookback & metrik saham terpilih).
  - Tabel **Perbandingan model aktif 4 emiten perbankan** (logo, ticker, nama bank, lookback, MAE, RMSE, MAPE *walk-forward*, MAPE *holdout*, dan tombol `Pilih` cepat).

### D. Modul Analisa Teknikal Client-Side (`resources/js/technical-analysis.js`)
Seluruh perhitungan indikator teknikal dieksekusi di browser menggunakan JavaScript murni dari payload `[t_ms, open, high, low, close, volume]`, sehingga perubahan filter tidak memerlukan request HTTP ke server:
- **Algoritma yang Diimplementasikan:**
  - `sma(values, n)`: Simple Moving Average untuk periode `7`, `14`, `20`, `50` serta `Volume MA 20`.
  - `ema(values, n)` & `macd(closes)`: Exponential Moving Average & MACD `(12, 26, 9)` (garis MACD, garis Signal, dan Histogram).
  - `snr(highs, lows, closes, k=5, tol=0.01, maxEach=3)`: Deteksi otomatis level **Support** dan **Resistance** dari titik *pivot swing high/low*, penggabungan level berdekatan (*clustering* dengan toleransi `1%`), dan pengurutan berdasarkan jumlah sentuhan terbanyak.
- **3 Panel ApexCharts Tersinkron (`group: 'ta'`):**
  1. `ta-price` (`380px`): Candlestick OHLCV (atau garis penutupan pada mode `close_only`), garis SMA toggleable, dan anotasi horizontal Support (`S`) & Resistance (`R`).
  2. `ta-volume` (`160px`, tampil pada mode `ohlcv`): Bar volume harian (hijau `#00C853` jika `close >= open`, merah `#DC2626` jika turun) + garis `Volume MA 20`.
  3. `ta-macd` (`200px`): Histogram MACD + garis `MACD` & `Signal`.
- **Kontrol Interaktif:** Pilihan rentang waktu (`3M`, `6M`, `1Y`, `All`), checkbox pill `SMA 7/14/20/50`, dan toggle `Tampilkan SnR`.

### E. Halaman Watchlist & Admin
- **Watchlist (`resources/views/watchlists/index.blade.php`):** Kartu saham pantauan lengkap dengan logo bank, tombol lihat prediksi, dan form tambah/hapus watchlist (tautan navbar disembunyikan sementara).
- **Admin Kelola Model (`resources/views/admin/models/{index,create,edit,_form}.blade.php`):** Tabel daftar model dengan logo emiten serta form unggah file `.keras`/`.h5`, `.joblib`, dan `.json`.
- **Admin Kelola Dataset (`resources/views/admin/datasets/index.blade.php`):** Tabel status dataset OHLCV per bank dengan logo emiten dan tombol *Update* Yahoo Finance (form tambah emiten/unggah CSV cadangan & modal konfirmasi hapus sudah disiapkan dengan Alpine.js).
- **Template Cetak PDF (`resources/views/exports/prediction.blade.php`):** Layout HTML/CSS khusus `dompdf` (font `DejaVu Sans`, warna tabel `#051336` dan `#EEF4FA`).

---

## 5. Build Pipeline & Konvensi Pengembangan Front-End

- **Konfigurasi Vite (`vite.config.js`):** Mengompilasi `resources/css/app.css` dan `resources/js/app.js` ke direktori `public/build/` dengan manifest otomatis untuk `@vite([...])` di Blade. Mengabaikan perubahan folder `storage/framework/views/**` agar *hot-reload* tidak berulang saat Blade dikompilasi.
- **Perintah Build & Verifikasi:**
  - Development (HMR): `npm run dev` (atau `npm.cmd run dev` di Windows PowerShell jika eksekusi script `.ps1` dibatasi).
  - Build Produksi: `npm run build` (menghasilkan bundle CSS & JS ter-minify di `public/build/assets/`).
  - Verifikasi Template Blade: `php artisan view:clear` lalu `php artisan view:cache` untuk memastikan seluruh template Blade dan Livewire terkompilasi tanpa error sintaks.
