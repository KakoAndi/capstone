"""
Layanan prediksi LSTM (FastAPI) untuk dashboard Laravel.
Kontrak: GET /predict?ticker=BBCA&lookback=21&horizon=7      (horizon opsional, 1-20, default 1)
         -> {"ticker","lookback","horizon","next_date","next_close_pred","forecasts":[{"step","date","predicted_close"}],
             "last_data_date","data_source","scaler","model_type"}      (lihat PredictionService::nextDay)

Jalankan dari folder ml_services:
    pip install -r requirements.txt
    uvicorn main:app --host 127.0.0.1 --port 8001

Dua jenis model (dikenali dari nama file di tabel pre_trained_models):
  1. price_scaled   : model_{ticker}_{lookback}.keras  + scaler_{ticker}_{lookback}.joblib  + metadata_{ticker}_{lookback}.json
                      Masukan = `lookback` harga Close yang di-scale; keluaran = harga berikutnya.
  2. general_return : model_general_{lookback}.keras   + scaler_general_{lookback}.joblib   + metadata_general_{lookback}.json
                      Model global multi-emiten. Masukan = `lookback` LOG-RETURN harian (RobustScaler global);
                      keluaran = log-return berikutnya; harga = Close_terakhir x exp(return). Butuh lookback+1 harga.

Endpoint tambahan: GET /fetch-ohlcv?symbol=ARTO.JK&start=2023-11-25&end=2026-11-25
  Menarik OHLCV harian dari Yahoo Finance (yfinance, auto_adjust=False -> Close = penutupan mentah) untuk form admin Laravel.

Sumber data harga: tabel stock_prices (mengikuti dataset yang diunggah Admin), cadangan: predictions.actual_price.
"""
import json
import math
import os
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query

BASE_DIR = Path(__file__).resolve().parent.parent  # root proyek Laravel
DB_PATH = Path(os.getenv("DB_DATABASE", BASE_DIR / "database" / "database.sqlite"))
DB_URL = os.getenv("DB_URL") or os.getenv("DATABASE_URL")

app = FastAPI(title="Lookback Bank - LSTM service")


def query(sql: str, params: tuple = ()) -> list[tuple]:
    """Baca DB: PostgreSQL (Supabase via DB_URL) saat cloud, atau SQLite read-only saat lokal."""
    if DB_URL:
        import psycopg

        pg_sql = sql.replace("?", "%s")
        with psycopg.connect(DB_URL) as con:
            with con.cursor() as cur:
                cur.execute(pg_sql, params)
                return cur.fetchall()

    con = sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


# Kunci cache memuat waktu modifikasi file: jika file diganti, versi baru otomatis dimuat.
@lru_cache(maxsize=8)
def load_model(path: str, mtime: float):
    from tensorflow import keras  # impor di sini supaya /health tetap cepat

    return keras.models.load_model(path, compile=False)


@lru_cache(maxsize=16)
def load_scaler(path: str, mtime: float):
    return joblib.load(path)


def fit_dynamic_scaler(ticker: str):
    """Hanya untuk model price_scaled lama tanpa scaler sendiri: fit MinMaxScaler pada seluruh Close emiten itu."""
    from sklearn.preprocessing import MinMaxScaler

    rows = query(
        "SELECT sp.close FROM stock_prices sp JOIN stocks s ON s.id = sp.stock_id WHERE s.ticker = ? ORDER BY sp.date",
        (ticker,),
    )
    if len(rows) < 30:
        raise HTTPException(409, f"Data harga {ticker} hanya {len(rows)} baris, terlalu sedikit untuk men-fit scaler.")
    return MinMaxScaler().fit(np.array([r[0] for r in rows], dtype="float64").reshape(-1, 1))


