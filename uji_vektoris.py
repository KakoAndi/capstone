#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
uji_vektoris.py - alat bantu pengujian VEKTORIS (Tabel 4.6, 4.7, dan 4.8 pada laporan Backend Developer).

Hanya memakai pustaka standar Python (pandas bersifat opsional, dipakai untuk uji W-08 bila terpasang).

Subperintah:
  api      A-01 s.d. A-06 : uji layanan FastAPI (pengganti curl)
  reload   A-07           : uji muat-ulang model tanpa restart Uvicorn (berkas model dicadangkan dan dipulihkan otomatis)
  db       D-01, D-02     : uji constraint unik, upsert, dan kunci asing pada SALINAN database.sqlite (data asli tidak disentuh)
  web      W-01 (sebagian), W-03, W-04, W-08 : uji Laravel lewat HTTP (akses sebelum verifikasi, throttle, 403 admin, ekspor)
  metrik   Tabel 4.8      : hitung ulang MAE/RMSE/MAPE holdout dari CSV hasil ekspor

Setiap subperintah mencetak tabel hasil dan menulis CSV. Kolom "status_saran" hanyalah saran otomatis:
keputusan Sesuai / Tidak Sesuai tetap di tangan Anda, berdasarkan hasil pengamatan yang sebenarnya.
"""
import argparse
import csv
import getpass
import http.cookiejar
import io
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

try:  # konsol Windows sering bukan UTF-8
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SESUAI, TIDAK, CEK = "Sesuai", "Tidak Sesuai", "Perlu dicek"


# --------------------------------------------------------------------------- utilitas umum
class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Jangan ikuti pengalihan, supaya kode 302/Location terlihat."""

    def redirect_request(self, *args, **kwargs):
        return None


def fetch(opener, method, url, data=None, headers=None, timeout=60):
    body, h = None, dict(headers or {})
    if data is not None:
        if isinstance(data, dict):
            body = urllib.parse.urlencode(data).encode()
            h.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            body = data
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    t0 = time.perf_counter()
    try:
        r = opener.open(req, timeout=timeout)
        status, hdrs, raw = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:  # termasuk 3xx saat NoRedirect dipakai
        status, hdrs, raw = e.code, e.headers, e.read()
    except Exception as e:
        return dict(status=None, ms=(time.perf_counter() - t0) * 1000, raw=b"", headers={}, error=str(e))
    return dict(status=status, ms=(time.perf_counter() - t0) * 1000, raw=raw, headers=hdrs, error=None)


def as_json(res):
    try:
        return json.loads(res["raw"].decode("utf-8", "replace"))
    except Exception:
        return None


def as_text(res):
    return res["raw"].decode("utf-8", "replace")


class Recorder:
    def __init__(self):
        self.rows = []

    def add(self, no, skenario, hasil, ok, detail=""):
        saran = SESUAI if ok is True else TIDAK if ok is False else CEK
        self.rows.append(dict(no=no, skenario=skenario, hasil_pengujian=hasil, status_saran=saran, detail=detail))
        print(f"[{no}] {saran:<11} {hasil}")

    def save(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["no", "skenario", "hasil_pengujian", "status_saran", "detail"])
            w.writeheader()
            w.writerows(self.rows)
        print(f"\nHasil disimpan ke: {os.path.abspath(path)}")


def next_bday(d):
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def pdate(s):
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


