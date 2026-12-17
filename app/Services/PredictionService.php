<?php

namespace App\Services;

use App\Models\PreTrainedModel;
use App\Models\Prediction;
use App\Models\Stock;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Throwable;

/**
 * Jembatan antara Laravel dan data prediksi/harga.
 *  - series()    : aktual vs prediksi tersimpan di DB (grafik LSTM)
 *  - nextDay()   : prediksi multi-step (rekursif) dari layanan Python FastAPI
 *  - lastActual(): penutupan aktual terakhir (acuan selisih proyeksi)
 *  - technical() : deret harga untuk Analisa Teknikal (OHLCV, atau fallback close-only)
 *
 * Kontrak API Python:
 *   GET {LSTM_API_URL}/predict?ticker=BBCA&lookback=21&horizon=7
 *   200 -> {"ticker","lookback","horizon","next_date","next_close_pred",
 *           "forecasts":[{"step":1,"date":"YYYY-MM-DD","predicted_close":<float>}, ...]}
 */
class PredictionService
{
    /** Memo per-request agar kegagalan/null tidak memicu panggilan HTTP ganda dalam 1 siklus Livewire. */
    private static array $forecastMemo = [];

    /** timestamp milidetik UTC untuk 'YYYY-MM-DD' (sumbu datetime ApexCharts). */
    private function ms(string $date): int
    {
        return strtotime($date . ' 00:00:00 UTC') * 1000;
    }

    /**
     * Deret grafik LSTM. 'actual' = harga aktual dari hasil evaluasi, diperpanjang dengan penutupan terbaru
     * dari stock_prices (setelah Admin memperbarui dataset). Emiten baru tanpa hasil evaluasi tetap punya
     * garis aktual dari stock_prices; garis 'predicted' kosong sampai ada evaluasi.
     */
    public function series(Stock $stock, int $lookback): array
    {
        $model = $stock->models()->where('lookback_window', $lookback)->first();

        $rows = $model
            ? $model->predictions()->orderBy('date')->get(['date', 'phase', 'actual_price', 'predicted_price'])
            : collect();

        $ms = fn ($row) => $this->ms($row->date->format('Y-m-d'));

        if ($stock->prices()->exists()) {
            $actual = $stock->prices()->orderBy('date')->get(['date', 'close'])
                ->map(fn ($p) => [$this->ms($p->date->format('Y-m-d')), (float) $p->close])->all();
        } else {
            $actual = $rows->whereNotNull('actual_price')
                ->map(fn ($r) => [$ms($r), (float) $r->actual_price])->values()->all();
        }

        return [
            'actual'       => $actual,
            'predicted'    => $rows->map(fn ($r) => [$ms($r), (float) $r->predicted_price])->values()->all(),
            'holdoutStart' => ($first = $rows->firstWhere('phase', 'holdout')) ? $ms($first) : null,
        ];
    }

    /** Prediksi 1..20 hari bursa ke depan; null jika layanan Python tidak aktif. */
    public function nextDay(Stock $stock, int $lookback, int $horizon = 1): ?array
    {
        $key = "lstm:forecast:{$stock->ticker}:{$lookback}:{$horizon}";

        if (array_key_exists($key, self::$forecastMemo)) {
            return self::$forecastMemo[$key];
        }

        if ($hit = Cache::get($key)) {
            return self::$forecastMemo[$key] = $hit;
        }

        $downKey = "{$key}:down";
        if (Cache::has($downKey)) {
            return self::$forecastMemo[$key] = null;
        }

        try {
            $response = Http::baseUrl(config('services.lstm.url'))
                ->connectTimeout(3)
                ->timeout(35)
                ->acceptJson()
                ->get('/predict', ['ticker' => $stock->ticker, 'lookback' => $lookback, 'horizon' => $horizon]);

            if (! $response->successful()) {
                Cache::put($downKey, true, now()->addSeconds(15));

                return self::$forecastMemo[$key] = null;
            }

            $data = $response->json();
            // Kompatibel dengan versi API lama (tanpa 'forecasts')
            $data['forecasts'] ??= [[
                'step' => 1, 'date' => $data['next_date'] ?? null, 'predicted_close' => $data['next_close_pred'] ?? null,
            ]];

            Cache::put($key, $data, now()->addMinutes(10)); // hanya hasil sukses yang di-cache

            return self::$forecastMemo[$key] = $data;
        } catch (Throwable) {
            Cache::put($downKey, true, now()->addSeconds(15));

            return self::$forecastMemo[$key] = null; // layanan Python mati: dashboard tetap jalan dari data DB
        }
    }