def last_closes(ticker: str, n: int, model_id: int) -> tuple[list[tuple], str]:
    """`n` penutupan terakhir (urut lama -> baru) dan nama sumbernya."""
    rows = query(
        "SELECT sp.date, sp.close FROM stock_prices sp JOIN stocks s ON s.id = sp.stock_id "
        "WHERE s.ticker = ? ORDER BY sp.date DESC LIMIT ?",
        (ticker, n),
    )
    source = "stock_prices"

    if not rows:  # cadangan: stock_prices belum diisi sama sekali
        rows = query(
            "SELECT date, actual_price FROM predictions WHERE pre_trained_model_id = ? "
            "AND actual_price IS NOT NULL ORDER BY date DESC LIMIT ?",
            (model_id, n),
        )
        source = "predictions"

    if len(rows) < n:
        raise HTTPException(409, f"Riwayat harga {ticker} hanya {len(rows)} hari ({source}), butuh {n}.")

    rows.reverse()
    return rows, source


@app.get("/")
@app.get("/health")
def health():
    return {
        "status": "ok",
        "db_driver": "pgsql" if DB_URL else "sqlite",
        "db": "remote" if DB_URL else str(DB_PATH),
        "db_exists": True if DB_URL else DB_PATH.exists(),
    }


def _resolve_model(ticker: str, lookback: int, active_only: bool = True):
    """Cari model di DB, validasi file & metadata, lalu muat model serta scaler."""
    sql = """SELECT m.id, m.file_path FROM pre_trained_models m
             JOIN stocks s ON s.id = m.stock_id
             WHERE s.ticker = ? AND m.lookback_window = ?"""
    if active_only:
        sql += " AND m.is_active = TRUE"

    rows = query(sql, (ticker, lookback))
    if not rows:
        raise HTTPException(404, f"Tidak ada model {'aktif ' if active_only else ''}untuk {ticker} lookback {lookback}.")
    model_id, file_path = rows[0]

    model_file = Path(file_path)
    if not model_file.is_absolute():
        local_candidate = BASE_DIR / model_file
        docker_candidate = Path(__file__).resolve().parent / "models" / model_file.name
        model_file = local_candidate if local_candidate.exists() else docker_candidate
    if not model_file.exists():
        alt_model = model_file.parent / f"model_{ticker}.keras"
        if alt_model.exists():
            model_file = alt_model
        else:
            raise HTTPException(500, f"File model tidak ditemukan: {model_file}")

    folder = model_file.parent
    general = model_file.name.startswith("model_general_")
    tag = f"general_{lookback}" if general else f"{ticker.lower()}_{lookback}"

    scaler_file = folder / f"scaler_{tag}.joblib"
    if not general and not scaler_file.exists():
        for alt_name in (f"scaler_{ticker}.pkl", f"bundle_{ticker}.joblib", f"scaler_{ticker}.joblib"):
            if (folder / alt_name).exists():
                scaler_file = folder / alt_name
                break

    meta_file = folder / f"metadata_{tag}.json"
    if not general and not meta_file.exists() and (folder / f"metadata_{ticker}.json").exists():
        meta_file = folder / f"metadata_{ticker}.json"

    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    meta_lb = meta.get("lookback_window", meta.get("lookback"))
    if meta_lb is not None and int(meta_lb) != lookback:
        raise HTTPException(409, f"Metadata menyebut lookback {meta_lb}, permintaan {lookback}.")
    if general and meta.get("model_type", "general_return") != "general_return":
        raise HTTPException(409, f"Metadata {meta_file.name} bukan model general_return.")

    model = load_model(str(model_file), model_file.stat().st_mtime)
    if scaler_file.exists():
        scaler, scaler_kind = load_scaler(str(scaler_file), scaler_file.stat().st_mtime), "saved"
    elif general:
        raise HTTPException(500, f"Scaler tidak ditemukan: {scaler_file}")
    else:
        scaler, scaler_kind = fit_dynamic_scaler(ticker), "dynamic"

    return model_id, model, scaler, scaler_kind, general


