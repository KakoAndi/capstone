# UI_CONTEXT.md — Konteks UI Sisi User & Admin Dashboard VEKTORIS

> **Tujuan Dokumen:** File konteks siap pakai untuk diberikan kepada AI (*prompt context*) agar memahami secara akurat seluruh struktur antarmuka (**UI**), alur interaksi, komponen, *state management*, serta batasan fitur aktif maupun yang disembunyikan pada **sisi User** dan **sisi Admin** aplikasi **VEKTORIS (*Prediksi Saham*)**.

---

## 1. Identitas Sistem & Stack UI

- **Nama Aplikasi:** **VEKTORIS** — Dashboard Akademik Prediksi Harga Penutupan 4 Saham Perbankan Indonesia (`BBCA`, `BBRI`, `BMRI`, `BBNI`) berbasis Bidirectional LSTM Multivariat.
- **Stack Front-End:**
  - **Laravel 12 Blade** + **Livewire `^4.4`** (*server-driven reactivity*).
  - **Alpine.js** (sudah terbundel di dalam Livewire 4 — **jangan** diimpor ulang di `resources/js/app.js`).
  - **Tailwind CSS `^4.3.5`** dengan konfigurasi `@theme` di `resources/css/app.css` dan **Vite `^7.0.7`**.
  - **ApexCharts `^8.8.2`** untuk grafik prediksi LSTM dan 3 panel grafik Analisa Teknikal.
  - **Google Fonts:** `Bricolage Grotesque` (`font-display`) untuk judul/angka besar dan `IBM Plex Sans` (`font-sans`) untuk teks, tabel, dan grafik.

---

## 2. Design System & Komponen Bersama

### A. Palet Warna Resmi (`resources/css/app.css`)
| Token Tailwind | Hex | Penggunaan UI |
|---|---|---|
| `ink` | `#051336` | Dark Navy — teks utama, heading, garis **Harga aktual**, latar section gelap `#fitur`, overlay modal (`bg-ink/50`). |
| `harbor` | `#0066CC` | Biru Elektrik — tombol primer, border aktif/hover, focus ring (`ring-harbor/20` / `ring-harbor/30`), garis **Prediksi LSTM**, garis vertikal **Final holdout**. |
| `growth` | `#00E676` | Hijau Cerah — indikator kenaikan harga, titik prediksi hero, status `Aktif` (`bg-growth/25 text-emerald-900`). |
| `signal` | `#F2A93B` | Amber — tombol varian `secondary`, banner info/peringatan (`border-signal/50 bg-amber-50`), garis SMA 7. |
| `mist` | `#EEF4FA` | Biru sangat muda — latar kartu/baris tabel aktif, hover baris tabel, badge, section `#tentang`. |
| `paper` | `#F8FAFC` | Putih keabu-abuan — latar belakang `<body>` dan kotak sub-form. |

### B. Utilitas CSS & Aset Logo
- **`.skeleton` (`@keyframes shimmer`):** Blok placeholder abu-abu (`#DCE6EE`) beranimasi kilau untuk loading state.
- **`.btn-fx`:** Efek tombol terangkat saat hover (`-translate-y-0.5 hover:shadow-md`) dan tertekan saat klik (`active:scale-[0.97]`).
- **Aset Logo 4 Bank (`Stock::logoPath()`):** `public/images/banks/{bbca,bbri,bmri,bbni}.png`.
  - **Aturan Wajib Kontras Logo:** Karena logo BCA, BRI, dan Mandiri bertulisan biru tua, semua logo **selalu** diletakkan di dalam wadah berlatar putih bersih (`bg-white border border-slate-100 rounded-lg/xl`), bahkan ketika kartu atau baris tabel sedang dalam status `Aktif` (`bg-mist`).

### C. Komponen Blade Reusable (`resources/views/components/`)
- **`layouts/app.blade.php`:** Navbar sticky (`bg-white/95 backdrop-blur`), logo `images/vektoris-logo.png`, menu responsif mobile (`x-data="{ open: false }"`), banner flash message (`session('status')`), `<main>{{ $slot }}</main>`, dan footer rata tengah.
- **`<x-button>`:** Mendukung `<a href>` atau `<button>`. Varian: `primary` (biru `bg-harbor`), `secondary` (`bg-signal`), `ghost` (border putih), `danger` (`bg-red-700`). Jika `type="submit"`, otomatis menampilkan spinner (`animate-spin`) via Alpine `busy` saat form valid sedang dikirim.
- **`<x-field>`:** Input dengan label, mempertahankan `old()`, border merah saat error + pesan `@error`, dan tombol toggle **Lihat / Sembunyikan** otomatis untuk `type="password"`.
- **`<x-card>`:** Kartu interaktif dengan hover lift & border `harbor`.
- **`<x-skeleton>` & `<x-prediction-skeleton>`:** Komponen loading placeholder.