    /** Penutupan aktual terakhir: dari stock_prices (mengikuti dataset terbaru), cadangan: tabel predictions. */
    public function lastActual(Stock $stock, int $lookback): ?array
    {
        if ($p = $stock->prices()->orderByDesc('date')->first(['date', 'close'])) {
            return ['date' => $p->date->format('Y-m-d'), 'close' => (float) $p->close];
        }

        $model = $stock->models()->where('lookback_window', $lookback)->first();
        $row = $model?->predictions()->whereNotNull('actual_price')->orderByDesc('date')->first(['date', 'actual_price']);

        return $row ? ['date' => $row->date->format('Y-m-d'), 'close' => (float) $row->actual_price] : null;
    }

    /** Hapus cache proyeksi satu saham (dipanggil setelah dataset diperbarui). Hanya kunci milik saham ini. */
    public function forgetForecasts(Stock $stock): void
    {
        foreach (\App\Models\PreTrainedModel::LOOKBACKS as $lb) {
            foreach (range(1, 20) as $h) {
                $key = "lstm:forecast:{$stock->ticker}:{$lb}:{$h}";
                unset(self::$forecastMemo[$key]);
                Cache::forget($key);
                Cache::forget("{$key}:down");
            }
        }
    }

    /**
     * Data Analisa Teknikal. Baris: [t_ms, open, high, low, close, volume].
     *  - mode 'ohlcv'      : dari tabel stock_prices
     *  - mode 'close_only' : fallback, hanya harga penutupan dari tabel predictions (tanpa candlestick/volume)
     *  - mode 'none'       : belum ada data apa pun
     */
    public function technical(Stock $stock, int $lookback): array
    {
        $prices = $stock->prices()->orderBy('date')->get(['date', 'open', 'high', 'low', 'close', 'volume']);

        if ($prices->isNotEmpty()) {
            return ['mode' => 'ohlcv', 'rows' => $prices->map(fn ($p) => [
                $this->ms($p->date->format('Y-m-d')),
                (float) $p->open, (float) $p->high, (float) $p->low, (float) $p->close, (int) $p->volume,
            ])->all()];
        }

        $model = $stock->models()->where('lookback_window', $lookback)->first();
        $rows = $model
            ? $model->predictions()->whereNotNull('actual_price')->orderBy('date')->get(['date', 'actual_price'])
            : collect();

        if ($rows->isEmpty()) {
            return ['mode' => 'none', 'rows' => []];
        }

        return ['mode' => 'close_only', 'rows' => $rows->map(fn ($r) => [
            $this->ms($r->date->format('Y-m-d')),
            ($c = (float) $r->actual_price), $c, $c, $c, 0,
        ])->all()];
    }

    /**
     * Hitung ulang prediksi holdout (20% terakhir) dari layanan Python lalu simpan ke tabel predictions.
     * Mengisi metrik holdout pada model bila masih kosong. Mengembalikan jumlah baris tersimpan (0 jika gagal).
     */
    public function syncHoldoutPredictions(PreTrainedModel $model, bool $forceMetrics = false): int
    {
        $model->loadMissing('stock');

        try {
            $response = Http::baseUrl(config('services.lstm.url'))
                ->timeout(30)->acceptJson()
                ->get('/evaluate', [
                    'ticker'   => $model->stock->ticker,
                    'lookback' => $model->lookback_window,
                ]);

            if (! $response->successful()) {
                return 0;
            }

            $rows = $response->json('predictions', []);
            if (! is_array($rows) || empty($rows)) {
                return 0;
            }

            $now = now();
            $records = [];
            foreach ($rows as $row) {
                $actual = (float) $row['actual_price'];
                $predicted = (float) $row['predicted_price'];
                $absError = abs($actual - $predicted);
                $pctError = $actual > 0 ? ($absError / $actual) * 100 : null;

                $records[] = [
                    'pre_trained_model_id' => $model->id,
                    'stock_id'             => $model->stock_id,
                    'date'                 => $row['date'],
                    'phase'                => 'holdout',
                    'fold'                 => null,
                    'actual_price'         => round($actual, 2),
                    'predicted_price'      => round($predicted, 2),
                    'abs_error'            => round($absError, 4),
                    'pct_error'            => $pctError !== null ? round($pctError, 4) : null,
                    'created_at'           => $now,
                    'updated_at'           => $now,
                ];
            }

            DB::transaction(function () use ($model, $records) {
                $model->predictions()->delete();
                foreach (array_chunk($records, 200) as $chunk) {
                    Prediction::insert($chunk);
                }
            });

            $metrics = $response->json('metrics', []);
            if (is_array($metrics) && ! empty($metrics)) {
                $update = [];
                foreach (['mae' => 'holdout_mae', 'rmse' => 'holdout_rmse', 'mape' => 'holdout_mape'] as $src => $col) {
                    if (($forceMetrics || $model->{$col} === null) && isset($metrics[$src])) {
                        $update[$col] = $metrics[$src];
                    }
                }
                if ($update !== []) {
                    $model->update($update);
                }
            }

            return count($records);
        } catch (Throwable) {
            return 0;
        }
    }
}
