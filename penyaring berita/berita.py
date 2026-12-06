"""Mengunduh berita dari RSS, menyaring berdasarkan topik, lalu menyimpan ke CSV."""
import argparse
import html
import io
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path

import pandas as pd
import requests

FEED_BAWAAN = {
    "BBC Indonesia": "https://feeds.bbci.co.uk/indonesia/rss.xml",
    "BBC Dunia": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "BBC Bisnis": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "BBC Teknologi": "https://feeds.bbci.co.uk/news/technology/rss.xml",
}
FEED = FEED_BAWAAN["BBC Indonesia"]


class BeritaError(Exception):
    """Dipakai untuk semua kegagalan mengambil atau membaca feed."""


@dataclass
class Artikel:
    judul: str
    tautan: str
    ringkasan: str
    terbit: str
    sumber: str


def bersihkan(teks):
    """Membuang tag HTML dan merapikan spasi."""
    teks = html.unescape(re.sub(r"<[^>]+>", " ", teks or ""))
    return re.sub(r"\s+", " ", teks).strip()


def tanggal(teks):
    try:
        waktu = parsedate_to_datetime(teks)
    except (TypeError, ValueError):
        return ""
    return waktu.strftime("%Y-%m-%d %H:%M") if waktu else ""


class Pengambil:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.sesi = requests.Session()
        self.sesi.headers["User-Agent"] = "penyaring-berita-portofolio/1.0"

    def ambil(self, url):
        try:
            r = self.sesi.get(url, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            raise BeritaError(f"Gagal mengunduh feed: {e}") from e
        return self.parse(r.content)

    @staticmethod
    def parse(isi):
        """Mengubah XML RSS menjadi daftar Artikel. Item tanpa judul/tautan dilewati."""
        try:
            akar = ET.fromstring(isi)
        except ET.ParseError as e:
            raise BeritaError(f"Isi feed bukan XML yang valid: {e}") from e
        sumber = bersihkan(akar.findtext("channel/title", ""))
        hasil = []
        for item in akar.iterfind("channel/item"):
            judul, tautan = bersihkan(item.findtext("title")), (item.findtext("link") or "").strip()
            if judul and tautan:
                hasil.append(Artikel(judul, tautan, bersihkan(item.findtext("description")),
                                     tanggal(item.findtext("pubDate")), sumber))
        if not hasil:
            raise BeritaError("Tidak ada artikel yang ditemukan di feed.")
        return hasil


def cocok(artikel, kata_kunci):
    """Kata kunci yang ditemukan di judul atau ringkasan artikel."""
    teks = f"{artikel.judul} {artikel.ringkasan}".lower()
    return [k for k in kata_kunci if k.lower() in teks]


def saring(daftar, kata_kunci, kecualikan=()):
    """Artikel yang memuat salah satu kata kunci dan tidak memuat kata yang dikecualikan."""
    hasil = [a for a in daftar if not kecualikan or not cocok(a, kecualikan)]
    return [a for a in hasil if cocok(a, kata_kunci)] if kata_kunci else hasil


def hitung(daftar, kata_kunci):
    """Jumlah artikel per kata kunci."""
    hitungan = Counter()
    for a in daftar:
        hitungan.update(cocok(a, kata_kunci))
    return dict(hitungan)


def urutkan(daftar):
    """Berita terbaru di atas; yang tanpa tanggal di bawah."""
    return sorted(daftar, key=lambda a: a.terbit or "", reverse=True)


def ambil_banyak(urls, pengambil=None):
    """Mengambil beberapa feed. Feed yang gagal dicatat, yang lain tetap diproses."""
    pengambil = pengambil or Pengambil()
    hasil, galat, terlihat = [], [], set()
    for url in urls:
        try:
            artikel = pengambil.ambil(url)
        except BeritaError as e:
            galat.append(str(e))
            continue
        for a in artikel:
            if a.tautan not in terlihat:
                terlihat.add(a.tautan)
                hasil.append(a)
    return urutkan(hasil), galat


TOPIK = {  # nama topik -> kata yang dianggap termasuk topik itu (Indonesia dan Inggris)
    "Ekonomi": ["ekonomi", "inflasi", "pajak", "bank", "saham", "investasi", "harga", "rupiah", "ekspor", "impor",
                "economy", "economic", "inflation", "market", "markets", "trade", "tax", "tariff", "stocks"],
    "Politik": ["politik", "pemilu", "pilkada", "presiden", "menteri", "dpr", "partai", "pemerintah", "parlemen",
                "election", "elections", "president", "minister", "parliament", "government", "vote", "voters"],
    "Teknologi": ["teknologi", "digital", "internet", "aplikasi", "siber", "robot", "kecerdasan buatan",
                  "technology", "tech", "software", "artificial intelligence", "chatbot", "cyber", "chip", "chips"],
    "Kesehatan": ["kesehatan", "penyakit", "rumah sakit", "vaksin", "obat", "virus", "kanker",
                  "health", "disease", "hospital", "vaccine", "cancer", "medical"],
    "Olahraga": ["olahraga", "sepak bola", "bulu tangkis", "liga", "pertandingan", "atlet",
                 "sport", "sports", "football", "match", "tennis", "olympic", "olympics", "league"],
    "Lingkungan": ["lingkungan", "iklim", "banjir", "gempa", "cuaca", "polusi", "kebakaran hutan",
                   "climate", "flood", "floods", "earthquake", "pollution", "wildfire", "emissions"],
    "Hukum": ["hukum", "pengadilan", "korupsi", "polisi", "kejaksaan", "vonis", "tersangka",
              "court", "police", "crime", "trial", "arrest", "law", "laws", "lawsuit"],
    "Pendidikan": ["pendidikan", "sekolah", "siswa", "mahasiswa", "universitas", "guru",
                   "education", "school", "schools", "student", "students", "university"],
    "Hiburan": ["film", "musik", "artis", "konser", "selebritas", "budaya",
                "entertainment", "music", "celebrity", "festival", "movie", "movies"],
    "Dunia": ["perang", "konflik", "pbb", "internasional", "gencatan senjata", "sanksi",
              "war", "wars", "conflict", "united nations", "ceasefire", "sanctions"],
}
# kata dicocokkan utuh, supaya "war" tidak cocok dengan "warning"
POLA = {t: re.compile(r"\b(?:" + "|".join(re.escape(k) for k in kata) + r")\b", re.I) for t, kata in TOPIK.items()}


def topik_cocok(artikel, topik):
    """Topik (dari yang diberikan) yang cocok dengan judul atau ringkasan artikel."""
    teks = f"{artikel.judul} {artikel.ringkasan}"
    return [t for t in topik if t in POLA and POLA[t].search(teks)]


def saring_topik(daftar, topik=(), kecualikan=()):
    """Artikel yang cocok dengan salah satu topik dan tidak cocok dengan topik yang dikecualikan."""
    hasil = [a for a in daftar if not topik_cocok(a, kecualikan)]
    return [a for a in hasil if topik_cocok(a, topik)] if topik else hasil


def hitung_topik(daftar, topik):
    hitungan = Counter()
    for a in daftar:
        hitungan.update(topik_cocok(a, topik))
    return dict(hitungan)


KOLOM_CSV = ["Terbit", "Judul", "Sumber", "Topik", "Ringkasan", "Tautan"]


def aman_csv(teks):
    """Sel yang diawali = + - @ bisa dibaca Excel sebagai rumus, jadi diberi tanda petik."""
    return "'" + teks if isinstance(teks, str) and teks[:1] in ("=", "+", "-", "@") else teks


def ke_csv(daftar, topik=()):
    """Teks CSV untuk Excel Indonesia: pemisah titik koma, kolom berurutan, baris CRLF."""
    baris = [{"Terbit": a.terbit, "Judul": a.judul, "Sumber": a.sumber, "Topik": ", ".join(topik_cocok(a, topik)),
              "Ringkasan": a.ringkasan, "Tautan": a.tautan if a.tautan.startswith(("http://", "https://")) else "",} for a in daftar]
    tabel = pd.DataFrame(baris, columns=KOLOM_CSV).apply(lambda kolom: kolom.map(aman_csv))
    return tabel.to_csv(index=False, sep=";", lineterminator="\r\n")


def simpan_csv(daftar, jalur, topik=()):
    """Menyimpan ke CSV (UTF-8 dengan BOM). Jika file sudah ada, digabung tanpa artikel ganda."""
    jalur = Path(jalur)
    baru = pd.read_csv(io.StringIO(ke_csv(daftar, topik)), sep=";", dtype=str, keep_default_na=False)
    if jalur.exists():
        try:
            lama = pd.read_csv(jalur, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
        except (OSError, ValueError) as e:
            raise BeritaError(f"File lama tidak bisa dibaca: {e}") from e
        if list(lama.columns) != KOLOM_CSV:
            raise BeritaError("File lama formatnya berbeda. Hapus file itu atau pakai nama lain.")
        baru = pd.concat([lama, baru])
    baru = baru.drop_duplicates(subset="Tautan", keep="last").sort_values("Terbit", ascending=False, kind="stable")
    with open(jalur, "w", encoding="utf-8-sig", newline="") as f:
        f.write(baru.to_csv(index=False, sep=";", lineterminator="\r\n"))


def main():
    p = argparse.ArgumentParser(description="Unduh dan saring berita dari RSS.")
    p.add_argument("--url", action="append", help="alamat feed RSS (boleh diulang)")
    p.add_argument("--semua", action="store_true", help="pakai semua feed bawaan")
    p.add_argument("--topik", action="append", choices=list(TOPIK), help="topik yang dicari (boleh diulang)")
    p.add_argument("--kecuali", action="append", choices=list(TOPIK), help="topik yang dikecualikan")
    p.add_argument("--keluar", default="berita.csv")
    args = p.parse_args()
    topik, kecuali = args.topik or [], args.kecuali or []
    urls = list(FEED_BAWAAN.values()) if args.semua else (args.url or [FEED])
    semua, galat = ambil_banyak(urls)
    for g in galat:
        print(f"Peringatan: {g}")
    if not semua:
        raise SystemExit("Error: tidak ada artikel yang berhasil diunduh.")
    terpilih = saring_topik(semua, topik, kecuali)
    print(f"{len(semua)} artikel diunduh, {len(terpilih)} cocok dengan filter.")
    for t, n in hitung_topik(terpilih, topik).items():
        print(f"  {t}: {n}")
    if terpilih:
        try:
            simpan_csv(terpilih, args.keluar, topik)
        except BeritaError as e:
            raise SystemExit(f"Error: {e}")
        print(f"Disimpan ke {args.keluar}")


if __name__ == "__main__":
    main()