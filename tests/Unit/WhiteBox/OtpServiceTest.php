<?php

namespace Tests\Unit\WhiteBox;

use App\Models\User;
use App\Services\OtpService;
use Illuminate\Support\Facades\Hash;

/**
 * Pengujian white-box App\Services\OtpService (verifikasi akun).
 *
 * Teknik  : basis path testing. Metode verify() memiliki 5 kondisi atomik, sehingga V(G) = 5 + 1 = 6:
 *             K1 `! $user->otp_code`            K2 `! $user->otp_expires_at`        K3 `otp_expires_at->isPast()`
 *             K4 `otp_attempts >= MAX_ATTEMPTS` K5 `! Hash::check($code, $user->otp_code)`
 *           K1, K2, dan K3 dihubungkan operator `||` dalam satu `if` yang sama.
 *
 * Jalur dasar (ID dipakai juga pada tabel di laporan):
 *   OTP-J1  K1 benar                         -> pesan kedaluwarsa
 *   OTP-J2  K1 salah, K2 benar               -> pesan kedaluwarsa
 *   OTP-J3  K1, K2 salah, K3 benar           -> pesan kedaluwarsa (penghitung percobaan TIDAK berubah)
 *   OTP-J4  K1..K3 salah, K4 benar           -> pesan terlalu banyak percobaan
 *   OTP-J5  K1..K4 salah, K5 benar           -> "Kode salah." dan otp_attempts bertambah 1
 *   OTP-J6  semua kondisi salah (kode benar) -> verifikasi berhasil, mengembalikan null
 *
 * Database: SQLite memori (lihat WhiteBoxTestCase), jadi database.sqlite asli tidak disentuh.
 */
class OtpServiceTest extends WhiteBoxTestCase
{
    private const KODE_BENAR = '123456';
    private const KODE_SALAH = '000000';

    /**
     * Buat pengguna yang belum terverifikasi. Argumen $otp menimpa keadaan OTP awal sehingga tiap
     * kasus uji dapat mengarahkan verify() ke jalur yang diinginkan.
     */
    private function buatPengguna(array $otp = []): User
    {
        $user = new User();
        // forceFill: tidak bergantung pada $fillable model.
        $user->forceFill(array_merge([
            'name'           => 'Pengguna Uji',
            'email'          => 'uji@example.test',
            'password'       => Hash::make('rahasia-uji'),
            'role'           => 'visitor',
            'otp_code'       => Hash::make(self::KODE_BENAR),   // OTP disimpan sebagai hash, bukan teks asli
            'otp_expires_at' => now()->addMinutes(10),
            'otp_attempts'   => 0,
        ], $otp))->save();

        return $user->fresh(); // baca ulang dari DB agar tipe kolom (cast) sama seperti saat produksi
    }

    private function verify(User $user, string $kode): ?string
    {
        return (new OtpService())->verify($user, $kode);
    }

    public function test_otp_j1_kode_otp_kosong_dianggap_kedaluwarsa(): void
    {
        $user = $this->buatPengguna(['otp_code' => null]);

        $hasil = $this->verify($user, self::KODE_BENAR);

        $this->assertStringContainsString('kedaluwarsa', (string) $hasil);
        $this->assertNull($user->fresh()->email_verified_at);
    }

    public function test_otp_j2_waktu_kedaluwarsa_kosong_dianggap_kedaluwarsa(): void
    {
        $user = $this->buatPengguna(['otp_expires_at' => null]);

        $hasil = $this->verify($user, self::KODE_BENAR);

        $this->assertStringContainsString('kedaluwarsa', (string) $hasil);
        $this->assertNull($user->fresh()->email_verified_at);
    }

    public function test_otp_j3_kode_sudah_lewat_waktu_ditolak_dan_percobaan_tidak_bertambah(): void
    {
        // Kode BENAR tetapi sudah lewat satu menit. otp_attempts awal 2 supaya perubahan (jika ada) terlihat.
        $user = $this->buatPengguna(['otp_expires_at' => now()->subMinute(), 'otp_attempts' => 2]);

        $hasil = $this->verify($user, self::KODE_BENAR);

        $this->assertStringContainsString('kedaluwarsa', (string) $hasil);
        $this->assertNull($user->fresh()->email_verified_at);
        // Inti jalur ini: pemeriksaan kedaluwarsa terjadi SEBELUM penghitung percobaan, jadi nilainya tetap 2.
        $this->assertSame(2, (int) $user->fresh()->otp_attempts);
    }

    public function test_otp_j4_percobaan_mencapai_batas_ditolak_walau_kode_benar(): void
    {
        $user = $this->buatPengguna(['otp_attempts' => 5]); // MAX_ATTEMPTS = 5

        $hasil = $this->verify($user, self::KODE_BENAR);

        $this->assertStringContainsString('Terlalu banyak percobaan', (string) $hasil);
        $this->assertNull($user->fresh()->email_verified_at);
    }

    public function test_otp_j5_kode_salah_menambah_percobaan_satu(): void
    {
        $user = $this->buatPengguna(['otp_attempts' => 0]);

        $hasil = $this->verify($user, self::KODE_SALAH);

        $this->assertSame('Kode salah.', $hasil);
        $this->assertSame(1, (int) $user->fresh()->otp_attempts);
        $this->assertNull($user->fresh()->email_verified_at);
    }

    public function test_otp_j6_kode_benar_memverifikasi_akun_dan_mereset_otp(): void
    {
        $user = $this->buatPengguna(['otp_attempts' => 3]);

        $hasil = $this->verify($user, self::KODE_BENAR);

        $this->assertNull($hasil); // null = berhasil
        $segar = $user->fresh();
        $this->assertNotNull($segar->email_verified_at);
        $this->assertNull($segar->otp_code);
        $this->assertNull($segar->otp_expires_at);
        $this->assertSame(0, (int) $segar->otp_attempts);
    }
}
