# Panduan Pengujian White-Box VEKTORIS (versi sederhana)

Tiga unit, masing-masing diuji dengan teknik *basis path testing* (satu tes per jalur dasar; V(G) = jumlah kondisi atomik + 1).

| Unit | Berkas tes | V(G) | Kasus uji | Dijalankan oleh |
|---|---|---|---|---|
| `EnsureUserIsAdmin::handle` | `tests/Unit/WhiteBox/EnsureUserIsAdminTest.php` | 3 | ADM-J1..J3 (3) | Anda (PHP) |
| `OtpService::verify` | `tests/Unit/WhiteBox/OtpServiceTest.php` | 6 | OTP-J1..J6 (6) | Anda (PHP) |
| FastAPI `GET /predict` | `ml_services/tests/test_predict_gate.py` | `_resolve_model` 22, `predict` 14 | PRD-J1..J10 (16 item pytest) | Sudah dijalankan Claude: 16 lulus |

Tidak ada pengukuran cakupan dan tidak ada alat tambahan (Xdebug/PCOV tidak diperlukan).
Semua tes memakai data sementara; `database/database.sqlite`, cache, email, dan model LSTM asli tidak disentuh.

## Langkah (hanya bagian PHP, sekitar 5 menit)

1. Ekstrak zip ke **root proyek Laravel** (folder yang berisi `artisan`). Tidak ada berkas Anda yang ditimpa:
   `phpunit.whitebox.xml` sejajar dengan `phpunit.xml`, dan tesnya berada di `tests/Unit/WhiteBox/`.
2. Jalankan dari root proyek:

   ```
   vendor\bin\phpunit -c phpunit.whitebox.xml --testdox
   ```

3. Salin-tempel seluruh keluarannya ke chat. Itu satu-satunya yang saya perlukan. Password, `.env`, dan `APP_KEY` tidak perlu dikirim.

Pengaman: konfigurasi memaksa SQLite `:memory:`, dan `WhiteBoxTestCase` menghentikan tes dengan pesan jelas jika koneksi
bukan SQLite memori, sehingga database asli tidak mungkin terhapus.

## Jika ada tes yang gagal

Jangan mengubah apa pun dahulu. Kirim keluarannya apa adanya. Kegagalan bisa berarti asumsi tes saya tentang lingkungan Anda
keliru (saya perbaiki), atau temuan sungguhan pada kode (dicatat jujur di laporan).

## Opsional: menjalankan bagian Python sendiri

Dari folder `ml_services`: `pip install pytest httpx` lalu `pytest tests -v`.

## Catatan

- OTP-J3 membuktikan apakah kode yang sudah kedaluwarsa menambah `otp_attempts`. Menurut kode yang Anda unggah, tidak
  (pemeriksaan kedaluwarsa ada sebelum penghitung percobaan). Hasil tes ini menyelesaikan butir W-02.
- Pengujian `/predict` hanya mencakup jalur validasi, pemilihan model, dan riwayat harga. Cabang multivariat, `/evaluate`,
  dan `/fetch-ohlcv` tidak diuji, dan laporan akan menyebutnya terbuka.