---

## 3. Peta Navigasi & Matriks Akses UI

Berdasarkan `resources/views/components/layouts/app.blade.php` dan `routes/web.php`:

| Menu Navbar / Halaman | Guest | User (`visitor`) Terverifikasi | Admin (`administrator`) Terverifikasi |
|---|---|---|---|
| Landing Page (`/`, `#tentang`, `#saham`, `#fitur`) | Tampil | Tampil | Tampil |
| Masuk (`/login`) & Daftar (`/signup`) | Tampil | — | — |
| Verifikasi OTP (`/verify-account`) | — | Hanya jika belum verifikasi | Hanya jika belum verifikasi |
| **Dashboard (`/dashboard/{ticker?}`)** | Redirect ke login | **Tampil** | **Tampil** |
| Ekspor CSV/PDF (`/export/{ticker}/{lookback}/{format}`) | — | **Tampil** | **Tampil** |
| **Kelola model (`/admin/models`)** | — | Tersembunyi (403) | **Tampil** |
| **Kelola dataset (`/admin/datasets`)** | — | Tersembunyi (403) | **Tampil** |
| Watchlist (`/watchlists`) | — | *Link navbar dikomentari* | *Link navbar dikomentari* |

---

## 4. UI Sisi User (Pengunjung & Pengguna Terverifikasi)

### A. Landing Page (`resources/views/landing.blade.php`)
1. **Hero Section:** Headline, deskripsi singkat 4 bank utama Indonesia, tombol CTA `Jelajahi Dashboard` & `Pelajari proyek`, serta **Widget Ilustrasi Interaktif (Alpine + SVG)** dengan 4 tombol (`BBCA · 42 hari`, `BBRI · 42 hari`, `BMRI · 42 hari`, `BBNI · 126 hari`) yang mengubah lebar `<rect>` jendela lookback secara dinamis.
2. **Tentang Proyek (`#tentang`):** 3 kartu informasi (*Base model dari Google Colab*, *Arsitektur microservice*, *Lookback terbaik per emiten*).
3. **Saham yang Didukung (`#saham`):** Grid 4 kolom (`BBCA`, `BBRI`, `BMRI`, `BBNI`) dengan logo bank, badge ticker, nama PT, dan link langsung ke `/dashboard/{ticker}`.
4. **Fitur (`#fitur`):** Section dark navy (`bg-ink text-white`) dengan 4 kartu transparansi evaluasi dan fitur dashboard.

### B. Halaman Autentikasi (`resources/views/auth/`)
- **`login.blade.php`:** Input `Email`, `Kata sandi` (toggle lihat/sembunyikan), checkbox `Ingat saya`, alert error global di atas form, dan link ke `/signup`.
- **`signup.blade.php`:** Input `Nama`, `Email`, `Kata sandi (min 8 karakter)`, `Ulangi kata sandi`, alert error global, dan link ke `/login`.
- **`verify-account.blade.php`:** Input OTP 6 digit (`tracking-[0.5em] text-center text-xl`, `inputmode="numeric"`), tombol `Verifikasi`, form `Kirim ulang kode`, dan tombol `Keluar`.

### C. Dashboard Prediksi (`resources/views/livewire/stock-prediction.blade.php`)
Terhubung ke komponen Livewire `App\Livewire\StockPrediction`. Hanya menampilkan **4 emiten bank** (`BBCA`, `BBNI`, `BBRI`, `BMRI`) dengan lookback terbaik otomatis per emiten (`BBCA/BBRI/BMRI: 42 hari`, `BBNI: 126 hari`).

#### Alur State & Event Browser (Wajib Dipahami AI Saat Mengedit Dashboard)
1. **Initial Load (`wire:init="init"`):** Sebelum `init()` selesai (`$ready === false`), UI merender skeleton untuk dropdown, 4 kartu bank, header, grafik, panel proyeksi, dan metrik.
2. **Tahap 1 — Render Grafik Historis:** `init()` atau `selectStock()` mengirim 2 event window:
   - `prediction-loaded` -> Alpine memanggil `draw($event.detail.series)` di dalam container `wire:ignore`, lalu merender ApexCharts utama.
   - `technical-loaded` -> Alpine di section Analisa Teknikal memanggil `load($event.detail.payload)` lalu memanggil `window.TA.draw(...)`.