def _build_ohlcv_features(rows: list[tuple], feature_columns: list[str]) -> pd.DataFrame:
    """Bangun DataFrame fitur teknikal OHLCV untuk model multivariat (dict scaler)."""
    df = pd.DataFrame(rows, columns=["date", "Open", "High", "Low", "Close", "Volume"])
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        df[col] = df[col].astype("float64")

    close = df["Close"]
    df["Log_Return"] = np.log(close / close.shift(1))
    df["HL_Spread"] = (df["High"] - df["Low"]) / close.replace(0, np.nan)
    df["OC_Change"] = (close - df["Open"]) / df["Open"].replace(0, np.nan)
    df["SMA_5_Ratio"] = close / close.rolling(5).mean()
    df["SMA_20_Ratio"] = close / close.rolling(20).mean()
    df["Volume_Log"] = np.log1p(df["Volume"].clip(lower=0))

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    df["RSI_14"] = 100.0 - (100.0 / (1.0 + rs))
    df["Volume_Change"] = df["Volume"].pct_change().replace([np.inf, -np.inf], np.nan)

    df = df.dropna(subset=feature_columns).reset_index(drop=True)
    return df


def _unpack_multivariate_scaler(scaler: dict):
    feat_cols = scaler.get("feature_columns") or scaler["feature_cols"]
    f_scaler = scaler.get("feature_scaler") or scaler["x_scaler"]
    t_scaler = scaler.get("target_scaler") or scaler["y_scaler"]
    x_clip = scaler.get("x_clip")
    alpha = float(scaler.get("return_shrinkage_alpha", 1.0))
    return feat_cols, f_scaler, t_scaler, x_clip, alpha


def _last_ohlcv(ticker: str, n: int) -> list[tuple]:
    rows = query(
        "SELECT sp.date, sp.open, sp.high, sp.low, sp.close, sp.volume FROM stock_prices sp "
        "JOIN stocks s ON s.id = sp.stock_id WHERE s.ticker = ? ORDER BY sp.date DESC LIMIT ?",
        (ticker, n),
    )
    if len(rows) < n:
        raise HTTPException(409, f"Riwayat OHLCV {ticker} hanya {len(rows)} hari, butuh {n}.")
    rows.reverse()
    return rows