# --------------------------------------------------------------------------- api : A-01 .. A-06
def cmd_api(a):
    base = a.base.rstrip("/")
    op = urllib.request.build_opener()
    G = lambda p, t=None: fetch(op, "GET", base + p, timeout=t or a.timeout)
    rec = Recorder()
    tk, lb = a.ticker, a.lookback

    # A-01
    r = G("/health")
    if r["status"] is None:
        print(f"Layanan FastAPI tidak terjangkau di {base}: {r['error']}\nPastikan uvicorn berjalan (python -m uvicorn main:app --host 127.0.0.1 --port 8001).")
        return 1
    j = as_json(r) or {}
    rec.add("A-01", "GET /health",
            f"HTTP {r['status']}; status={j.get('status')}; db_exists={j.get('db_exists')}; {r['ms']:.0f} ms",
            r["status"] == 200 and j.get("status") == "ok" and j.get("db_exists") is True)

    # A-02
    r = G(f"/predict?ticker={tk}&lookback={lb}&horizon=5")
    j = as_json(r) or {}
    fc = j.get("forecasts") or []
    if r["status"] == 200 and len(fc) == 5:
        last = pdate(j["last_data_date"])
        chain = [last] + [pdate(f["date"]) for f in fc]
        consec = all(next_bday(chain[i]) == chain[i + 1] for i in range(5))
        rec.add("A-02", f"GET /predict {tk} lookback {lb} horizon 5",
                f"HTTP 200; 5 proyeksi {chain[1]} s.d. {chain[-1]}; data terakhir {last}; hari kerja berurutan={consec}; "
                f"harga {fc[0]['predicted_close']}..{fc[-1]['predicted_close']}; model_type={j.get('model_type')}; {r['ms']:.0f} ms", consec)
    else:
        rec.add("A-02", f"GET /predict {tk} lookback {lb} horizon 5", f"HTTP {r['status']}; {r['error'] or as_text(r)[:200]}", False)

    # A-03
    parts, ok = [], True
    for h, want in ((1, 1), (20, 20)):
        r = G(f"/predict?ticker={tk}&lookback={lb}&horizon={h}")
        j = as_json(r) or {}
        n = len(j.get("forecasts") or [])
        parts.append(f"h={h}: HTTP {r['status']}, {n} proyeksi ({r['ms']:.0f} ms)")
        ok &= (r["status"] == 200 and n == want)
    r = G(f"/predict?ticker={tk}&lookback={lb}&horizon=21")
    parts.append(f"h=21: HTTP {r['status']} ({as_text(r)[:110].strip()})")
    ok &= (r["status"] == 422)
    r2 = G("/health")
    parts.append(f"/health sesudahnya: HTTP {r2['status']}")
    ok &= (r2["status"] == 200)
    rec.add("A-03", "Nilai batas horizon 1, 20, 21", "; ".join(parts), ok)

    # A-04
    parts, ok = [], True
    for label, q in ((f"lookback 99", f"/predict?ticker={tk}&lookback=99&horizon=1"),
                     ("ticker ZZZZ", f"/predict?ticker=ZZZZ&lookback={lb}&horizon=1")):
        r = G(q)
        j = as_json(r)
        terkendali = isinstance(j, dict) and "detail" in j and r["status"] in (404, 409, 422, 500)
        parts.append(f"{label}: HTTP {r['status']}, {'JSON detail' if terkendali else 'BUKAN galat terkendali'}: {as_text(r)[:100].strip()}")
        ok &= terkendali
    r2 = G("/health")
    parts.append(f"/health sesudahnya: HTTP {r2['status']}")
    ok &= (r2["status"] == 200)
    rec.add("A-04", "Model tidak tersedia", "; ".join(parts), ok)

    # A-05
    r = G(f"/evaluate?ticker={tk}&lookback={lb}", t=max(a.timeout, 120))
    j = as_json(r) or {}
    m, pr = j.get("metrics") or {}, j.get("predictions") or []
    if r["status"] == 200 and m and pr:
        rec.add("A-05", f"GET /evaluate {tk} lookback {lb}",
                f"HTTP 200; {len(pr)} baris holdout {pr[0]['date']} s.d. {pr[-1]['date']}; MAE={m.get('mae')}; RMSE={m.get('rmse')}; "
                f"MAPE={m.get('mape')}%; {r['ms']:.0f} ms", all(k in m for k in ("mae", "rmse", "mape")),
                detail="Bandingkan metrik ini dengan nilai tersimpan (Tabel 3.1).")
    else:
        rec.add("A-05", f"GET /evaluate {tk} lookback {lb}", f"HTTP {r['status']}; {r['error'] or as_text(r)[:200]}", False)

    # A-06
    if a.skip_fetch:
        rec.add("A-06", "GET /fetch-ohlcv", "Dilewati (--skip-fetch).", None)
    else:
        end = date.today()
        start = end - timedelta(days=14)
        r = G(f"/fetch-ohlcv?symbol={tk}&start={start}&end={end}", t=max(a.timeout, 90))
        j = as_json(r) or {}
        if r["status"] == 200 and j.get("rows"):
            ok = str(j.get("symbol", "")).endswith(".JK") and bool(j.get("company_name"))
            rec.add("A-06", f"GET /fetch-ohlcv symbol={tk}",
                    f"HTTP 200; symbol={j.get('symbol')}; company_name={j.get('company_name')}; {j.get('count')} baris "
                    f"({j['rows'][0]['date']} s.d. {j['rows'][-1]['date']}); {r['ms']:.0f} ms", ok)
        else:
            rec.add("A-06", f"GET /fetch-ohlcv symbol={tk}", f"HTTP {r['status']}; {r['error'] or as_text(r)[:200]}", None,
                    detail="Butuh internet dan Yahoo Finance; ulangi bila hanya masalah jaringan.")
    rec.save(a.out)
    return 0


