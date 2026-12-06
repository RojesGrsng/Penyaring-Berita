import pandas as pd
import pytest

from berita import (TOPIK, Artikel, BeritaError, Pengambil, ambil_banyak, bersihkan, cocok, hitung, ke_csv,
                    saring, saring_topik, simpan_csv, topik_cocok, urutkan)

RSS = """<?xml version="1.0"?><rss><channel><title>Berita Uji</title>
<item><title>Ekonomi tumbuh</title><link>http://x/1</link>
<description>&lt;p&gt;Angka &lt;b&gt;naik&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Sat, 05 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Pemilu daerah</title><link>http://x/2</link><description>Ekonomi lokal ikut dibahas</description></item>
<item><title>Tanpa tautan</title></item>
</channel></rss>"""


def test_parse_dan_bersihkan():
    daftar = Pengambil.parse(RSS)
    assert [a.judul for a in daftar] == ["Ekonomi tumbuh", "Pemilu daerah"]
    assert daftar[0].ringkasan == "Angka naik" and daftar[0].sumber == "Berita Uji"
    assert daftar[0].terbit == "2026-12-05 10:00" and daftar[1].terbit == ""
    assert bersihkan(None) == ""


def test_feed_rusak():
    with pytest.raises(BeritaError):
        Pengambil.parse("bukan xml")
    with pytest.raises(BeritaError):
        Pengambil.parse("<rss><channel></channel></rss>")


def test_saring_dan_hitung():
    daftar = Pengambil.parse(RSS)
    assert len(saring(daftar, ["EKONOMI"])) == 2
    assert len(saring(daftar, ["pemilu"])) == 1
    assert len(saring(daftar, [])) == 2
    assert hitung(daftar, ["ekonomi", "pemilu"]) == {"ekonomi": 2, "pemilu": 1}
    assert [a.judul for a in saring(daftar, ["ekonomi"], ["pemilu"])] == ["Ekonomi tumbuh"]
    assert cocok(daftar[1], ["pemilu", "ekonomi", "olahraga"]) == ["pemilu", "ekonomi"]


def test_urut_dan_banyak_feed():
    daftar = Pengambil.parse(RSS)
    assert urutkan(daftar)[0].judul == "Ekonomi tumbuh"

    class Palsu:
        def ambil(self, url):
            if url == "rusak":
                raise BeritaError("gagal")
            return daftar

    hasil, galat = ambil_banyak(["a", "rusak", "b"], Palsu())
    assert len(hasil) == 2 and galat == ["gagal"]


def test_topik():
    daftar = Pengambil.parse(RSS)
    assert [a.judul for a in saring_topik(daftar, ["Ekonomi"], ["Politik"])] == ["Ekonomi tumbuh"]
    assert sorted(topik_cocok(daftar[1], TOPIK)) == ["Ekonomi", "Politik"]
    assert len(saring_topik(daftar)) == 2
    assert topik_cocok(Artikel("Warning issued", "x", "", "", ""), ["Dunia"]) == []  # "war" bukan "warning"
    assert topik_cocok(Artikel("War in the region", "x", "", "", ""), ["Dunia"]) == ["Dunia"]


def test_format_csv():
    daftar = Pengambil.parse(RSS) + [Artikel("=1+1", "http://x/3", "a;b", "", "S")]
    teks = ke_csv(daftar, ["Ekonomi"])
    assert teks.split("\r\n")[0] == "Terbit;Judul;Sumber;Topik;Ringkasan;Tautan"
    assert "'=1+1" in teks and '"a;b"' in teks  # rumus dinetralkan, titik koma di isi diberi kutip
    assert "2026-12-05 10:00;Ekonomi tumbuh;Berita Uji;Ekonomi;Angka naik;http://x/1" in teks


def test_simpan_gabung_tanpa_duplikat(tmp_path):
    daftar = Pengambil.parse(RSS)
    file = tmp_path / "b.csv"
    simpan_csv(daftar, file)
    simpan_csv(daftar, file)
    assert file.read_bytes().startswith(b"\xef\xbb\xbf")
    assert len(pd.read_csv(file, sep=";", encoding="utf-8-sig")) == 2


def test_file_lama_beda_format(tmp_path):
    file = tmp_path / "lama.csv"
    file.write_text("a,b\n1,2\n")
    with pytest.raises(BeritaError):
        simpan_csv(Pengambil.parse(RSS), file)