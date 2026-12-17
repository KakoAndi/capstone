<x-layouts.app>

{{-- ============================ 1. HERO ============================ --}}
<section class="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-16 lg:grid-cols-2 lg:pt-24">
    <div>
        <h1 class="font-display text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl">
            Prediksi harga saham 4 bank utama Indonesia dengan model LSTM terbaik.
        </h1>
        <p class="mt-6 max-w-prose text-lg leading-relaxed text-slate-600">
            Fokus pada BBCA, BBRI, BMRI, dan BBNI menggunakan base model Bidirectional LSTM Multivariat
            terlatih dari Google Colab dengan lookback window terbaik untuk masing-masing emiten.
        </p>
        <div class="mt-9 flex flex-wrap gap-3">
            <x-button :href="route('dashboard')">Jelajahi Dashboard</x-button>
            <x-button href="#tentang" variant="ghost">Pelajari proyek</x-button>
        </div>
    </div>

    {{-- Ilustrasi interaktif: pilih emiten, area biru elektrik menyesuaikan lookback terbaiknya --}}
    <div x-data="{
            selected: 'BBCA',
            banks: [
                { ticker: 'BBCA', w: 42 },
                { ticker: 'BBRI', w: 42 },
                { ticker: 'BMRI', w: 42 },
                { ticker: 'BBNI', w: 126 },
            ],
            get w() { return this.banks.find(b => b.ticker === this.selected)?.w ?? 42; }
         }"
         class="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
        <div class="flex flex-wrap gap-2" role="group" aria-label="Lookback terbaik per emiten">
            <template x-for="b in banks" :key="b.ticker">
                <button type="button" x-on:click="selected = b.ticker"
                        x-text="b.ticker + ' · ' + b.w + ' hari'"
                        :class="selected === b.ticker ? 'bg-ink text-white' : 'bg-mist text-ink hover:bg-slate-200'"
                        class="rounded-lg px-3 py-1.5 text-sm font-semibold transition-all duration-200 btn-fx"></button>
            </template>
        </div>

        <svg viewBox="0 0 480 220" class="mt-4 w-full" role="img"
             aria-label="Ilustrasi jendela lookback terbaik pada deret harga">
            {{-- jendela lookback: lebar mengikuti lookback terbaik emiten --}}
            <rect :x="440 - (w / 126) * 400" y="16" :width="(w / 126) * 400" height="188" rx="10"
                  fill="#0066CC" fill-opacity="0.12" stroke="#0066CC" stroke-opacity="0.45"
                  class="transition-all duration-500 ease-out"/>
            {{-- deret harga skematis (ilustrasi, bukan data pasar) --}}
            <path d="M10 150 C50 120 70 170 110 140 S180 90 220 120 S290 170 330 110 S400 60 440 90"
                  fill="none" stroke="#051336" stroke-width="3" stroke-linecap="round"/>
            {{-- titik yang ditebak model: harga penutupan berikutnya --}}
            <circle cx="456" cy="76" r="7" fill="#00E676" stroke="#051336" stroke-width="1.5"/>
            <line x1="440" y1="90" x2="456" y2="76" stroke="#00E676" stroke-width="2.5" stroke-dasharray="3 3"/>
        </svg>

        <p class="mt-2 text-sm text-slate-600">
            Model terbaik <span class="font-semibold text-ink" x-text="selected"></span> membaca
            <span class="font-semibold text-ink" x-text="w"></span> hari perdagangan terakhir (area biru elektrik)
            untuk memprediksi harga penutupan berikutnya (titik hijau). Ilustrasi konsep, bukan data pasar.
        </p>
    </div>
</section>

{{-- ========================= 2. ABOUT PROJECT ========================= --}}
<section id="tentang" class="scroll-mt-20 bg-mist py-20">
    <div class="mx-auto max-w-6xl px-5">
        <h2 class="font-display text-3xl font-extrabold tracking-tight">Tentang proyek</h2>
        <p class="mt-4 max-w-prose leading-relaxed text-slate-600">
            VEKTORIS menyajikan prediksi harga penutupan harian untuk 4 saham sektor perbankan Indonesia
            (BBCA, BBRI, BMRI, dan BBNI) menggunakan base model Bidirectional LSTM Multivariat
            yang telah dilatih di Google Colab dengan lookback window terbaik masing-masing emiten.
        </p>

        <div class="mt-10 grid gap-6 md:grid-cols-3">
            <x-card>
                <h3 class="font-display text-xl font-extrabold">Base model dari Google Colab</h3>
                <p class="mt-3 leading-relaxed text-slate-600">
                    Seluruh prediksi dijalankan menggunakan pre-trained model Bidirectional LSTM Multivariat
                    (12 fitur OHLCV &amp; teknikal) yang sudah dilatih di Google Colab, tanpa training ulang di web.
                </p>
            </x-card>
            <x-card>
                <h3 class="font-display text-xl font-extrabold">Arsitektur microservice</h3>
                <p class="mt-3 leading-relaxed text-slate-600">
                    Layanan Python (FastAPI) memuat file model (.keras) dan scaler (.pkl) tersimpan,
                    lalu Laravel dan SQLite menyajikan grafik serta proyeksi secara interaktif di dashboard.
                </p>
            </x-card>
            <x-card>
                <h3 class="font-display text-xl font-extrabold">Lookback terbaik per emiten</h3>
                <p class="mt-3 leading-relaxed text-slate-600">
                    Setiap saham langsung menggunakan satu lookback window terbaik hasil eksperimen
                    (42 hari untuk BBCA, BBRI, BMRI; 126 hari untuk BBNI) agar hasil prediksi tetap optimal.
                </p>
            </x-card>
        </div>
    </div>