# --------------------------------------------------------------------------- reload : A-07
def cmd_reload(a):
    base = a.base.rstrip("/")
    op = urllib.request.build_opener()
    model, donor = os.path.abspath(a.model), os.path.abspath(a.donor)
    if not (os.path.isfile(model) and os.path.isfile(donor)):
        print("Berkas --model atau --donor tidak ditemukan.")
        return 1
    if os.path.samefile(model, donor):
        print("--donor harus berkas yang berbeda dari --model.")
        return 1

    def snap():
        r = fetch(op, "GET", f"{base}/predict?ticker={a.ticker}&lookback={a.lookback}&horizon=3", timeout=a.timeout)
        j = as_json(r) or {}
        return r["status"], [f["predicted_close"] for f in (j.get("forecasts") or [])]

    s0, p0 = snap()
    print(f"Awal      : HTTP {s0} {p0}")
    if s0 != 200:
        print("Panggilan awal gagal; hentikan.")
        return 1
    bak = model + ".bak_uji"
    shutil.copy2(model, bak)
    print(f"Cadangan  : {bak}")
    p1, s1, p2, s2 = None, None, None, None
    try:
        shutil.copyfile(donor, model)  # waktu modifikasi = sekarang -> kunci cache berubah
        time.sleep(1.2)
        s1, p1 = snap()
        print(f"Model ganti: HTTP {s1} {p1}")
    finally:
        shutil.copy2(bak, model)       # pulihkan berkas asli (beserta waktu modifikasinya)
        os.remove(bak)
        print("Berkas model asli sudah dipulihkan.")
    s2, p2 = snap()
    print(f"Dipulihkan: HTTP {s2} {p2}")

    rec = Recorder()
    if s1 == 200 and p1 != p0:
        ok = (s2 == 200 and p2 == p0)
        rec.add("A-07", "Muat ulang model tanpa restart Uvicorn",
                f"Sebelum {p0}; setelah berkas diganti {p1} (berubah tanpa restart); setelah dipulihkan {p2} "
                f"({'sama dengan awal' if p2 == p0 else 'BERBEDA dari awal'})", ok)
    elif s1 == 200:
        rec.add("A-07", "Muat ulang model tanpa restart Uvicorn",
                "Hasil tidak berubah setelah berkas diganti: model tidak dimuat ulang, atau donor identik dengan model asli.", None)
    else:
        rec.add("A-07", "Muat ulang model tanpa restart Uvicorn",
                f"Model pengganti ditolak (HTTP {s1}); gunakan donor dengan lookback dan fitur yang sama.", None)
    rec.save(a.out)
    return 0


# --------------------------------------------------------------------------- db : D-01, D-02 (pada salinan)
def table_cols(con, table):
    return [(r[1], (r[2] or "").upper(), r[3], r[4], r[5]) for r in con.execute(f"PRAGMA table_info({table})")]


def filler(ctype):
    if any(k in ctype for k in ("INT", "BOOL")):
        return 0
    if any(k in ctype for k in ("DEC", "NUM", "REAL", "FLOA", "DOUB")):
        return 0
    if any(k in ctype for k in ("DATE", "TIME")):
        return "2026-01-01 00:00:00"
    return "uji"


def insert_row(con, table, values):
    vals = dict(values)
    for name, ctype, notnull, dflt, pk in table_cols(con, table):
        if name not in vals and notnull and dflt is None and not pk:
            vals[name] = filler(ctype)
    cols = ", ".join(vals)
    marks = ", ".join("?" for _ in vals)
    cur = con.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(vals.values()))
    return cur.lastrowid


def fk_col(con, table, ref):
    for fk in con.execute(f"PRAGMA foreign_key_list({table})"):
        if fk[2] == ref:
            return fk[3]
    return None


def dup_insert(con, table, rowid):
    cols = [c[0] for c in table_cols(con, table) if not c[4]]
    lst = ", ".join(cols)
    try:
        con.execute(f"INSERT INTO {table} ({lst}) SELECT {lst} FROM {table} WHERE rowid = ?", (rowid,))
        return "DITERIMA (tidak ada constraint unik!)"
    except sqlite3.IntegrityError as e:
        return "ditolak: " + str(e)


