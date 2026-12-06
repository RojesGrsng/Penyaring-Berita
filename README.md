# Penyaring Berita

Alat kecil untuk mengunduh berita dari feed RSS, menyaringnya berdasarkan topik, lalu menyimpannya ke CSV. Tersedia dalam dua bentuk: **antarmuka web** (Flask) dan **baris perintah** (CLI).

## Fitur

- Mengunduh satu atau beberapa feed RSS sekaligus. Feed yang gagal dicatat sebagai peringatan, feed lain tetap diproses.
- Menyaring berdasarkan **topik** (Ekonomi, Politik, Teknologi, Kesehatan, Olahraga, Lingkungan, Hukum, Pendidikan, Hiburan, Dunia), baik untuk ditampilkan maupun dikecualikan. Setiap topik mengenali kata kunci bahasa Indonesia dan Inggris, dan kata dicocokkan utuh (misalnya "war" tidak cocok dengan "warning").
- Menghapus artikel ganda berdasarkan tautan dan mengurutkan dari yang terbaru.
- Mengekspor ke CSV yang nyaman dibuka di Excel Indonesia: pemisah titik koma, UTF-8 dengan BOM, baris CRLF.
- Pengaman: sel CSV yang diawali `=`, `+`, `-`, `@` diberi tanda petik agar tidak dibaca sebagai rumus, dan tautan non-web (misalnya `javascript:`) tidak dipakai.
- Versi web menyimpan hasil unduhan selama 5 menit agar server berita tidak dibanjiri permintaan.

## Instalasi

Membutuhkan Python 3.12 atau lebih baru.

```bash
pip install -r requirements.txt
```

## Penggunaan web

```bash
python app.py
```

Buka http://127.0.0.1:5000, pilih sumber dan topik, lalu klik **Cari**. Tombol unduh menyimpan hasil yang sedang tampil sebagai `berita-TAHUN-BULAN-TANGGAL.csv`.

Sumber bawaan: BBC Indonesia, BBC Dunia, BBC Bisnis, BBC Teknologi, atau semuanya sekaligus.

## Penggunaan CLI

```bash
# BBC Indonesia, semua artikel
python berita.py

# Semua feed bawaan, hanya topik Ekonomi dan Teknologi, tanpa Politik
python berita.py --semua --topik Ekonomi --topik Teknologi --kecuali Politik

# Feed sendiri, simpan ke file lain
python berita.py --url https://contoh.com/rss.xml --keluar hasil.csv
```

| Opsi | Keterangan |
| --- | --- |
| `--url` | Alamat feed RSS, boleh diulang. Bawaan: BBC Indonesia. |
| `--semua` | Pakai semua feed bawaan. |
| `--topik` | Topik yang dicari, boleh diulang. Kosong berarti semua topik. |
| `--kecuali` | Topik yang dikecualikan, boleh diulang. |
| `--keluar` | Nama file CSV. Bawaan: `berita.csv`. |

Jika file keluaran sudah ada, artikel baru digabung dengan isi lama tanpa duplikat (berdasarkan kolom Tautan). Kalau format file lama berbeda, program berhenti dengan pesan galat; hapus file itu atau pakai nama lain.

## Format CSV

Kolom: `Terbit;Judul;Sumber;Topik;Ringkasan;Tautan`

## Tes

```bash
pytest
```

Tes dibagi dua: `test_berita.py` untuk logika (parsing, penyaringan, CSV) dan `test_web.py` untuk rute Flask. Keduanya memakai data palsu, jadi tidak memerlukan koneksi internet.

## Struktur proyek

```
app.py              # aplikasi web Flask dan cache unduhan
berita.py           # pengunduh RSS, penyaring topik, penulis CSV, CLI
templates/
  index.html        # tampilan web
test_berita.py      # tes logika
test_web.py         # tes web
requirements.txt
```
