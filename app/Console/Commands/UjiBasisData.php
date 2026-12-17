<?php

namespace App\Console\Commands;

use App\Models\PreTrainedModel;
use App\Models\Stock;
use App\Models\StockPrice;
use App\Services\PredictionService;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use ReflectionMethod;
use Throwable;

/**
 * Pengujian D-01 s.d. D-04 (Tabel 4.6): integritas basis data dan perilaku lapisan Eloquent.
 *
 * Cara pakai (dari folder proyek Laravel, FastAPI harus berjalan untuk D-03):
 *   php artisan uji:basis-data BBCA 42
 *
 * Seluruh data uji dibuat di dalam satu transaksi yang SELALU di-rollback pada akhir perintah,
 * sehingga isi database.sqlite tidak berubah. Berkas ini hanya alat bantu pengujian; hapus setelah laporan selesai.
 */
class UjiBasisData extends Command
{
    protected $signature = 'uji:basis-data {ticker=BBCA : emiten untuk D-03} {lookback=42 : lookback untuk D-03}';

    protected $description = 'Menjalankan skenario uji D-01 s.d. D-04 di dalam transaksi yang di-rollback';

    /** @var array<int, array{0:string,1:string,2:string}> */
    private array $hasil = [];

    /** @var array<string, array<int, string>> */
    private array $kolom = [];

    public function handle(): int
    {
        $this->info('Database : '.config('database.default').' -> '.config('database.connections.'.config('database.default').'.database'));
        $fk = DB::select('PRAGMA foreign_keys');
        $this->info('PRAGMA foreign_keys = '.($fk[0]->foreign_keys ?? '?').'  (harus 1 agar ON DELETE CASCADE berlaku)');
        $this->newLine();

        DB::beginTransaction();
        try {
            $this->d01();
            $this->d02();
            $this->d03((string) $this->argument('ticker'), (int) $this->argument('lookback'));
            $this->d04();
        } catch (Throwable $e) {
            $this->error('Galat tak terduga: '.$e->getMessage());
            $this->hasil[] = ['(galat)', 'Perlu dicek', $e::class.': '.$e->getMessage()];
        } finally {
            DB::rollBack();
            $this->info("\nTransaksi di-rollback: database tidak berubah.");
        }

        $this->table(['No', 'Status saran', 'Hasil pengamatan'], $this->hasil);

        $path = storage_path('app/hasil_uji_basis_data.csv');
        $f = fopen($path, 'w');
        fwrite($f, "\xEF\xBB\xBF");
        fputcsv($f, ['no', 'status_saran', 'hasil_pengamatan']);
        foreach ($this->hasil as $r) {
            fputcsv($f, $r);
        }
        fclose($f);
        $this->info('Hasil disimpan ke '.$path);
        $this->line('Status saran hanya saran otomatis; keputusan Sesuai / Tidak Sesuai tetap berdasarkan pengamatan Anda.');

        return self::SUCCESS;
    }

    // ------------------------------------------------------------------ utilitas

    private function catat(string $no, ?bool $ok, string $hasil): void
    {
        $status = $ok === true ? 'Sesuai' : ($ok === false ? 'Tidak Sesuai' : 'Perlu dicek');
        $this->hasil[] = [$no, $status, $hasil];
    }

    /** Sisipkan baris memakai query builder; kolom yang tidak ada di tabel dibuang, timestamp diisi bila ada. */
    private function sisip(string $tabel, array $nilai): int
    {
        $ada = $this->kolom[$tabel] ??= Schema::getColumnListing($tabel);
        foreach (['created_at', 'updated_at'] as $ts) {
            if (in_array($ts, $ada, true) && ! array_key_exists($ts, $nilai)) {
                $nilai[$ts] = now();
            }
        }

        return (int) DB::table($tabel)->insertGetId(array_intersect_key($nilai, array_flip($ada)));
    }

    // ------------------------------------------------------------------ D-01