</section>

{{-- ======================== 3. SUPPORTED STOCKS ======================== --}}
<section id="saham" class="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
    <h2 class="font-display text-3xl font-extrabold tracking-tight">Saham yang didukung</h2>
    <p class="mt-4 max-w-prose leading-relaxed text-slate-600">Empat emiten perbankan dengan data harian yang sama panjang.</p>

    <div class="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        @foreach ([
            'BBCA' => ['name' => 'PT Bank Central Asia Tbk', 'logo' => 'images/banks/bbca.png'],
            'BBRI' => ['name' => 'PT Bank Rakyat Indonesia (Persero) Tbk', 'logo' => 'images/banks/bbri.png'],
            'BMRI' => ['name' => 'PT Bank Mandiri (Persero) Tbk', 'logo' => 'images/banks/bmri.png'],
            'BBNI' => ['name' => 'PT Bank Negara Indonesia (Persero) Tbk', 'logo' => 'images/banks/bbni.png'],
        ] as $ticker => $info)
            <x-card :href="route('dashboard', $ticker)" class="flex flex-col justify-between">
                <div>
                    <div class="flex h-14 items-center justify-between gap-3 rounded-xl bg-white p-2">
                        <img src="{{ asset($info['logo']) }}" alt="Logo {{ $ticker }}" class="max-h-9 w-auto max-w-[120px] object-contain">
                        <span class="rounded-lg bg-mist px-2.5 py-1 font-display text-xs font-extrabold tracking-wide text-harbor">{{ $ticker }}</span>
                    </div>
                    <div class="mt-4 font-display text-2xl font-extrabold tracking-tight text-ink transition-colors duration-300 group-hover:text-harbor">{{ $ticker }}</div>
                    <div class="mt-1 text-sm leading-snug text-slate-600">{{ $info['name'] }}</div>
                </div>
                <div class="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-harbor">
                    Lihat prediksi
                    <svg class="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7"/></svg>
                </div>
            </x-card>
        @endforeach
    </div>
</section>

{{-- ======================= 4. FEATURE HIGHLIGHTS ======================= --}}
<section id="fitur" class="scroll-mt-20 bg-ink py-20 text-white">
    <div class="mx-auto max-w-6xl px-5">
        <h2 class="font-display text-3xl font-extrabold tracking-tight">Yang membuat hasilnya bisa dipercaya</h2>

        <div class="mt-10 grid gap-6 md:grid-cols-2">
            <x-card class="!border-white/15 !bg-white/5 hover:!border-growth">
                <h3 class="font-display text-xl font-extrabold">Evaluasi walk-forward &amp; holdout</h3>
                <p class="mt-3 leading-relaxed text-slate-300">
                    Setiap base model dievaluasi menjaga urutan waktu, dengan 20% data terakhir
                    disimpan sebagai final holdout yang hanya diuji sekali.
                </p>
            </x-card>
            <x-card class="!border-white/15 !bg-white/5 hover:!border-growth">
                <h3 class="font-display text-xl font-extrabold">Metrik &amp; akurasi terbuka</h3>
                <p class="mt-3 leading-relaxed text-slate-300">
                    MAE, RMSE, MAPE, serta akurasi aktual vs LSTM ditampilkan transparan
                    langsung dari hasil evaluasi model terbaik di tiap emiten.
                </p>
            </x-card>
            <x-card class="!border-white/15 !bg-white/5 hover:!border-growth">
                <h3 class="font-display text-xl font-extrabold">Proyeksi &amp; analisa teknikal</h3>
                <p class="mt-3 leading-relaxed text-slate-300">
                    Tersedia proyeksi rekursif 1–20 hari bursa ke depan serta grafik analisa teknikal
                    (candlestick, volume, SMA, Support &amp; Resistance, dan MACD).
                </p>
            </x-card>
            <x-card class="!border-white/15 !bg-white/5 hover:!border-growth">
                <h3 class="font-display text-xl font-extrabold">Ekspor CSV dan PDF</h3>
                <p class="mt-3 leading-relaxed text-slate-300">
                    Unduh riwayat prediksi dan ringkasan metrik evaluasi untuk dianalisis ulang
                    atau dilampirkan dalam laporan capstone.
                </p>
            </x-card>
        </div>

        <div class="mt-12 flex flex-wrap items-center gap-4">
            <x-button :href="route('dashboard')" variant="secondary">Jelajahi Dashboard</x-button>
            <span class="text-slate-300">Masuk atau daftar akan diminta jika belum login.</span>
        </div>
    </div>
</section>

</x-layouts.app>