def cmd_db(a):
    if not os.path.isfile(a.db):
        print(f"Database tidak ditemukan: {a.db}")
        return 1
    tmp = tempfile.mkdtemp(prefix="uji_db_")
    dst = os.path.join(tmp, "salinan.sqlite")
    s = sqlite3.connect(f"file:{os.path.abspath(a.db)}?mode=ro", uri=True)
    d = sqlite3.connect(dst)
    s.backup(d)
    s.close()
    d.execute("PRAGMA foreign_keys = ON")  # Laravel mengaktifkannya secara bawaan
    print(f"Pengujian dijalankan pada SALINAN: {dst}\n")
    rec = Recorder()

    # ---- D-01
    parts, ok = [], True
    for table in ("stock_prices", "pre_trained_models", "predictions"):
        row = d.execute(f"SELECT rowid FROM {table} LIMIT 1").fetchone()
        if not row:
            parts.append(f"{table}: tabel kosong, tidak dapat diuji")
            ok = None if ok is not False else ok
            continue
        msg = dup_insert(d, table, row[0])
        parts.append(f"{table}: {msg}")
        ok = False if msg.startswith("DITERIMA") else ok
    # upsert pada stock_prices
    try:
        row = d.execute("SELECT stock_id, date, open, high, low, close, volume FROM stock_prices LIMIT 1").fetchone()
        if row:
            have = [c[0] for c in table_cols(d, "stock_prices")]
            n0 = d.execute("SELECT COUNT(*) FROM stock_prices").fetchone()[0]
            c0 = row[5]
            new_close = float(c0) + 1.0
            cols = ["stock_id", "date", "open", "high", "low", "close", "volume"] + [c for c in ("created_at", "updated_at") if c in have]
            vals = list(row[:5]) + [new_close, row[6]] + ["2026-01-01 00:00:00"] * (len(cols) - 7)
            upd = "close = excluded.close" + (", updated_at = excluded.updated_at" if "updated_at" in have else "")
            d.execute(f"INSERT INTO stock_prices ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) "
                      f"ON CONFLICT (stock_id, date) DO UPDATE SET {upd}", vals)
            n1 = d.execute("SELECT COUNT(*) FROM stock_prices").fetchone()[0]
            c1 = d.execute("SELECT close FROM stock_prices WHERE stock_id=? AND date=?", (row[0], row[1])).fetchone()[0]
            up_ok = (n1 == n0 and float(c1) == new_close)
            parts.append(f"upsert stock_prices: baris {n0}->{n1}; close {c0}->{c1} ({'diperbarui tanpa duplikasi' if up_ok else 'GAGAL'})")
            ok = False if not up_ok else ok
    except sqlite3.Error as e:
        parts.append(f"upsert stock_prices GAGAL: {e}")
        ok = False

    rec.add("D-01", "Data ganda pada tiga tabel dan upsert", "; ".join(parts), ok)

    # ---- D-02
    fk_info = []
    for t in ("stock_prices", "pre_trained_models", "predictions", "watchlists"):
        for fk in d.execute(f"PRAGMA foreign_key_list({t})"):
            if fk[2] in ("stocks", "pre_trained_models"):
                fk_info.append(f"{t}.{fk[3]}->{fk[2]} ON DELETE {fk[6]}")
    try:
        sid = insert_row(d, "stocks", {"ticker": "ZZUJ", "name": "Emiten Uji", "sector": "Uji"})
        insert_row(d, "stock_prices", {"stock_id": sid, "date": "2026-01-02", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1})
        insert_row(d, "stock_prices", {"stock_id": sid, "date": "2026-01-05", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1})
        mid = insert_row(d, "pre_trained_models", {"stock_id": sid, "lookback_window": 21, "file_path": "uji/model_zzuj_21.keras",
                                                   "file_format": "keras", "model_type": "price_scaled", "is_active": 0})
        pcol = fk_col(d, "predictions", "pre_trained_models") or "pre_trained_model_id"
        insert_row(d, "predictions", {pcol: mid, "stock_id": sid, "date": "2026-01-02", "phase": "holdout",
                                      "predicted_price": 1})
        uid = d.execute("SELECT id FROM users LIMIT 1").fetchone()
        uid = uid[0] if uid else insert_row(d, "users", {"name": "uji", "email": "uji@example.invalid", "password": "x"})
        insert_row(d, "watchlists", {"user_id": uid, "stock_id": sid})
        before = {t: d.execute(f"SELECT COUNT(*) FROM {t} WHERE stock_id=?", (sid,)).fetchone()[0]
                  for t in ("stock_prices", "pre_trained_models", "predictions", "watchlists")}
        try:
            d.execute("DELETE FROM stocks WHERE id = ?", (sid,))
        except sqlite3.IntegrityError as e:
            rec.add("D-02", "Hapus emiten (kunci asing cascade)", f"DELETE ditolak oleh kunci asing (tidak ada ON DELETE CASCADE): {e}", False)
            raise StopIteration
        after = {t: d.execute(f"SELECT COUNT(*) FROM {t} WHERE stock_id=?", (sid,)).fetchone()[0] for t in before}
        ok = all(v == 0 for v in after.values()) and all(v > 0 for v in before.values())
        rec.add("D-02", "Hapus emiten (kunci asing cascade)",
                f"Baris anak sebelum hapus {before}; sesudah {after}. Aturan FK: {'; '.join(fk_info) or 'tidak ditemukan'}", ok)
    except StopIteration:
        pass
    except sqlite3.Error as e:
        rec.add("D-02", "Hapus emiten (kunci asing cascade)", f"Penyiapan data uji gagal: {e}. Kirim keluaran 'sqlite3 database.sqlite .schema' agar skrip disesuaikan.", None)

    d.close()
    rec.save(a.out)
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


