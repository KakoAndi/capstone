"""
Pengujian white-box endpoint GET /predict (ml_services/main.py), bagian "gerbang masuk".

Teknik  : basis path testing + boundary value pada kondisi yang ada di kode.
Cakupan : validasi parameter (Query), main._resolve_model, main.last_closes, dan dua jalur sukses
          (model price_scaled dan general_return). Cabang model multivariat (scaler berupa dict)
          dan endpoint /evaluate, /fetch-ohlcv TIDAK diuji (di luar lingkup white-box sederhana).

Setiap fungsi tes diberi ID jalur (PRD-J1 dst) yang dipakai juga pada tabel kasus uji di laporan.
"""
import pandas as pd
import pytest

from conftest import buat_berkas_model


# ---------------------------------------------------------------------------------------------
# Validasi parameter oleh FastAPI (Query). Tidak menyentuh DB: permintaan ditolak sebelum isi
# fungsi predict() dijalankan, jadi hasil yang benar adalah HTTP 422.
# ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("parameter", [
    "ticker=BBC&lookback=21",      # 3 huruf  : di bawah batas pola ^[A-Za-z]{4}$
    "ticker=BBCAA&lookback=21",    # 5 huruf  : di atas batas
    "ticker=BB1A&lookback=21",     # memuat angka
])
def test_prd_j1_ticker_tidak_valid_ditolak_422(klien, parameter):
    """PRD-J1: ticker harus tepat 4 huruf."""
    assert klien.get(f"/predict?{parameter}").status_code == 422


@pytest.mark.parametrize("parameter", [
    "ticker=BBCA&lookback=0",      # batas bawah ge=1: 0 ditolak
    "ticker=BBCA",                 # lookback wajib diisi
])
def test_prd_j2_lookback_tidak_valid_ditolak_422(klien, parameter):
    """PRD-J2: lookback wajib ada dan >= 1."""
    assert klien.get(f"/predict?{parameter}").status_code == 422


@pytest.mark.parametrize("horizon", [0, 21])
def test_prd_j3_horizon_di_luar_rentang_ditolak_422(klien, horizon):
    """PRD-J3: horizon hanya boleh 1..20 (nilai batas 0 dan 21 ditolak)."""
    assert klien.get(f"/predict?ticker=BBCA&lookback=21&horizon={horizon}").status_code == 422


# ---------------------------------------------------------------------------------------------
# main._resolve_model: kegagalan sebelum model dimuat
# ---------------------------------------------------------------------------------------------
def test_prd_j4_model_tidak_ada_404(klien, db_uji):
    """PRD-J4: saham ada tetapi tidak ada baris model untuk lookback itu -> `if not rows` -> 404."""
    db_uji.tambah_saham("BBCA")
    r = klien.get("/predict?ticker=BBCA&lookback=21")
    assert r.status_code == 404
    assert "Tidak ada model aktif" in r.json()["detail"]


def test_prd_j5_model_nonaktif_404(klien, db_uji, tmp_path):
    """PRD-J5: model ada tetapi is_active=0 -> cabang active_only menyaring baris -> 404."""
    sid = db_uji.tambah_saham("BBCA")
    path = buat_berkas_model(tmp_path / "m", "BBCA", 21)
    db_uji.tambah_model(sid, 21, path, aktif=0)
    assert klien.get("/predict?ticker=BBCA&lookback=21").status_code == 404


def test_prd_j6_berkas_model_hilang_500(klien, db_uji, tmp_path):
    """PRD-J6: baris model ada, berkas .keras tidak ada (dan tidak ada model cadangan) -> 500."""
    sid = db_uji.tambah_saham("BBCA")
    db_uji.tambah_model(sid, 21, str(tmp_path / "tidak_ada" / "model_BBCA_21.keras"))
    r = klien.get("/predict?ticker=BBCA&lookback=21")
    assert r.status_code == 500
    assert "File model tidak ditemukan" in r.json()["detail"]