@app.get("/predict")
def predict(
    ticker: str = Query(..., pattern=r"^[A-Za-z]{4}$"),
    lookback: int = Query(..., ge=1),
    horizon: int = Query(1, ge=1, le=20),
):
    ticker = ticker.upper()
    model_id, model, scaler, scaler_kind, general = _resolve_model(ticker, lookback, active_only=True)

    # Cabang model multivariat (scaler berupa dict dengan feature_scaler/x_scaler + target_scaler/y_scaler)
    if isinstance(scaler, dict):
        feat_cols, f_scaler, t_scaler, x_clip, alpha = _unpack_multivariate_scaler(scaler)

        ohlcv = _last_ohlcv(ticker, lookback + 30)
        df_base = pd.DataFrame(ohlcv, columns=["date", "Open", "High", "Low", "Close", "Volume"])
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            df_base[col] = df_base[col].astype("float64")

        day = pd.Timestamp(df_base["date"].iloc[-1])
        price = float(df_base["Close"].iloc[-1])
        last_vol = float(df_base["Volume"].iloc[-1])
        forecasts = []
        try:
            for step in range(1, horizon + 1):
                feat_df = _build_ohlcv_features(list(df_base.itertuples(index=False, name=None)), feat_cols)
                if len(feat_df) < lookback:
                    raise HTTPException(409, f"Fitur OHLCV {ticker} hanya {len(feat_df)} baris, butuh {lookback}.")
                x_raw = feat_df[feat_cols].iloc[-lookback:].to_numpy(dtype="float64")
                x_scaled = f_scaler.transform(x_raw)
                if x_clip is not None:
                    x_scaled = np.clip(x_scaled, -float(x_clip), float(x_clip))
                x = x_scaled.reshape(1, lookback, len(feat_cols)).astype("float32")
                y = np.array(model(x, training=False))
                r = float(t_scaler.inverse_transform(y.reshape(-1, 1))[0, 0]) * alpha
                prev_price = price
                price *= math.exp(r)
                day = day + pd.offsets.BDay(1)
                forecasts.append({"step": step, "date": day.strftime("%Y-%m-%d"), "predicted_close": round(price, 2)})
                df_base = pd.concat([
                    df_base,
                    pd.DataFrame([{
                        "date": day.strftime("%Y-%m-%d"),
                        "Open": prev_price,
                        "High": max(prev_price, price),
                        "Low": min(prev_price, price),
                        "Close": price,
                        "Volume": last_vol,
                    }]),
                ], ignore_index=True)
        except ValueError as e:
            raise HTTPException(500, f"Bentuk scaler/model tidak cocok dengan data masukan: {e}")

        return {
            "ticker": ticker,
            "lookback": lookback,
            "horizon": horizon,
            "next_date": forecasts[0]["date"],
            "next_close_pred": forecasts[0]["predicted_close"],
            "forecasts": forecasts,
            "last_data_date": str(ohlcv[-1][0])[:10],
            "data_source": "stock_prices",
            "scaler": "multivariate",
            "model_type": "multivariate_return",
        }

    # Harga penutupan terakhir. Model return butuh satu harga tambahan untuk membentuk `lookback` return.
    last, data_source = last_closes(ticker, lookback + 1 if general else lookback, model_id)
    closes = [float(c) for _, c in last]

    # 4. Prediksi rekursif (autoregressive): hasil tiap langkah menjadi masukan langkah berikutnya
    day = pd.Timestamp(last[-1][0])   # hari bursa pertama = setelah tanggal terakhir di data
    forecasts = []
    try:
        if general:
            returns = list(np.diff(np.log(closes)))          # `lookback` log-return harian terakhir
            price = closes[-1]
            for step in range(1, horizon + 1):
                x = scaler.transform(np.array(returns[-lookback:]).reshape(-1, 1)).reshape(1, lookback, 1).astype("float32")
                y = np.array(model(x, training=False))
                r = float(scaler.inverse_transform(y.reshape(-1, 1))[0, 0])   # prediksi log-return
                returns.append(r)
                price *= math.exp(r)                          # Close_t+1 = Close_t x e^r
                day = day + pd.offsets.BDay(1)                # lewati Sabtu-Minggu (libur bursa belum diperhitungkan)
                forecasts.append({"step": step, "date": day.strftime("%Y-%m-%d"), "predicted_close": round(price, 2)})
        else:
            window = closes[:]
            for step in range(1, horizon + 1):
                x = scaler.transform(np.array(window[-lookback:]).reshape(-1, 1)).reshape(1, lookback, 1)
                y = np.array(model(x, training=False))
                price = float(scaler.inverse_transform(y.reshape(-1, 1))[0, 0])
                window.append(price)                          # geser jendela: tambah prediksi, buang yang terlama
                day = day + pd.offsets.BDay(1)
                forecasts.append({"step": step, "date": day.strftime("%Y-%m-%d"), "predicted_close": round(price, 2)})
    except ValueError as e:
        raise HTTPException(500, f"Bentuk scaler/model tidak cocok dengan data masukan: {e}")

    return {
        "ticker": ticker,
        "lookback": lookback,
        "horizon": horizon,
        "next_date": forecasts[0]["date"],              # kompatibel dengan versi sebelumnya
        "next_close_pred": forecasts[0]["predicted_close"],
        "forecasts": forecasts,
        "last_data_date": str(last[-1][0])[:10],
        "data_source": data_source,
        "scaler": scaler_kind,
        "model_type": "general_return" if general else "price_scaled",
    }


