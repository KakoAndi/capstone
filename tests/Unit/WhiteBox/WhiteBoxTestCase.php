<?php

namespace Tests\Unit\WhiteBox;

use Illuminate\Foundation\Testing\RefreshDatabase;
use RuntimeException;
use Tests\TestCase;

/**
 * Kelas dasar untuk pengujian white-box yang membutuhkan database (OtpServiceTest).
 *
 * RefreshDatabase menjalankan `migrate:fresh` pada koneksi database yang aktif. Jika phpunit.xml TIDAK
 * mengarahkan pengujian ke SQLite memori, perintah itu akan MENGHAPUS isi database.sqlite pengembangan.
 * Karena itu, sebelum migrasi dijalankan, kita pastikan koneksi yang dipakai adalah sqlite :memory:.
 * Jika tidak, pengujian berhenti dengan pesan yang jelas dan database Anda tidak tersentuh.
 */
abstract class WhiteBoxTestCase extends TestCase
{
    use RefreshDatabase;

    /** Dipanggil oleh trait RefreshDatabase tepat sebelum database di-refresh. */
    protected function beforeRefreshingDatabase(): void
    {
        $koneksi = config('database.default');
        $database = config("database.connections.{$koneksi}.database");

        if ($koneksi !== 'sqlite' || $database !== ':memory:') {
            throw new RuntimeException(
                "Pengujian dihentikan demi keamanan data: koneksi pengujian adalah '{$koneksi}' (database: '{$database}'), "
                . "bukan sqlite ':memory:'. Tambahkan <env name=\"DB_CONNECTION\" value=\"sqlite\"/> dan "
                . "<env name=\"DB_DATABASE\" value=\":memory:\"/> pada phpunit.xml."
            );
        }
    }
}