    private function d01(): void
    {
        $bagian = [];
        $ok = true;

        foreach (['stock_prices', 'pre_trained_models', 'predictions'] as $tabel) {
            $baris = DB::table($tabel)->orderBy('id')->first();
            if (! $baris) {
                $bagian[] = "{$tabel}: tabel kosong, tidak dapat diuji";
                $ok = $ok === false ? false : null;

                continue;
            }
            $salinan = (array) $baris;
            unset($salinan['id']);
            try {
                DB::table($tabel)->insert($salinan);
                $bagian[] = "{$tabel}: sisipan ganda DITERIMA (tidak ada constraint unik!)";
                $ok = false;
            } catch (Throwable $e) {
                $pesan = $e->getMessage();
                $pos = strpos($pesan, 'UNIQUE');
                $bagian[] = "{$tabel}: ditolak (".($pos !== false ? substr($pesan, $pos, 90) : substr($pesan, 0, 90)).')';
                if ($pos === false) {
                    $ok = $ok === false ? false : null;
                }
            }
        }

        // upsert pada stock_prices, sama seperti yang dipakai DatasetController
        $harga = StockPrice::query()->orderBy('id')->first();
        if ($harga) {
            $awal = StockPrice::query()->count();
            $closeLama = (float) $harga->close;
            $closeBaru = $closeLama + 1;
            try {
                StockPrice::upsert([[
                    'stock_id' => $harga->stock_id,
                    'date' => $harga->date instanceof \DateTimeInterface ? $harga->date->format('Y-m-d') : substr((string) $harga->date, 0, 10),
                    'open' => $harga->open, 'high' => $harga->high, 'low' => $harga->low,
                    'close' => $closeBaru, 'volume' => $harga->volume,
                ]], ['stock_id', 'date'], ['open', 'high', 'low', 'close', 'volume']);
                $akhir = StockPrice::query()->count();
                $closeSekarang = (float) StockPrice::query()->whereKey($harga->id)->value('close');
                $upOk = $akhir === $awal && abs($closeSekarang - $closeBaru) < 0.005;
                $bagian[] = "upsert stock_prices: baris {$awal}->{$akhir}; close {$closeLama}->{$closeSekarang} (".($upOk ? 'diperbarui tanpa duplikasi' : 'GAGAL').')';
                $ok = $upOk ? $ok : false;
            } catch (Throwable $e) {
                $bagian[] = 'upsert stock_prices GAGAL: '.substr($e->getMessage(), 0, 120);
                $ok = false;
            }
        }

        $this->catat('D-01', $ok, implode('; ', $bagian));
    }

    // ------------------------------------------------------------------ D-02

    private function d02(): void
    {
        $sid = $this->sisip('stocks', ['ticker' => 'ZZUJ', 'name' => 'Emiten Uji', 'sector' => 'Perbankan']);
        foreach (['2026-01-02', '2026-01-05'] as $tgl) {
            $this->sisip('stock_prices', ['stock_id' => $sid, 'date' => $tgl, 'open' => 1, 'high' => 1, 'low' => 1, 'close' => 1, 'volume' => 1]);
        }
        $mid = $this->sisip('pre_trained_models', [
            'stock_id' => $sid, 'lookback_window' => 21, 'file_path' => 'uji/model_zzuj_21.keras', 'file_format' => 'keras',
            'model_type' => 'price_scaled', 'is_transfer' => false, 'is_active' => false,
        ]);
        $this->sisip('predictions', [
            'pre_trained_model_id' => $mid, 'stock_id' => $sid, 'date' => '2026-01-02', 'phase' => 'holdout', 'predicted_price' => 1,
        ]);
        $uid = DB::table('users')->value('id');
        if ($uid) {
            $this->sisip('watchlists', ['user_id' => $uid, 'stock_id' => $sid]);
        }

        $tabel = ['stock_prices', 'pre_trained_models', 'predictions', 'watchlists'];
        $hitung = fn () => collect($tabel)->mapWithKeys(fn ($t) => [$t => DB::table($t)->where('stock_id', $sid)->count()])->all();
        $sebelum = $hitung();

        try {
            Stock::query()->whereKey($sid)->get()->each->delete();
            $sesudah = $hitung();
            $ok = collect($sesudah)->every(fn ($n) => $n === 0) && collect($sebelum)->except($uid ? [] : ['watchlists'])->every(fn ($n) => $n > 0);
            $this->catat('D-02', $ok, 'Baris anak sebelum hapus '.json_encode($sebelum).'; sesudah '.json_encode($sesudah)
                .($uid ? '' : '; watchlists tidak diuji karena belum ada pengguna'));
        } catch (Throwable $e) {
            $this->catat('D-02', false, 'Penghapusan emiten ditolak: '.substr($e->getMessage(), 0, 160));
        }
    }

    // ------------------------------------------------------------------ D-03