@app.get("/evaluate")
def evaluate(
    ticker: str = Query(..., pattern=r"^[A-Za-z]{4}$"),
    lookback: int = Query(..., ge=1),
):
    """Hitung prediksi holdout (20% data terakhir) dan metrik MAE/RMSE/MAPE dari model aktif."""
    ticker = ticker.upper()
    _, model, scaler, _, general = _resolve_model(ticker, lookback, active_only=False)

    # Cabang model multivariat (scaler berupa dict dengan feature_scaler/x_scaler + target_scaler/y_scaler)
    if isinstance(scaler, dict):
        feat_cols, f_scaler, t_scaler, x_clip, alpha = _unpack_multivariate_scaler(scaler)

        ohlcv = query(
            "SELECT sp.date, sp.open, sp.high, sp.low, sp.close, sp.volume FROM stock_prices sp "
            "JOIN stocks s ON s.id = sp.stock_id WHERE s.ticker = ? ORDER BY sp.date ASC",
            (ticker,),
        )
        df = _build_ohlcv_features(ohlcv, feat_cols)
        if len(df) < lookback + 2:
            raise HTTPException(409, f"Data fitur OHLCV {ticker} hanya {len(df)} baris, butuh minimal {lookback + 2}.")

        split_idx = max(lookback + 1, int(len(df) * 0.8))
        if split_idx >= len(df):
            split_idx = lookback + 1

        try:
            scaled = f_scaler.transform(df[feat_cols].to_numpy(dtype="float64"))
            if x_clip is not None:
                scaled = np.clip(scaled, -float(x_clip), float(x_clip))
            windows = np.array([scaled[i - lookback : i] for i in range(split_idx, len(df))], dtype="float32")
            y_scaled = np.array(model(windows, training=False)).reshape(-1, 1)
            pred_rets = t_scaler.inverse_transform(y_scaled).reshape(-1) * alpha
        except ValueError as e:
            raise HTTPException(500, f"Bentuk scaler/model tidak cocok dengan data masukan: {e}")

        closes = df["Close"].to_numpy(dtype="float64")
        prev_closes = closes[split_idx - 1 : len(df) - 1]
        preds = prev_closes * np.exp(pred_rets)
        actuals = closes[split_idx:]
        dates = [str(d)[:10] for d in df["date"].iloc[split_idx:].tolist()]

        err = np.abs(actuals - preds)
        mae = float(np.mean(err))
        rmse = float(np.sqrt(np.mean((actuals - preds) ** 2)))
        nonzero = actuals > 0
        mape = float(np.mean(err[nonzero] / actuals[nonzero]) * 100.0) if np.any(nonzero) else 0.0

        return {
            "ticker": ticker,
            "lookback": lookback,
            "metrics": {"mae": round(mae, 4), "rmse": round(rmse, 4), "mape": round(mape, 4)},
            "predictions": [
                {
                    "date": dates[idx],
                    "actual_price": round(float(actuals[idx]), 2),
                    "predicted_price": round(float(preds[idx]), 2),
                }
                for idx in range(len(actuals))
            ],
        }

    rows = query(
        "SELECT sp.date, sp.close FROM stock_prices sp "
        "JOIN stocks s ON s.id = sp.stock_id WHERE s.ticker = ? ORDER BY sp.date ASC",
        (ticker,),
    )
    min_req = lookback + 2 if general else lookback + 1
    if len(rows) < min_req:
        raise HTTPException(409, f"Data harga {ticker} hanya {len(rows)} baris, butuh minimal {min_req}.")

    dates = [str(r[0])[:10] for r in rows]
    closes = np.array([float(r[1]) for r in rows], dtype="float64")

    # Holdout = 20% terakhir (minimal setelah indeks lookback agar jendela selalu penuh)
    min_start = lookback + 1 if general else lookback
    split_idx = max(min_start, int(len(closes) * 0.8))
    if split_idx >= len(closes):
        split_idx = min_start

    try:
        if general:
            log_ret = np.diff(np.log(closes))
            scaled = scaler.transform(log_ret.reshape(-1, 1)).reshape(-1)
            # log_ret[k] adalah return dari closes[k] -> closes[k+1], jadi untuk target closes[i],
            # kita butuh lookback return yang berakhir pada log_ret[i-2] (indeks i-1-lookback .. i-1)
            windows = np.array([scaled[i - 1 - lookback : i - 1] for i in range(split_idx, len(closes))], dtype="float32")
            x = windows.reshape(-1, lookback, 1)
            y_scaled = np.array(model(x, training=False)).reshape(-1, 1)
            pred_rets = scaler.inverse_transform(y_scaled).reshape(-1)
            prev_closes = closes[split_idx - 1 : len(closes) - 1]
            preds = prev_closes * np.exp(pred_rets)
        else:
            scaled = scaler.transform(closes.reshape(-1, 1)).reshape(-1)
            windows = np.array([scaled[i - lookback : i] for i in range(split_idx, len(closes))], dtype="float32")
            x = windows.reshape(-1, lookback, 1)
            y_scaled = np.array(model(x, training=False)).reshape(-1, 1)
            preds = scaler.inverse_transform(y_scaled).reshape(-1)
    except ValueError as e:
        raise HTTPException(500, f"Bentuk scaler/model tidak cocok dengan data masukan: {e}")

    actuals = closes[split_idx:]
    err = np.abs(actuals - preds)
    mae = float(np.mean(err))
    rmse = float(np.sqrt(np.mean((actuals - preds) ** 2)))
    nonzero = actuals > 0
    mape = float(np.mean(err[nonzero] / actuals[nonzero]) * 100.0) if np.any(nonzero) else 0.0

    predictions = [
        {
            "date": dates[split_idx + idx],
            "actual_price": round(float(actuals[idx]), 2),
            "predicted_price": round(float(preds[idx]), 2),
        }
        for idx in range(len(actuals))
    ]

    return {
        "ticker": ticker,
        "lookback": lookback,
        "metrics": {"mae": round(mae, 4), "rmse": round(rmse, 4), "mape": round(mape, 4)},
        "predictions": predictions,
    }