# --------------------------------------------------------------------------- web : W-01 (sebagian), W-03, W-04, W-08
TOKEN_RES = (re.compile(r'name="_token"\s+value="([^"]+)"'), re.compile(r'name="csrf-token"\s+content="([^"]+)"'),
             re.compile(r'content="([^"]+)"\s+name="csrf-token"'))


def csrf(html):
    for rx in TOKEN_RES:
        m = rx.search(html)
        if m:
            return m.group(1)
    return None


def new_session():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect())


def loc(res):
    h = res["headers"]
    return (h.get("Location") if h else None) or ""


LOGIN_POSTS = [0]


def login(op, base, email, password):
    g = fetch(op, "GET", base + "/login")
    tok = csrf(as_text(g))
    if g["status"] != 200 or not tok:
        return None, f"GET /login gagal (HTTP {g['status']}) atau token CSRF tidak ditemukan"
    p = fetch(op, "POST", base + "/login", data={"_token": tok, "email": email, "password": password})
    LOGIN_POSTS[0] += 1
    return p, ""


def login_ok(p):
    return p is not None and p["status"] in (302, 303) and not urllib.parse.urlparse(loc(p)).path.rstrip("/").endswith("/login")


def ask(prefix, label):
    """Email dan password diambil dari variabel lingkungan {PREFIX}_EMAIL/{PREFIX}_PASSWORD, atau ditanyakan (password tidak ditampilkan)."""
    em = os.environ.get(f"{prefix}_EMAIL") or input(f"Email {label} (kosongkan untuk melewati): ").strip()
    if not em:
        return None
    pw = os.environ.get(f"{prefix}_PASSWORD") or getpass.getpass(f"Password {label}: ")
    return em, pw


def export_checks(op, base, rec, ticker, lookback):
    r = fetch(op, "GET", f"{base}/export/{ticker}/{lookback}/csv")
    raw = r["raw"]
    if r["status"] != 200:
        rec.add("W-08", "Ekspor CSV", f"HTTP {r['status']}", False)
    else:
        bom = raw[:3] == b"\xef\xbb\xbf"
        lines = raw.decode("utf-8-sig", "replace").splitlines()
        head = [ln for ln in lines[:4]]
        starts_hash = all(ln.startswith("#") for ln in head[:3])
        info = f"CSV HTTP 200 ({len(raw)} byte); BOM UTF-8={bom}; 3 baris awal diawali '#'={starts_hash}"
        if not starts_hash:
            info += f" (baris pertama: {head[0][:40]!r})"
        pd_msg, pd_ok = "pandas tidak terpasang (dilewati)", None
        try:
            import pandas as pd
            try:
                df = pd.read_csv(io.BytesIO(raw), comment="#", encoding="utf-8")
                pd_ok, pd_msg = True, f"pandas read_csv(comment='#') berhasil: {df.shape[0]} baris, kolom {list(df.columns)[:3]}..."
            except Exception as e:
                pd_ok, pd_msg = False, f"pandas read_csv(comment='#') GAGAL: {str(e)[:120]}"
        except ImportError:
            pass
        rec.add("W-08", "Ekspor CSV", f"{info}; {pd_msg}", bom and pd_ok is not False and starts_hash if pd_ok is not None else (None if bom else False))
    r = fetch(op, "GET", f"{base}/export/{ticker}/{lookback}/pdf", timeout=120)
    ok = r["status"] == 200 and r["raw"][:4] == b"%PDF"
    rec.add("W-08", "Ekspor PDF", f"HTTP {r['status']}; ukuran {len(r['raw'])} byte; awal berkas {r['raw'][:5]!r}", ok)