3. **Tahap 2 — Muat Proyeksi Non-Blocking:** Tepat setelah `await this.chart.render()` selesai, skeleton grafik disembunyikan (`chartReady = true`) dan browser memanggil `$wire.loadForecast()`.
4. **Tahap 3 — Update Proyeksi:** Livewire membalas event `forecast-updated` sehingga Alpine memperbarui seri ke-3 (`Proyeksi ke depan`) lewat `this.chart.updateSeries(..., false)` tanpa menghancurkan canvas grafik.
5. **Saat Ganti Saham:** Klik kartu atau dropdown langsung men-dispatch `prediction-loading` (menampilkan skeleton grafik & teknikal) sambil menjalankan `wire:click="selectStock(...)"`.

#### Susunan Elemen UI Dashboard (Dari Atas ke Bawah)
1. **Dropdown Pencarian Emiten (Alpine.js):** Input teks real-time yang memfilter 4 emiten berdasarkan kode atau nama bank, menampilkan logo tiap bank dan pill `Aktif`.
2. **Grid 4 Kartu Emiten:** 4 kartu (`sm:grid-cols-2 lg:grid-cols-4`) berisi logo bank, pill `Aktif` (hijau) / `Pilih` (abu-abu), ticker, dan nama bank. Kartu aktif memakai `border-harbor bg-mist ring-2 ring-harbor/20`.
3. **Header Saham Terpilih & Ekspor:** Logo besar + `TICKER — Nama Bank`, badge `Model aktif: lookback X hari perdagangan`, serta 2 tombol ghost: **Unduh CSV** dan **Unduh PDF**. *(Jika model general/transfer, tampil banner peringatan amber di bawahnya).*
4. **Grafik Utama LSTM (`wire:ignore`, tinggi `420px`):**
   - 3 seri: `Harga aktual` (`#051336`, solid), `Prediksi LSTM` (`#0066CC`, solid), dan `Proyeksi ke depan` (`#00C853`, putus-putus `dashArray: 6`).
   - Anotasi garis vertikal `Final holdout` (`#0066CC`).
   - Custom HTML tooltip menampilkan Harga aktual, Prediksi LSTM, Proyeksi ke depan, serta **Selisih (Rp)** dan **Akurasi (%)** ($100\% - \text{APE}$).
   - Fallback pesan kosong jika belum ada data harga.
5. **Panel Prediksi Hari Bursa ke Depan (Slider Horizon 1–20 Hari):**
   - Range slider `min="1" max="20"` (`wire:model.live.debounce.250ms="horizon"`), otomatis *disabled* selama `!$forecastReady`.
   - **4 Kartu Ringkasan** (`grid-cols-2 lg:grid-cols-4`):
     1. *Prediksi hari ke-N* (tanggal & harga Rp)
     2. *Penutupan aktual terakhir* (tanggal & harga Rp)
     3. *Perubahan terhadap penutupan terakhir* (`Naik`/`Turun` Rp dan %, hijau dengan dot `#00E676` atau merah)
     4. *Akurasi model (aktual vs LSTM)* ($100\% - \text{MAPE}$ serta subtitle `MAPE` & `MAE`)
   - **Tabel Rincian Harian (`max-h-64 overflow-auto`):** Kolom `Hari ke-`, `Tanggal`, `Prediksi (Rp)`, `Selisih vs aktual terakhir (%)`.
   - **Fallback Layanan Python Mati:** Jika `$fc` null setelah `forecastReady`, tampil pesan teks informasi bahwa layanan prediksi Python belum aktif sementara grafik historis tetap berjalan.
6. **Metrik Evaluasi & Tabel Perbandingan:**
   - *(Saat `selectStock` berjalan, `wire:loading` menampilkan `<x-prediction-skeleton />`)*.
   - **3 Kartu Metrik Utama:** `MAE (Rp)`, `RMSE (Rp)`, `MAPE (%)` (nilai walk-forward + catatan `Final holdout`).
   - **Tabel "Model terbaik untuk {ticker}":** 1 baris ringkasan model aktif saham terpilih.
   - **Tabel "Perbandingan model aktif 4 emiten perbankan":** Menampilkan logo, ticker, nama bank, lookback, MAE, RMSE, MAPE walk-forward, MAPE holdout, dan badge `Aktif` atau tombol `Pilih`.
