# Panduan & Prompt Hosting Fullstack di Vercel Gratis (FE + BE Laravel + Python ML + Supabase)

Dokumen ini berisi **1) Prompt siap pakai** jika Anda ingin menginstruksikan AI agent menyiapkan deployment serupa di proyek lain, dan **2) Tata cara lengkap langkah demi langkah** berdasarkan konfigurasi yang telah teruji pada Workforce 360 (100% gratis di paket Vercel Hobby & Supabase Free, tanpa kartu kredit).

---

## Bagian 1: Prompt Siap Pakai (Copy-Paste)

```text
Tolong siapkan proyek monorepo ini (Frontend React/Vite di `frontend/`, Backend Laravel di `backend/`, dan Data Science Python FastAPI di `data-science-engine/`) agar bisa di-hosting 100% gratis tanpa kartu kredit di Vercel Hobby + database PostgreSQL eksternal (Supabase di region ap-southeast-1 / Singapore):

1. Data Science Engine (`data-science-engine/`):
   - Gunakan dukungan native FastAPI Zero-Config Vercel (ekspor `app = FastAPI(...)` di `app/main.py` dengan route `GET /` dan `GET /health`).
   - Pisahkan dependency test (`pytest`) ke `requirements-dev.txt` agar `requirements.txt` produksi ramping (batas bundle Python Vercel adalah 500 MB).
   - Buat `data-science-engine/vercel.json` berisi `{"regions": ["sin1"]}` agar satu region dengan Supabase.

2. Backend Laravel (`backend/`):
   - Buat `backend/api/index.php` yang menyiapkan folder `/tmp/storage/{app,framework/{cache/data,cache/locks,sessions,views},logs}`, memanggil `$app->useStoragePath('/tmp/storage')`, dan menormalisasi `$_SERVER['SCRIPT_NAME'] = '/index.php'` serta `$_SERVER['PHP_SELF'] = '/index.php'` sebelum `Request::capture()` agar prefix `/api` tidak terpotong oleh Symfony.
   - Buat `backend/vercel.json` memakai `"regions": ["sin1"]`, `"framework": null`, `"outputDirectory": "public"`, `"installCommand": "true"`, `"buildCommand": "true"`, runtime `"vercel-php@0.9.0"` (PHP 8.5 agar kompatibel dengan Laravel 13 / Symfony 8), route `/(.*)` -> `/api/index.php` (serta `/favicon.ico` & `/robots.txt`), dan env serverless (`APP_ENV=production`, `APP_DEBUG=false`, `LOG_CHANNEL=stderr`, `DB_CONNECTION=pgsql`, `DB_SSLMODE=require`, `CACHE_STORE=array`, `SESSION_DRIVER=cookie`, `APP_*_CACHE=/tmp/*.php`, `VIEW_COMPILED_PATH=/tmp`).
   - Buat `backend/.vercelignore` untuk mengecualikan `/vendor`, `/node_modules`, `/database/database.sqlite`, `/storage/*.key`, `/storage/logs/*`, `/tests`, dan `.env`.
   - Pastikan `$middleware->trustProxies(at: '*');` aktif di `bootstrap/app.php` dan client HTTP antar-service mendukung skema `https://` untuk domain `.vercel.app`.
   - Pastikan seluruh query SQL dan seeder kompatibel ketat dengan PostgreSQL (casting boolean `true/false`, `CAST(... AS numeric)` pada `ROUND()`, dan integer untuk kolom `smallint`).

3. Frontend (`frontend/`):
   - Siapkan `frontend/vercel.json` dengan rewrite `/api/(.*)` menuju URL production backend Vercel dan fallback SPA `/((?!api/).*)` ke `/index.html` agar same-origin tanpa CORS.
   - Tambahkan in-memory GET cache (TTL 60 detik), in-flight deduplication, dan auto-invalidation saat mutasi pada helper API agar perpindahan menu cepat.

4. Urutan Deploy & Verifikasi:
   - Jalankan migrasi dan seed ke PostgreSQL Supabase (`aws-0-ap-southeast-1.pooler.supabase.com:5432`).
   - Deploy `data-science-engine` lebih dulu, lalu `backend` (isi `APP_KEY`, `DB_URL`, `WF360_DS_URL`, `WF360_DS_SERVICE_TOKEN` bertipe `Config`), lalu perbarui `frontend/vercel.json` dengan URL backend produksi dan push ke GitHub.
   - Uji endpoint `/health`, `/up`, `POST /api/v1/auth/login`, dan endpoint ML melalui domain publik frontend.
```

---

## Bagian 2: Tata Cara Hosting Step-by-Step

### Arsitektur Layanan

```text
Browser User
   │
   ▼
[Project 1: Frontend React/Vite]  ── /api/* rewrite (same-origin) ──▶ [Project 2: Backend Laravel (vercel-php@0.9.0, sin1)]
  Root Directory: frontend/                                                   │                        │
                                                                              ▼                        ▼
                                                                 [Supabase PostgreSQL]    [Project 3: Python FastAPI]
                                                                  (ap-southeast-1)         Root Directory: data-science-engine/
                                                                                           (Vercel Zero-Config, sin1)
```

> [!IMPORTANT]
> Gunakan **3 Project Vercel terpisah** dari 1 repository GitHub yang sama (dibedakan lewat **Root Directory**), bukan memilih root `(./)`. Semua project diarahkan ke region **`sin1` (Singapore)** agar sejajar dengan database Supabase `ap-southeast-1`—jika tidak, latency per request bisa membengkak menjadi 10–21 detik karena bolak-balik lintas benua (`iad1` ↔ `sin1`).

---

### Langkah 1 — Siapkan Database PostgreSQL di Supabase
1. Buat project baru di Supabase pada region **Singapore (`ap-southeast-1`)**.
2. Ambil connection string **Session Pooler (port `5432`)**:
   ```text
   postgresql://postgres.<PROJECT_REF>:<PASSWORD>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres
   ```
3. Jalankan migrasi & seed sekali dari terminal lokal Anda:
   ```bash
   (export DB_CONNECTION=pgsql DB_SSLMODE=require DB_URL="postgresql://postgres.<REF>:<PASSWORD>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres" && \
   cd backend && php artisan migrate --force && php artisan db:seed --force)
   ```

---

### Langkah 2 — Konfigurasi File di Repository GitHub

#### A. Data Science Engine (`data-science-engine/`)
1. **`data-science-engine/app/main.py`:** pastikan objek FastAPI bernama `app` dan ada route root/health:
   ```python
   app = FastAPI(title="Data Science Engine")

   @app.get("/")
   @app.get("/health")
   def health():
       return {"status": "ok"}
   ```
2. **`data-science-engine/requirements.txt`:** sisakan hanya paket runtime (`fastapi`, `uvicorn`, `pandas`, `numpy`, `scikit-learn`, `pydantic`, `httpx`). Pindahkan `pytest` ke `requirements-dev.txt`.
3. **`data-science-engine/vercel.json`:**
   ```json
   {
     "regions": ["sin1"]
   }
   ```

#### B. Backend Laravel (`backend/`)
1. **`backend/api/index.php`:**
   ```php
   <?php

   use Illuminate\Foundation\Application;
   use Illuminate\Http\Request;

   define('LARAVEL_START', microtime(true));

   $tmpStorage = '/tmp/storage';
   foreach ([
       $tmpStorage,
       $tmpStorage.'/app',
       $tmpStorage.'/framework/cache/data',
       $tmpStorage.'/framework/cache/locks',
       $tmpStorage.'/framework/sessions',
       $tmpStorage.'/framework/views',
       $tmpStorage.'/logs',
   ] as $directory) {
       if (! is_dir($directory)) {
           mkdir($directory, 0777, true);
       }
   }

   require __DIR__.'/../vendor/autoload.php';

   $_SERVER['SCRIPT_NAME'] = '/index.php';
   $_SERVER['PHP_SELF'] = '/index.php';

   /** @var Application $app */
   $app = require_once __DIR__.'/../bootstrap/app.php';
   $app->useStoragePath($tmpStorage);

   $app->handleRequest(Request::capture());
   ```
2. **`backend/vercel.json`:**
   ```json
   {
     "version": 2,
     "framework": null,
     "regions": ["sin1"],
     "outputDirectory": "public",
     "installCommand": "true",
     "buildCommand": "true",
     "functions": {
       "api/index.php": {
         "runtime": "vercel-php@0.9.0"
       }
     },
     "routes": [
       { "src": "/favicon.ico", "dest": "/public/favicon.ico" },
       { "src": "/robots.txt", "dest": "/public/robots.txt" },
       { "src": "/(.*)", "dest": "/api/index.php" }
     ],
     "env": {
       "APP_ENV": "production",
       "APP_DEBUG": "false",
       "LOG_CHANNEL": "stderr",
       "DB_CONNECTION": "pgsql",
       "DB_SSLMODE": "require",
       "CACHE_STORE": "array",
       "SESSION_DRIVER": "cookie",
       "APP_CONFIG_CACHE": "/tmp/config.php",
       "APP_EVENTS_CACHE": "/tmp/events.php",
       "APP_PACKAGES_CACHE": "/tmp/packages.php",
       "APP_ROUTES_CACHE": "/tmp/routes.php",
       "APP_SERVICES_CACHE": "/tmp/services.php",
       "VIEW_COMPILED_PATH": "/tmp"
     }
   }
   ```
3. **`backend/.vercelignore`:**
   ```text
   /vendor
   /node_modules
   /database/database.sqlite
   /storage/*.key
   /storage/logs/*
   /tests
   .env
   .env.*
   !.env.example
   ```

#### C. Frontend (`frontend/`)
**`frontend/vercel.json`:**
```json
{
  "rewrites": [
    {
      "source": "/api/(.*)",
      "destination": "https://<URL-VERCEL-BACKEND>/api/$1"
    },
    {
      "source": "/((?!api/).*)",
      "destination": "/index.html"
    }
  ]
}
```

Push seluruh file di atas ke branch `main` repository GitHub Anda.

---

### Langkah 3 — Deploy Berurutan di Dashboard Vercel (1 → 2 → 3)

> [!TIP]
> Saat menambahkan Environment Variable di Vercel Hobby, gunakan **Type: `Config`** (bukan `Secret`) dan pastikan Anda mengisi kotak **Key** dengan nama variabel lalu **Value** dengan nilainya (atau tempel format `KEY=VALUE` langsung di kotak Key).

1. **Deploy Project #1 — Data Science Engine (`data-science-engine`):**
   - **Add New -> Project** -> pilih repo GitHub Anda -> ubah **Root Directory** = `data-science-engine`.
   - Tambahkan Environment Variable:
     - `WF360_DS_SERVICE_TOKEN` = `wf360-internal-ds-token-prod`
   - Klik **Deploy**, lalu salin URL publiknya (misal `https://nama-ds.vercel.app`).

2. **Deploy Project #2 — Backend Laravel (`backend`):**
   - **Add New -> Project** -> pilih repo GitHub yang sama -> ubah **Root Directory** = `backend`.
   - Ubah **Framework Preset** = **`Other`** *(jangan Vite)*.
   - Tambahkan Environment Variables:
     - `APP_KEY` = hasil `php artisan key:generate --show` (format `base64:...`)
     - `DB_URL` = URI PostgreSQL Supabase dari Langkah 1
     - `WF360_DS_URL` = URL Project #1 (`https://nama-ds.vercel.app`)
     - `WF360_DS_SERVICE_TOKEN` = `wf360-internal-ds-token-prod` *(harus identik dengan Project #1)*
   - Klik **Deploy**, lalu salin URL publiknya (misal `https://nama-be.vercel.app`).

3. **Deploy / Hubungkan Project #3 — Frontend (`frontend`):**
   - Perbarui `destination` di `frontend/vercel.json` ke `https://nama-be.vercel.app/api/$1`, lalu `git push origin main`.
   - Di Vercel: **Add New -> Project** -> pilih repo yang sama -> **Root Directory** = `frontend` -> Framework **Vite** -> **Deploy** (tanpa perlu Environment Variable tambahan).

---

### Langkah 4 — Verifikasi & Troubleshooting Cepat

| Gejala / Error | Penyebab | Solusi |
| :--- | :--- | :--- |
| `symfony/http-foundation requires php >=8.4.1` | Runtime masih `vercel-php@0.7.4` (PHP 8.3) | Pakai `vercel-php@0.9.0` (PHP 8.5) di `backend/vercel.json` |
| `No Output Directory named "dist" found` | `package.json` Laravel memicu deteksi Vite | Set `"framework": null` dan `"outputDirectory": "public"` di `backend/vercel.json` |
| `The route v1/auth/login could not be found` (`404`) | Symfony memotong `/api` dari `SCRIPT_NAME=/api/index.php` | Set `$_SERVER['SCRIPT_NAME'] = '/index.php'` dan `PHP_SELF` di `backend/api/index.php` |
| `500 Server Error` saat login / akses DB | `APP_KEY` atau `DB_URL` belum diset / belum redeploy | Cek **Settings -> Environment Variables** (`Production`), lalu **Redeploy**; lihat detail di tab **Logs** |
| `503` / `401 Invalid or missing service authentication token` | `WF360_DS_SERVICE_TOKEN` di `backend` dan `data-science-engine` beda | Samakan nilai `WF360_DS_SERVICE_TOKEN` di kedua project lalu **Redeploy** |
| Loading `10–20 detik` per request | Serverless Vercel di `iad1` (US), DB Supabase di `sin1` (SG) | Pastikan `"regions": ["sin1"]` terpasang di `backend/vercel.json` dan `data-science-engine/vercel.json` |