def cmd_web(a):
    base = a.base.rstrip("/")
    rec = Recorder()
    only = set(a.only.split(",")) if a.only else {"w01", "w04", "w08", "w03"}
    creds = {}
    if only & {"w04", "w08"}:
        creds["visitor"] = ask("VISITOR", "akun visitor terverifikasi")
        creds["admin"] = ask("ADMIN", "akun administrator terverifikasi")
    if "w01" in only or "w03" in only:
        creds["unverified"] = ask("UNVERIFIED", "akun BARU yang belum diverifikasi OTP")

    # ---- W-01 (bagian akses sebelum verifikasi)
    if "w01" in only and creds.get("unverified"):
        op = new_session()
        p, err = login(op, base, *creds["unverified"])
        if not login_ok(p):
            rec.add("W-01", "Akses /dashboard sebelum OTP diverifikasi", f"Login gagal: {err or 'HTTP ' + str(p['status']) + ' -> ' + loc(p)}", None)
        else:
            d = fetch(op, "GET", base + "/dashboard")
            v = fetch(op, "GET", base + "/verify-account")
            ok = d["status"] == 302 and "verify-account" in loc(d)
            rec.add("W-01", "Akses /dashboard sebelum OTP diverifikasi",
                    f"GET /dashboard -> HTTP {d['status']} Location={loc(d)}; GET /verify-account -> HTTP {v['status']}", ok,
                    detail="Cek manual: baris users (role=visitor, email_verified_at kosong, otp_code ter-hash) dan OTP pada storage/logs/laravel.log.")

    # ---- W-04
    if "w04" in only:
        op0 = new_session()
        r = fetch(op0, "GET", base + "/admin/models")
        rec.add("W-04a", "Tamu (belum login) membuka /admin/models", f"HTTP {r['status']} Location={loc(r)}", r["status"] == 302 and "login" in loc(r))
        for role in ("visitor", "admin"):
            if not creds.get(role):
                continue
            op = new_session()
            p, err = login(op, base, *creds[role])
            if not login_ok(p):
                rec.add(f"W-04-{role}", f"Login {role}", f"Login gagal: {err or 'HTTP ' + str(p['status']) + ' -> ' + loc(p)}", None)
                continue
            want = 403 if role == "visitor" else 200
            res = []
            for path in ("/admin/models", "/admin/datasets"):
                r = fetch(op, "GET", base + path)
                res.append((path, r["status"]))
            ok = all(s == want for _, s in res)
            rec.add("W-04", f"Otorisasi rute admin sebagai {role}", "; ".join(f"{p} -> HTTP {s}" for p, s in res) + f" (harapan {want})", ok)
            if role == "admin":
                creds["_admin_op"] = op
            if role == "visitor":
                creds["_visitor_op"] = op

    # ---- W-08
    if "w08" in only:
        op = creds.get("_admin_op") or creds.get("_visitor_op")
        if op is None:
            fresh = creds.get("admin") or creds.get("visitor")
            if fresh:
                op = new_session()
                p, _ = login(op, base, *fresh)
                if not login_ok(p):
                    op = None
        if op is None:
            print("W-08 dilewati: tidak ada sesi login.")
        else:
            export_checks(op, base, rec, a.ticker, a.lookback)

    # ---- W-03 (paling akhir karena membuat IP/akun terkena pembatasan 1 menit)
    if "w03" in only:
        print("\nW-03: pembatasan laju. Skrip menunggu 62 detik di antara kelompok agar penghitung Laravel kembali nol.")
        if LOGIN_POSTS[0]:
            print(f"  ({LOGIN_POSTS[0]} login sudah dikirim pada menit ini; menunggu agar tidak ikut terhitung)")
            time.sleep(62)
        op = new_session()
        res = []
        for i in range(6):
            p, err = login(op, base, "uji-throttle@example.invalid", "salah-" + str(i))
            res.append(p["status"] if p else err)
        ok = all(s != 429 for s in res[:5]) and res[5] == 429
        rec.add("W-03a", "6 percobaan login salah dalam semenit", f"Status berurutan: {res} (harapan: lima pertama bukan 429, keenam 429)", ok)

        if creds.get("unverified"):
            time.sleep(62)
            op = new_session()
            p, err = login(op, base, *creds["unverified"])
            if not login_ok(p):
                rec.add("W-03b", "Kirim ulang OTP 4 kali", f"Login akun belum terverifikasi gagal: {err or 'HTTP ' + str(p['status'])}", None)
            else:
                res = []
                for i in range(4):
                    g = fetch(op, "GET", base + "/verify-account")
                    tok = csrf(as_text(g))
                    r = fetch(op, "POST", base + "/verify-account/resend", data={"_token": tok})
                    res.append(r["status"])
                ok = all(s != 429 for s in res[:3]) and res[3] == 429
                rec.add("W-03b", "Kirim ulang OTP 4 kali dalam semenit", f"Status berurutan: {res} (harapan: tiga pertama bukan 429, keempat 429)", ok)
                time.sleep(62)
                res = []
                for i in range(7):
                    g = fetch(op, "GET", base + "/verify-account")
                    tok = csrf(as_text(g))
                    r = fetch(op, "POST", base + "/verify-account", data={"_token": tok, a.otp_field: "000000"})
                    res.append(r["status"])
                ok = all(s != 429 for s in res[:6]) and res[6] == 429
                rec.add("W-03c", "Verifikasi OTP salah 7 kali dalam semenit", f"Status berurutan: {res} (harapan: enam pertama bukan 429, ketujuh 429)", ok,
                        detail=f"Nama kolom OTP pada formulir diasumsikan '{a.otp_field}'; ubah dengan --otp-field bila berbeda.")
        else:
            print("W-03b/W-03c dilewati: tidak ada akun yang belum terverifikasi.")
        print("Tunggu sekitar 60 detik sebelum login di peramban (penghitung throttle).")
    rec.save(a.out)
    return 0