@app.get("/fetch-ohlcv")
def fetch_ohlcv(
    symbol: str = Query(..., pattern=r"^[A-Za-z0-9.\-]{1,15}$"),
    start: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
):
    """OHLCV harian dari Yahoo Finance untuk rentang start..end (end ikut diambil)."""
    symbol = symbol.upper()
    if re.fullmatch(r"[A-Z]{4}", symbol):
        symbol += ".JK"                      # toleran: "ARTO" -> "ARTO.JK"

    try:
        t_start, t_end = pd.Timestamp(start), pd.Timestamp(end)
    except (ValueError, TypeError):
        raise HTTPException(422, "Format tanggal tidak valid. Gunakan YYYY-MM-DD.")
    if t_start > t_end:
        raise HTTPException(422, "Tanggal mulai harus sebelum atau sama dengan tanggal akhir.")

    try:
        import yfinance as yf  # impor di sini supaya /health dan /predict tetap jalan tanpa yfinance
    except ImportError:
        raise HTTPException(500, "Paket yfinance belum terpasang di layanan Python. Jalankan: pip install yfinance")

    try:
        # parameter end di yfinance bersifat eksklusif -> tambah 1 hari agar tanggal akhir ikut terambil
        df = yf.download(
            symbol,
            start=t_start.strftime("%Y-%m-%d"),
            end=(t_end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            auto_adjust=False,               # Close = penutupan mentah (bukan Adj Close)
            progress=False,
        )
    except Exception as exc:  # jaringan, pembatasan laju Yahoo, dsb.
        raise HTTPException(502, f"Gagal mengambil data dari Yahoo Finance: {exc}")

    not_found = (f"Data untuk kode {symbol} tidak ditemukan di Yahoo Finance pada rentang {start} s.d. {end}. "
                 "Periksa kode saham (mis. ARTO.JK) dan rentang tanggal.")
    if df is None or df.empty:
        raise HTTPException(404, not_found)

    if isinstance(df.columns, pd.MultiIndex):        # yfinance terbaru: kolom bertingkat (Price, Ticker)
        df.columns = df.columns.get_level_values(0)

    need = ["Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise HTTPException(502, f"Format data Yahoo Finance tidak dikenali (kolom hilang: {', '.join(missing)}).")

    df = df[need].dropna(subset=["Open", "High", "Low", "Close"]).copy()
    df["Volume"] = df["Volume"].fillna(0)
    if df.empty:
        raise HTTPException(404, not_found)

    dates = pd.to_datetime(df.index).strftime("%Y-%m-%d")
    rows = [
        {"date": d, "open": round(float(o), 4), "high": round(float(h), 4), "low": round(float(l), 4),
         "close": round(float(c), 4), "volume": int(v)}
        for d, (o, h, l, c, v) in zip(dates, df[need].itertuples(index=False, name=None))
    ]

    company = symbol
    try:
        info = yf.Ticker(symbol).info
        company = info.get("longName") or info.get("shortName") or symbol
    except Exception:
        pass                                         # nama perusahaan hanya pelengkap

    return {"symbol": symbol, "ticker_clean": symbol.split(".")[0], "company_name": company, "count": len(rows), "rows": rows}