7. **Section Analisa Teknikal (`wire:ignore`, `resources/js/technical-analysis.js`):**
   - Kontrol client-side (tidak memicu request server): tombol rentang waktu (`3M`, `6M`, `1Y`, `All`), toggle checkbox pill `SMA 7`, `SMA 14`, `SMA 20`, `SMA 50`, dan toggle `Tampilkan SnR`.
   - 3 panel ApexCharts tersinkron (`group: 'ta'`):
     1. `price` (`380px`): Candlestick OHLC (atau line jika mode `close_only`) + garis SMA + garis horizontal Support (`S`, hijau) & Resistance (`R`, merah).
     2. `volume` (`160px`, tampil pada mode `ohlcv`): Bar volume harian hijau/merah + garis `Volume MA 20`.
     3. `macd` (`200px`): Histogram MACD + garis `MACD` & `Signal`.
   - Banner peringatan jika mode `close_only`, atau pesan instruksi jika mode `none`.

---

## 5. UI Sisi Admin (`role === 'administrator'`)

Seluruh halaman admin hanya bisa diakses pengguna dengan `role === 'administrator'` (dilindungi middleware `admin`) dan muncul di navbar atas melalui menu **`Kelola model`** dan **`Kelola dataset`**.

### A. Kelola Pre-Trained Model (`resources/views/admin/models/`)

1. **Halaman Daftar Model (`index.blade.php` — `/admin/models`):**
   - Header berjudul `Kelola pre-trained model` + subjudul + tombol primer `Tambah model`.
   - Tabel daftar model dengan kolom:
     - **Saham:** Logo bank dalam wadah putih + kode ticker.
     - **Lookback:** `{lookback_window} hari`.
     - **File model:** `{file_path} (.{file_format})`.
     - **MAPE walk-forward (%):** Nilai `wfv_mape` (atau fallback `holdout_mape`), format angka Indonesia 3 desimal.
     - **Status:** `Aktif` / `Nonaktif` (beserta label `(general)` atau `(transfer)` jika berlaku).
     - **Aksi:** Link `Ubah` (`/admin/models/{id}/edit`) dan form tombol `Hapus` dengan dialog `confirm()` browser (`Hapus model ini beserta seluruh prediksinya?`).

2. **Halaman Tambah & Ubah Model (`create.blade.php`, `edit.blade.php`, `_form.blade.php`):**
   - Alert daftar error validasi (`$errors->any()`) di atas form.
   - **Saat Tambah (`/admin/models/create`):**
     - Dropdown `Emiten` (`stock_id`) dan `Lookback window` (`21`, `42`, `63`, `126` hari).
     - Pilihan radio jenis model (`price_scaled` vs `general_return`) saat ini **dikomentari**, diganti `<input type="hidden" name="model_type" value="price_scaled">`.
     - Kotak unggah berkas (`enctype="multipart/form-data"`): `Model (.keras atau .h5)` (wajib saat tambah), `Scaler (.joblib)` (wajib saat tambah), dan `Metadata (.json)` (opsional; otomatis mengisi kolom metrik yang dikosongkan).
   - **Saat Ubah (`/admin/models/{id}/edit`):**
     - `Emiten`, `Lookback`, dan `Jenis` dikunci sebagai badge informasi (tidak dapat diubah karena nama file mengikuti keduanya).
     - Unggah berkas bersifat opsional (kosongkan untuk mempertahankan berkas lama; tampil nama berkas saat ini). Jika jenisnya `general`, kotak unggah diganti pesan bahwa berkas bersama tidak bisa diganti di form ini.
   - **Input Metrik (Grid 3 kolom × 2 baris):** 6 input angka opsional (`wfv_mae`, `wfv_rmse`, `wfv_mape`, `holdout_mae`, `holdout_rmse`, `holdout_mape`).
   - **Checkbox `Model aktif`** (`is_active`, default tercentang saat tambah).
   - **Tombol Aksi:** `Simpan model` / `Simpan perubahan` dan `Batal`.
   - **Feedback Setelah Submit:** Redirect ke `/admin/models` dengan banner status yang menginformasikan keberhasilan simpan, metrik yang terisi otomatis dari JSON, dan hasil sinkronisasi otomatis prediksi holdout ke tabel `predictions` via FastAPI `/evaluate`.