    private function d03(string $ticker, int $lookback): void
    {
        $model = PreTrainedModel::query()
            ->where('lookback_window', $lookback)
            ->whereHas('stock', fn ($q) => $q->where('ticker', strtoupper($ticker)))
            ->first();
        if (! $model) {
            $this->catat('D-03', null, "Model {$ticker} lookback {$lookback} tidak ditemukan di tabel pre_trained_models.");

            return;
        }

        $rm = new ReflectionMethod(PredictionService::class, 'syncHoldoutPredictions');
        $svc = $rm->isStatic() ? null : app(PredictionService::class);

        $jalankan = function () use ($rm, $svc, $model) {
            $t0 = microtime(true);
            $ret = $rm->invoke($svc, $model);
            $m = DB::table('pre_trained_models')->where('id', $model->id)->first();
            $hold = DB::table('predictions')->where('pre_trained_model_id', $model->id)->where('phase', 'holdout')->count();
            $ganda = DB::selectOne('select count(*) as n from (select date from predictions where pre_trained_model_id = ? group by date having count(*) > 1) t', [$model->id])->n;

            return [
                'ret' => $ret, 'holdout' => $hold, 'ganda' => (int) $ganda, 'detik' => round(microtime(true) - $t0, 1),
                'mae' => $m->holdout_mae, 'rmse' => $m->holdout_rmse, 'mape' => $m->holdout_mape,
            ];
        };

        try {
            $a = $jalankan();
            $b = $jalankan();
        } catch (Throwable $e) {
            $this->catat('D-03', null, 'syncHoldoutPredictions gagal dijalankan (FastAPI aktif di port 8001?): '.substr($e->getMessage(), 0, 160));

            return;
        }

        $ok = $a['holdout'] > 0 && $a['holdout'] === $b['holdout'] && $a['ganda'] === 0 && $b['ganda'] === 0
            && $a['mae'] === $b['mae'] && $a['rmse'] === $b['rmse'] && $a['mape'] === $b['mape'];
        $this->catat('D-03', $a['holdout'] > 0 ? $ok : null,
            "{$ticker} lookback {$lookback}: panggilan 1 -> {$a['holdout']} baris holdout ({$a['detik']} dtk); panggilan 2 -> {$b['holdout']} baris ({$b['detik']} dtk); "
            ."tanggal ganda {$a['ganda']}/{$b['ganda']}; MAE {$a['mae']}/{$b['mae']}; RMSE {$a['rmse']}/{$b['rmse']}; MAPE {$a['mape']}/{$b['mape']}"
            .($a['holdout'] > 0 ? '' : ' (0 baris: sinkronisasi gagal, cek FastAPI)'));
    }

    // ------------------------------------------------------------------ D-04

    private function d04(): void
    {
        $sid = Stock::query()->value('id');
        if (! $sid) {
            $this->catat('D-04', null, 'Tabel stocks kosong, tidak dapat diuji.');

            return;
        }

        $kasus = [
            // format file_path sama dengan yang dibuat PreTrainedModelController: ml_services/models/<nama berkas>
            ['ml_services/models/model_general_9001.keras', 9001, 'general_return'],
            ['ml_services/models/model_bbca_9002.keras', 9002, 'price_scaled'], // kontrol: bukan model umum, tidak boleh dikunci
        ];
        $bagian = [];
        $ok = true;

        foreach ($kasus as [$path, $lb, $harap]) {
            try {
                $m = new PreTrainedModel();
                $m->forceFill([
                    'stock_id' => $sid, 'lookback_window' => $lb, 'file_path' => $path, 'file_format' => 'keras',
                    'model_type' => 'price_scaled', 'is_transfer' => false, 'is_active' => false,
                ])->save();
                $saatBuat = $m->fresh()->model_type;

                $m->model_type = 'price_scaled'; // usaha mengubah tipe
                $m->save();
                $saatUbah = $m->fresh()->model_type;

                $bagian[] = "{$path}: dibuat sebagai price_scaled -> {$saatBuat}; diubah ke price_scaled -> {$saatUbah} (harapan {$harap})";
                $ok = ($saatBuat === $harap && $saatUbah === $harap) ? $ok : false;
            } catch (Throwable $e) {
                $bagian[] = "{$path}: galat ".substr($e->getMessage(), 0, 100);
                $ok = null;
            }
        }

        $this->catat('D-04', $ok, implode('; ', $bagian));
    }
}