def test_prd_j7_metadata_lookback_berbeda_409(klien, db_uji, tmp_path):
    """PRD-J7: metadata menyebut lookback 42 padahal diminta 21 -> 409 (sebelum model dimuat)."""
    sid = db_uji.tambah_saham("BBCA")
    path = buat_berkas_model(tmp_path / "m", "BBCA", 21, meta={"lookback_window": 42})
    db_uji.tambah_model(sid, 21, path)
    r = klien.get("/predict?ticker=BBCA&lookback=21")
    assert r.status_code == 409
    assert "Metadata menyebut lookback 42" in r.json()["detail"]


# ---------------------------------------------------------------------------------------------
# main.last_closes: riwayat harga kurang dari lookback
# ---------------------------------------------------------------------------------------------
def test_prd_j8_riwayat_harga_kurang_409(klien, db_uji, tmp_path, model_palsu):
    """PRD-J8: model valid, tetapi stock_prices hanya 10 baris sedangkan lookback 21 -> 409."""
    sid = db_uji.tambah_saham("BBCA")
    db_uji.tambah_model(sid, 21, buat_berkas_model(tmp_path / "m", "BBCA", 21))
    db_uji.isi_harga(sid, 10)
    r = klien.get("/predict?ticker=BBCA&lookback=21")
    assert r.status_code == 409
    assert "hanya 10 hari" in r.json()["detail"]


# ---------------------------------------------------------------------------------------------
# Jalur sukses
# ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("horizon", [1, 7, 20])  # nilai batas bawah, tengah, dan batas atas
def test_prd_j9_sukses_model_price_scaled(klien, db_uji, tmp_path, model_palsu, horizon):
    """PRD-J9: jalur price_scaled penuh. Jumlah proyeksi = horizon, tanggal hanya hari kerja dan berurutan."""
    sid = db_uji.tambah_saham("BBCA")
    db_uji.tambah_model(sid, 21, buat_berkas_model(tmp_path / "m", "BBCA", 21))
    terakhir = db_uji.isi_harga(sid, 60)

    r = klien.get(f"/predict?ticker=BBCA&lookback=21&horizon={horizon}")
    assert r.status_code == 200
    j = r.json()

    assert j["model_type"] == "price_scaled" and j["scaler"] == "saved" and j["data_source"] == "stock_prices"
    assert j["last_data_date"] == terakhir
    assert len(j["forecasts"]) == horizon
    assert [f["step"] for f in j["forecasts"]] == list(range(1, horizon + 1))
    tanggal = [pd.Timestamp(f["date"]) for f in j["forecasts"]]
    assert tanggal[0] > pd.Timestamp(terakhir)                    # proyeksi dimulai setelah data terakhir
    assert all(t.weekday() < 5 for t in tanggal)                  # tidak ada Sabtu/Minggu
    assert tanggal == sorted(tanggal)                             # urut menaik
    assert j["next_close_pred"] == j["forecasts"][0]["predicted_close"]
    assert j["forecasts"][0]["predicted_close"] == pytest.approx(9000.0, abs=0.01)  # MinMax(8000..10000), nilai model 0,5


def test_prd_j10_sukses_model_general_return(klien, db_uji, tmp_path, model_palsu):
    """PRD-J10: jalur general_return (model global, masukan log-return, butuh lookback+1 harga)."""
    sid = db_uji.tambah_saham("BBCA")
    db_uji.tambah_model(sid, 21, buat_berkas_model(tmp_path / "m", "BBCA", 21, general=True))
    db_uji.isi_harga(sid, 60)

    r = klien.get("/predict?ticker=BBCA&lookback=21&horizon=5")
    assert r.status_code == 200
    j = r.json()
    assert j["model_type"] == "general_return"
    assert len(j["forecasts"]) == 5
    assert all(f["predicted_close"] > 0 for f in j["forecasts"])  # harga = Close x exp(return) selalu positif