# --------------------------------------------------------------------------- metrik : Tabel 4.8
REF = {  # nilai tersimpan pada Tabel 4.8/3.1 laporan (MAE, RMSE, MAPE %)
    "BBCA": (106.6281, 148.3595, 1.7082), "BBRI": (48.0342, 69.1214, 1.5459),
    "BMRI": (63.5480, 91.6615, 1.5258), "BBNI": (55.7394, 79.6816, 1.5322),
}


def read_export(path):
    raw = open(path, "rb").read().decode("utf-8-sig", "replace")
    stored, ticker, lookback, rows, header = {}, None, None, [], None
    for line in csv.reader(io.StringIO(raw)):
        if not line:
            continue
        first = line[0].strip()
        if first.startswith("#"):  # baris komentar (bisa berkutip akibat fputcsv)
            text = ",".join(line)
            m = re.search(r"saham=([A-Za-z]{4})", text)
            ticker = m.group(1).upper() if m else ticker
            m = re.search(r"lookback=(\d+)", text)
            lookback = int(m.group(1)) if m else lookback
            for key in ("holdout_mae", "holdout_rmse", "holdout_mape_persen"):
                m = re.search(key + r"[,= ]+([-0-9.eE]+)", text)
                if m:
                    stored[key] = float(m.group(1))
            continue
        if header is None:
            header = [c.strip() for c in line]
            continue
        rows.append(dict(zip(header, line)))
    return ticker, lookback, stored, [r for r in rows if r.get("fase") == "holdout"]


