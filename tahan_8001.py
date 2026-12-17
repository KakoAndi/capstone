# -*- coding: utf-8 -*-
"""
tahan_8001.py - pendengar palsu untuk uji I-03 (jeda kegagalan layanan prediksi).

Pendengar ini membuka port 8001 seperti FastAPI, MENERIMA setiap koneksi, tetapi tidak pernah membalas.
Laravel akan menunggu sampai batas waktu HTTP-nya habis. Setiap koneksi masuk dicetak lengkap dengan jam,
sehingga terlihat berapa kali Laravel memanggil layanan prediksi.

Pakai (Uvicorn HARUS sudah dimatikan agar port 8001 kosong):
    python tahan_8001.py
Hentikan dengan Ctrl+C.
"""
import socket
import time

HOST, PORT = "127.0.0.1", 8001

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    srv.bind((HOST, PORT))
except OSError as e:
    raise SystemExit(f"Port {PORT} masih dipakai ({e}). Matikan Uvicorn dulu.")
srv.listen(16)
srv.settimeout(1.0)  # accept() bangun tiap 1 detik agar Ctrl+C di Windows langsung berfungsi
print(f"Pendengar menggantung di {HOST}:{PORT}. Koneksi diterima, tidak pernah dibalas. Ctrl+C untuk berhenti.", flush=True)

koneksi, total = [], 0  # simpan objek koneksi agar tidak ditutup oleh Python
try:
    while True:
        try:
            c, addr = srv.accept()
        except socket.timeout:
            continue
        koneksi.append(c)
        total += 1
        print(f"{time.strftime('%H:%M:%S')}  koneksi ke-{total} dari port {addr[1]}", flush=True)
except KeyboardInterrupt:
    print(f"\nBerhenti. Total koneksi yang diterima: {total}.")
