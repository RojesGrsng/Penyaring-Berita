import pytest

import app as modul
from app import PengambilCache, app
from berita import Artikel, BeritaError

DATA = [
    Artikel("Ekonomi tumbuh", "https://x/1", "", "2026-12-05 10:00", "BBC"),
    Artikel("Pemilu daerah", "https://x/2", "Ekonomi lokal", "2026-12-04 08:00", "BBC"),
    Artikel("=HYPERLINK(1)", "javascript:alert(1)", "ekonomi", "2026-12-03 09:00", "BBC"),
]


class Palsu:
    def __init__(self):
        self.panggilan = 0

    def ambil(self, url):
        self.panggilan += 1
        if "rusak" in url:
            raise BeritaError("feed rusak")
        return DATA


@pytest.fixture
def klien(monkeypatch):
    palsu = Palsu()
    monkeypatch.setattr(modul, "PENGAMBIL", PengambilCache(palsu))
    app.config["TESTING"] = True
    klien = app.test_client()
    klien.palsu = palsu
    return klien


def test_awal_tidak_mengunduh(klien):
    isi = klien.get("/").get_data(as_text=True)
    assert "klik <b>Cari</b>" in isi and klien.palsu.panggilan == 0


def test_filter_dan_kecualikan(klien):
    isi = klien.get("/?feed=BBC+Indonesia&topik=Ekonomi&kecuali=Politik").get_data(as_text=True)
    assert "Ekonomi tumbuh" in isi and "Pemilu daerah" not in isi
    assert '<span class="lencana">Ekonomi</span>' in isi


def test_tautan_berbahaya_dinetralkan(klien):
    isi = klien.get("/?feed=BBC+Indonesia").get_data(as_text=True)
    assert "javascript:" not in isi


def test_cache_hanya_sekali(klien):
    klien.get("/?feed=BBC+Indonesia&kata=a")
    klien.get("/?feed=BBC+Indonesia&kata=b")
    assert klien.palsu.panggilan == 1


def test_sumber_tidak_dikenal(klien):
    assert "tidak dikenal" in klien.get("/?feed=ngawur").get_data(as_text=True)


def test_unduh_csv_aman(klien):
    r = klien.get("/unduh?feed=BBC+Indonesia&topik=Ekonomi")
    isi = r.get_data(as_text=True)
    assert r.mimetype == "text/csv" and isi.startswith("\ufeffTerbit;Judul")
    assert "'=HYPERLINK" in isi and ";=HYPERLINK" not in isi
    assert "javascript:" not in isi
    assert klien.get("/unduh").get_data(as_text=True).strip().lstrip("\ufeff") == "Terbit;Judul;Sumber;Topik;Ringkasan;Tautan"