def cmd_metrik(a):
    out = []
    print(f"{'Emiten':<7}{'n':>5} | {'MAE tersimpan':>14}{'MAE hitung':>12}{'sel.':>9} | {'RMSE tersimpan':>15}{'RMSE hitung':>13}{'sel.':>9} | "
          f"{'MAPE tersimpan':>15}{'MAPE hitung':>13}{'sel.':>9} | hasil")
    for path in a.csv:
        tk, lb, st, rows = read_export(path)
        tk = tk or os.path.basename(path)[:12]
        if not rows:
            print(f"{tk}: tidak ada baris fase 'holdout' pada {path}")
            continue
        act = [float(r["harga_aktual"]) for r in rows]
        prd = [float(r["harga_prediksi"]) for r in rows]
        n = len(act)
        mae = sum(abs(x - y) for x, y in zip(act, prd)) / n
        rmse = math.sqrt(sum((x - y) ** 2 for x, y in zip(act, prd)) / n)
        pos = [(x, y) for x, y in zip(act, prd) if x > 0]
        mape = sum(abs(x - y) / x for x, y in pos) / len(pos) * 100
        s_mae, s_rmse, s_mape = st.get("holdout_mae"), st.get("holdout_rmse"), st.get("holdout_mape_persen")
        if tk in REF and None in (s_mae, s_rmse, s_mape):
            s_mae, s_rmse, s_mape = REF[tk]
        d = lambda x, y: (x - y) if (x is not None) else float("nan")
        ok = (abs(d(mae, s_mae)) <= a.tol_mae and abs(d(rmse, s_rmse)) <= a.tol_mae and abs(d(mape, s_mape)) <= a.tol_mape)
        f = lambda v: "-" if v is None else f"{v:.4f}"
        print(f"{tk:<7}{n:>5} | {f(s_mae):>14}{mae:>12.4f}{d(mae, s_mae):>9.4f} | {f(s_rmse):>15}{rmse:>13.4f}{d(rmse, s_rmse):>9.4f} | "
              f"{f(s_mape):>15}{mape:>13.4f}{d(mape, s_mape):>9.4f} | {'dalam toleransi' if ok else 'BERBEDA'}")
        out.append(dict(emiten=tk, lookback=lb, n_holdout=n, mae_tersimpan=s_mae, mae_hitung_ulang=round(mae, 4),
                        rmse_tersimpan=s_rmse, rmse_hitung_ulang=round(rmse, 4), mape_tersimpan=s_mape,
                        mape_hitung_ulang=round(mape, 4), selisih_mae=round(d(mae, s_mae), 4), selisih_rmse=round(d(rmse, s_rmse), 4),
                        selisih_mape=round(d(mape, s_mape), 4), status_saran=SESUAI if ok else CEK))
    if out:
        with open(a.out, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
        print(f"\nToleransi: |selisih| MAE/RMSE <= {a.tol_mae}, MAPE <= {a.tol_mape} poin persen "
              "(harga pada tabel predictions dibulatkan 2 desimal, sedangkan metrik tersimpan dihitung dari nilai tanpa pembulatan).")
        print(f"Hasil disimpan ke: {os.path.abspath(a.out)}")
    return 0


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Alat bantu pengujian VEKTORIS", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, out):
        p.add_argument("--ticker", default="BBCA")
        p.add_argument("--lookback", type=int, default=42)
        p.add_argument("--out", default=out)

    p = sub.add_parser("api", help="A-01..A-06")
    common(p, "hasil_api.csv")
    p.add_argument("--base", default="http://127.0.0.1:8001")
    p.add_argument("--timeout", type=int, default=180, help="batas waktu tiap panggilan (detik); panggilan pertama memuat TensorFlow")
    p.add_argument("--skip-fetch", action="store_true", help="lewati A-06 (butuh internet)")
    p.set_defaults(fn=cmd_api)

    p = sub.add_parser("reload", help="A-07")
    common(p, "hasil_reload.csv")
    p.add_argument("--base", default="http://127.0.0.1:8001")
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--model", required=True, help="berkas model aktif, mis. ml_services\\models\\model_bbca_42.keras")
    p.add_argument("--donor", required=True, help="model lain berlookback dan fitur sama, mis. model_bbri_42.keras")
    p.set_defaults(fn=cmd_reload)

    p = sub.add_parser("db", help="D-01, D-02 (pada salinan database)")
    p.add_argument("--db", default=os.path.join("database", "database.sqlite"))
    p.add_argument("--out", default="hasil_db.csv")
    p.set_defaults(fn=cmd_db)

    p = sub.add_parser("web", help="W-01 (sebagian), W-03, W-04, W-08")
    common(p, "hasil_web.csv")
    p.add_argument("--base", default="http://127.0.0.1:8000")
    p.add_argument("--only", default="", help="daftar dipisah koma: w01,w04,w08,w03 (bawaan: semua)")
    p.add_argument("--otp-field", default="otp", help="nama input OTP pada formulir verifikasi")
    p.set_defaults(fn=cmd_web)

    p = sub.add_parser("metrik", help="Tabel 4.8")
    p.add_argument("csv", nargs="+", help="empat berkas CSV hasil /export/{ticker}/{lookback}/csv")
    p.add_argument("--tol-mae", type=float, default=0.01)
    p.add_argument("--tol-mape", type=float, default=0.001)
    p.add_argument("--out", default="hasil_metrik.csv")
    p.set_defaults(fn=cmd_metrik)

    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
