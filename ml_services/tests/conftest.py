"""
Konfigurasi bersama untuk pengujian white-box layanan FastAPI (ml_services).

Letakkan folder `tests/` ini di dalam folder `ml_services/` (sejajar dengan main.py).
Semua pengujian memakai SQLite SEMENTARA di folder temp, sehingga database/database.sqlite asli
dan folder models/ asli tidak pernah dibaca maupun diubah.
"""
import json
import sqlite3
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.preprocessing import MinMaxScaler, RobustScaler

# Agar `import main` menemukan ml_services/main.py walaupun pytest dijalankan dari folder lain.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import main  # noqa: E402  (impor setelah sys.path diatur)


class ModelPalsu:
    """Pengganti model Keras. Dipanggil seperti model(x, training=False) dan selalu mengembalikan satu nilai tetap.
    Dengan begitu TensorFlow tidak perlu dimuat dan hasil prediksi bisa dihitung secara deterministik."""

    def __init__(self, nilai: float):
        self.nilai = nilai

    def __call__(self, x, training=False):
        return np.array([[self.nilai]])


class DbUji:
    """Pembungkus kecil untuk mengisi SQLite sementara dengan skema minimum yang dibaca main.py."""

    def __init__(self, path: Path):
        self.path = path
        con = sqlite3.connect(path)
        con.executescript(
            """
            CREATE TABLE stocks (id INTEGER PRIMARY KEY, ticker TEXT);
            CREATE TABLE pre_trained_models (id INTEGER PRIMARY KEY, stock_id INTEGER, lookback_window INTEGER,
                                             file_path TEXT, is_active INTEGER DEFAULT 1);
            CREATE TABLE stock_prices (id INTEGER PRIMARY KEY, stock_id INTEGER, date TEXT,
                                       open REAL, high REAL, low REAL, close REAL, volume INTEGER);
            CREATE TABLE predictions (id INTEGER PRIMARY KEY, pre_trained_model_id INTEGER, date TEXT, actual_price REAL);
            """
        )
        con.commit()
        con.close()

    def jalankan(self, sql: str, params: tuple = ()):
        con = sqlite3.connect(self.path)
        con.execute(sql, params)
        con.commit()
        con.close()

    def tambah_saham(self, ticker: str = "BBCA") -> int:
        self.jalankan("INSERT INTO stocks (ticker) VALUES (?)", (ticker,))
        return 1

    def tambah_model(self, stock_id: int, lookback: int, file_path: str, aktif: int = 1) -> int:
        self.jalankan(
            "INSERT INTO pre_trained_models (stock_id, lookback_window, file_path, is_active) VALUES (?,?,?,?)",
            (stock_id, lookback, file_path, aktif),
        )
        return 1

    def isi_harga(self, stock_id: int, jumlah: int) -> str:
        """Isi `jumlah` harga penutupan pada hari kerja berurutan; mengembalikan tanggal terakhir."""
        hari = pd.bdate_range("2026-01-01", periods=jumlah)
        for i, d in enumerate(hari):
            close = 9000.0 + i * 5
            self.jalankan(
                "INSERT INTO stock_prices (stock_id, date, open, high, low, close, volume) VALUES (?,?,?,?,?,?,?)",
                (stock_id, d.strftime("%Y-%m-%d"), close, close, close, close, 1000),
            )
        return hari[-1].strftime("%Y-%m-%d")


@pytest.fixture
def db_uji(tmp_path, monkeypatch) -> DbUji:
    """Buat SQLite sementara lalu arahkan main.DB_PATH ke sana (query() membaca DB_PATH setiap dipanggil)."""
    db = DbUji(tmp_path / "uji.sqlite")
    monkeypatch.setattr(main, "DB_PATH", db.path)
    return db


@pytest.fixture
def klien() -> TestClient:
    return TestClient(main.app)


@pytest.fixture
def model_palsu(monkeypatch):
    """Ganti main.load_model (yang memuat TensorFlow) dengan ModelPalsu bernilai 0.5."""
    monkeypatch.setattr(main, "load_model", lambda path, mtime: ModelPalsu(0.5))


def buat_berkas_model(folder: Path, ticker: str, lookback: int, *, general: bool = False,
                      meta: dict | None = None, dengan_scaler: bool = True) -> str:
    """Buat berkas model dummy (+ scaler dan metadata) dengan konvensi nama yang dipakai main._resolve_model.

    price_scaled   : model_{ticker}_{lookback}.keras, scaler_{ticker_kecil}_{lookback}.joblib, metadata_{ticker_kecil}_{lookback}.json
    general_return : model_general_{lookback}.keras,  scaler_general_{lookback}.joblib,       metadata_general_{lookback}.json
    Mengembalikan path berkas model (string absolut) untuk diisi ke kolom file_path.
    """
    folder.mkdir(parents=True, exist_ok=True)
    tag = f"general_{lookback}" if general else f"{ticker.lower()}_{lookback}"
    model_file = folder / (f"model_general_{lookback}.keras" if general else f"model_{ticker}_{lookback}.keras")
    model_file.write_bytes(b"berkas-model-palsu")  # isi tidak dibaca, hanya keberadaan berkasnya yang diperiksa

    if dengan_scaler:
        if general:
            sc = RobustScaler().fit(np.linspace(-0.02, 0.02, 50).reshape(-1, 1))
        else:
            sc = MinMaxScaler().fit(np.array([[8000.0], [10000.0]]))
        joblib.dump(sc, folder / f"scaler_{tag}.joblib")

    if meta is None:
        meta = {"lookback_window": lookback}
        if general:
            meta["model_type"] = "general_return"
    (folder / f"metadata_{tag}.json").write_text(json.dumps(meta), encoding="utf-8")
    return str(model_file)
