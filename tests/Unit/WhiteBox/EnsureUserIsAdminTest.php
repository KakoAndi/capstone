<?php

namespace Tests\Unit\WhiteBox;

use App\Http\Middleware\EnsureUserIsAdmin;
use App\Models\User;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\HttpException;
use Tests\TestCase;

/**
 * Pengujian white-box App\Http\Middleware\EnsureUserIsAdmin.
 *
 * Kode yang diuji (satu pernyataan):
 *     abort_unless($request->user()?->role === 'administrator', 403, '...');
 *     return $next($request);
 * Keputusan: operator nullsafe `?->` (pengguna ada atau tidak) dan abort_unless (peran cocok atau tidak),
 * sehingga V(G) = 2 + 1 = 3 dengan tiga jalur dasar:
 *   ADM-J1  tidak ada pengguna (tamu)         -> null ?-> role = null  -> 403
 *   ADM-J2  pengguna peran 'visitor'          -> 'visitor' !== 'administrator' -> 403
 *   ADM-J3  pengguna peran 'administrator'    -> diteruskan ke $next
 *
 * Middleware dipanggil langsung (tanpa rute dan tanpa database), jadi yang diuji hanya logikanya.
 */
class EnsureUserIsAdminTest extends TestCase
{
    /** Jalankan middleware dengan pengguna tertentu; $next menandai bahwa permintaan diteruskan. */
    private function jalankan(?User $pengguna, int &$dipanggil): Response
    {
        $request = Request::create('/kelola-model');
        $request->setUserResolver(fn () => $pengguna); // $request->user() akan mengembalikan nilai ini

        return (new EnsureUserIsAdmin())->handle($request, function () use (&$dipanggil) {
            $dipanggil++;

            return new Response('lanjut', 200);
        });
    }

    private function penggunaDenganPeran(string $peran): User
    {
        return (new User())->forceFill(['role' => $peran]);
    }

    public function test_adm_j1_tamu_ditolak_403(): void
    {
        $dipanggil = 0;
        try {
            $this->jalankan(null, $dipanggil);
            $this->fail('Seharusnya melempar HttpException 403 untuk tamu.');
        } catch (HttpException $e) {
            $this->assertSame(403, $e->getStatusCode());
            $this->assertSame('Halaman ini hanya untuk Administrator.', $e->getMessage());
        }
        $this->assertSame(0, $dipanggil); // permintaan tidak boleh diteruskan
    }

    public function test_adm_j2_visitor_ditolak_403(): void
    {
        $dipanggil = 0;
        try {
            $this->jalankan($this->penggunaDenganPeran('visitor'), $dipanggil);
            $this->fail('Seharusnya melempar HttpException 403 untuk visitor.');
        } catch (HttpException $e) {
            $this->assertSame(403, $e->getStatusCode());
        }
        $this->assertSame(0, $dipanggil);
    }

    public function test_adm_j3_administrator_diteruskan(): void
    {
        $dipanggil = 0;

        $respons = $this->jalankan($this->penggunaDenganPeran('administrator'), $dipanggil);

        $this->assertSame(1, $dipanggil);
        $this->assertSame(200, $respons->getStatusCode());
        $this->assertSame('lanjut', $respons->getContent());
    }
}