### B. Kelola Dataset OHLCV (`resources/views/admin/datasets/index.blade.php` — `/admin/datasets`)

1. **Elemen yang Tampil Aktif di UI:**
   - Judul `Kelola dataset OHLCV` + deskripsi singkat untuk keempat emiten perbankan.
   - Alert daftar error (`$errors->any()`) di bagian atas.
   - **Tabel Status Dataset per Emiten:**
     - Kolom: `Ticker` (logo bank + kode), `Nama`, `Tanggal awal`, `Tanggal akhir`, `Baris OHLCV`, `Model aktif` (lookback + badge amber `general` jika model general), dan kolom tombol aksi.
     - **Tombol per baris:**
       1. **`Update`** (`POST /admin/datasets/{stock}/refresh`): Menarik data terbaru dari Yahoo Finance mundur 7 hari dari `data_end_date` sampai hari ini.
       2. **`CSV`**: Tombol cepat Alpine yang men-set `stock` dan membuka/scroll ke `$refs.csvbox` *(catatan penting: elemen `$refs.csvbox` di bawah tabel saat ini sedang dikomentari di Blade)*.
       3. **`Hapus`**: Membuka modal konfirmasi hapus dengan mengisi state Alpine `del = { id, ticker, canFull }`.
   - **Modal Dialog Konfirmasi Hapus (`x-show="del"`, `role="dialog"`):**
     - Overlay `bg-ink/50`, bisa ditutup dengan klik luar (`x-on:click.outside`) atau tombol `Escape`.
     - Menampilkan nama ticker yang akan dihapus dan form `DELETE /admin/datasets/{id}`.
     - Checkbox `Hapus sekalian data emiten dan modelnya dari dashboard` (`delete_stock`): otomatis **`disabled`** (`canFull: false`) jika emiten memiliki model khusus (`own_models_count > 0`), disertai catatan penjelas agar admin menghapus modelnya terlebih dahulu di menu *Kelola model*.
     - Tombol `Batal` dan tombol `danger` `Hapus`.

2. **Elemen yang Disembunyikan Sementara di UI (Dikomentari di `datasets/index.blade.php`):**
   - **Form "Tarik data dari Yahoo Finance" (`POST /admin/datasets/fetch`):** Input kode saham (`ARTO.JK`), nama perusahaan, sektor, preset rentang (`1 Tahun`, `3 Tahun`, `5 Tahun`, `Custom`), input tanggal `start_date`/`end_date`, serta opsi pemasangan model general untuk emiten baru/tanpa model.
   - **Accordion `<details>` "Unggah CSV (cadangan saat offline)" (`POST /admin/datasets`):** Dropdown emiten atau `+ Tambah emiten baru`, opsi model general atau upload model khusus, dan input file `.csv`.

---

## 6. Panduan Penting Jika AI Akan Mengubah atau Mengembangkan UI

1. **Jangan Rusak `wire:ignore` pada Grafik:** Elemen pembungkus ApexCharts di `stock-prediction.blade.php` (grafik utama & section analisa teknikal) wajib memakai `wire:ignore`, dan komunikasi data dari Livewire ke chart harus lewat `$this->dispatch(...)` + listener `x-on:*.window` di Alpine.
2. **Jangan Impor Alpine di `app.js`:** Livewire 4 sudah menyertakan Alpine.js; mengimpornya lagi di Vite JS akan menyebabkan konflik event dan komponen Alpine rusak.
3. **Pertahankan Pola Wadah Logo Putih:** Setiap penambahan tampilan daftar/kartu emiten baru yang memakai `Stock::logoPath()` harus membungkus `<img>` di dalam elemen berlatar `bg-white`.
4. **Sinkronisasi Tombol `CSV` di Admin Datasets:** Perhatikan bahwa tombol `CSV` di setiap baris tabel `admin/datasets/index.blade.php` merujuk ke `$refs.csvbox` yang saat ini masih dikomentari di file yang sama. Jika ingin mengaktifkan fitur unggah CSV atau menghilangkan tombol mati, buka komentar `<details x-ref="csvbox">` atau sesuaikan tombol aksinya.
5. **Kompilasi & Cek View:** Setelah mengubah template Blade/CSS/JS, jalankan `npm run build` (atau `npm run dev` saat pengembangan) serta `php artisan view:clear` untuk memastikan tidak ada error kompilasi Blade.
