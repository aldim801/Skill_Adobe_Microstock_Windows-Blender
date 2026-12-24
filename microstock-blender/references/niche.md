# Memilih konsep yang berpeluang laku

## Prinsip
Pembeli mencari gambar untuk menyelesaikan tugas: poster acara sekolah, slide HR, artikel kesehatan, banner promo.
Mulai dari tugas itu, bukan dari "gambar yang bagus". Konsep layak bila kamu bisa menyebut siapa pembelinya, dipakai
di mana, dan kenapa gambar yang sudah ada kurang memuaskan.

Skor tiap calon 0-2 lalu ambil yang tertinggi:
1. **Pembeli jelas**: profesi dan pemakaiannya bisa disebut.
2. **Pasokan kecil**: jumlah hasil pencarian jauh di bawah 3,3 juta (median 1.000 keyword).
3. **Bisa digambar kuat**: benda, tempat, simbol, atau susunan; bukan wajah, tangan, atau hewan detail.
4. **Waktu**: umum sepanjang tahun, atau jendela unggah acaranya sedang terbuka (`kalender`).
5. **Berbeda**: belum ada yang serupa di `portfolio.csv`, dan bukan benda polos terisolasi, podium kosong, atau kartu
   kosong. Kontributor melaporkan jenis itu sering ditolak karena terlalu umum.

## Keyword berpasokan kecil, karya AI terbukti tampil
Synthetic Stock Index, 11-12 Desember 2026. Kolom terakhir = porsi karya berlabel AI di 100 hasil teratas.

| Keyword | Hasil | AI top 100 | Arah visual yang cocok tanpa tokoh detail |
|---|---|---|---|
| parent teacher meeting | 4.309 | 71% | meja kelas, dua kursi, map rapor, balon percakapan |
| retirement party | 47.446 | 44% | kursi pantai dengan dasi, jam, kue, koper |
| housewarming | 61.972 | 53% | kunci, kardus, tanaman, pintu rumah, roti dan garam |
| audiobook | 81.552 | 40% | headphone dan buku |
| teacher appreciation | 89.414 | 54% | pensil, apel, bunga dalam gelas, papan tulis kecil |
| gender reveal | 90.802 | 46% | kotak balon, kue, konfeti dua warna |
| dormitory | 106.193 | 43% | kamar isometrik |
| aging well | 116.685 | 77% | sepatu jalan, buah, sayur, kebun, kalender kesehatan |
| charcuterie board | 161.887 | 40% | papan hidangan dari atas |
| wedding planning | 168.072 | 47% | papan jepit, cincin, contoh warna, amplop |
| contactless payment | 182.026 | 52% | terminal pembayaran, kartu polos, ponsel umum |
| graduation party | 222.851 | 43% | toga, gulungan, balon, kue |
| cyber monday | 234.557 | 62% | keranjang, kotak, layar umum |
| travel insurance | 242.238 | 43% | koper, perisai, payung, pesawat umum |
| voice assistant | 259.853 | 48% | pengeras suara umum, gelombang suara |
| office party | 277.629 | 55% | meja kantor berhias |
| special education | 294.650 | 62% | alat sensorik, puzzle umum, kartu gambar |
| healthy aging | 371.937 | 58% | sama seperti aging well |

Pasokan kecil tidak sama dengan permintaan besar, dan angka ini makin usang tiap bulan. Karena itu ada langkah cek manual.

## Cek manual oleh pengguna (jangan diotomatisasi)
Beri 2-3 frasa pencarian per konsep, lalu minta pengguna membuka stock.adobe.com di browser mereka sendiri:
1. Catat jumlah hasil.
2. Urutkan berdasarkan **Downloads**, lihat dua baris teratas: untuk keperluan apa gambar itu?
3. Apa yang belum ada di sana?

Tujuannya mengukur persaingan. Jangan meniru judul, keyword, atau susunan karya orang lain; Adobe melarangnya.
Bila pengguna tidak mau mengecek, tetap lanjut dan sebut bahwa permintaannya belum diperiksa.

## Komposisi batch
- 3-6 karya per batch sudah cukup. Setiap karya harus beda subjek **dan** beda komposisi.
- Campur: sekitar dua pertiga topik sepanjang tahun, sepertiga musiman.
- Bila ada data di `portfolio.csv`, tambah ke arah yang diterima dan terjual, dan tinggalkan yang ditolak.
