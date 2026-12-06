"""Penyaring Berita versi web. Jalankan: python app.py"""
import time
from datetime import date

from flask import Flask, Response, render_template, request

from berita import FEED_BAWAAN, TOPIK, Pengambil, ambil_banyak, ke_csv, saring_topik, topik_cocok

SEMUA = "Semua feed"
app = Flask(__name__)


class PengambilCache:
    """Menyimpan hasil unduhan sementara agar server berita tidak dibanjiri permintaan."""

    def __init__(self, dasar=None, ttl=300):
        self.dasar, self.ttl, self.simpanan = dasar or Pengambil(), ttl, {}

    def ambil(self, url):
        waktu, daftar = self.simpanan.get(url, (0, None))
        if daftar is None or time.monotonic() - waktu > self.ttl:
            daftar = self.dasar.ambil(url)
            self.simpanan[url] = (time.monotonic(), daftar)
        return daftar


PENGAMBIL = PengambilCache()


def olah(args):
    """Mengunduh dan menyaring sesuai pilihan di formulir. None jika belum ada pencarian."""
    feed = args.get("feed")
    if feed is None:
        return None
    topik = [t for t in args.getlist("topik") if t in TOPIK]
    kecuali = [t for t in args.getlist("kecuali") if t in TOPIK]
    if feed != SEMUA and feed not in FEED_BAWAAN:
        return {"semua": [], "tampil": [], "galat": ["Sumber berita tidak dikenal."], "topik": topik}
    urls = list(FEED_BAWAAN.values()) if feed == SEMUA else [FEED_BAWAAN[feed]]
    semua, galat = ambil_banyak(urls, PENGAMBIL)
    return {"semua": semua, "tampil": saring_topik(semua, topik, kecuali), "galat": galat, "topik": topik}


def tautan_aman(tautan):
    """Hanya tautan web yang dipakai; javascript: dan sejenisnya diganti '#'."""
    return tautan if tautan.startswith(("http://", "https://")) else "#"


@app.route("/")
def beranda():
    hasil = olah(request.args)
    baris = []
    if hasil:
        baris = [{"judul": a.judul, "tautan": tautan_aman(a.tautan), "terbit": a.terbit, "sumber": a.sumber,
                  "topik": topik_cocok(a, hasil["topik"])} for a in hasil["tampil"]]
    return render_template("index.html", hasil=hasil, baris=baris, feed_bawaan=list(FEED_BAWAAN),
                           semua=SEMUA, topik_semua=list(TOPIK), f=request.args,
                           dipilih=request.args.getlist("topik"), dikecualikan=request.args.getlist("kecuali"))


@app.route("/unduh")
def unduh():
    hasil = olah(request.args)
    teks = ke_csv(hasil["tampil"], hasil["topik"]) if hasil else ke_csv([])
    return Response(teks.encode("utf-8-sig"), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=berita-{date.today():%Y-%m-%d}.csv"})


if __name__ == "__main__":
    app.run(debug=True)