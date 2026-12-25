---
name: microstock-blender
description: Buat karya microstock Adobe Stock berupa gambar 3D diam (JPEG dan PNG) dengan Blender dari nol sampai siap unggah di laptop Windows - cari konsep dan niche, tulis brief, susun benda 3D lewat skrip, render, kritik visual, validasi aturan Adobe, cek kemiripan, judul dan keyword, CSV, folder siap upload. Pakai skill ini setiap kali pengguna menyebut microstock, Adobe Stock, contributor, "bikin konten stock", jual gambar 3D, render Blender untuk dijual, ilustrasi 3D, ikon atau objek 3D transparan, keyword atau CSV Adobe, atau mencatat karya yang diterima, ditolak, atau terjual, walaupun mereka tidak menyebut kata "skill". Tidak membuat video, animasi, atau MOV. Untuk vektor SVG tanpa Blender di Mac, pakai microstock-vector.
---

# Microstock Blender

Hasil akhirnya satu folder berisi JPEG dan PNG yang dipisah per format, CSV metadata untuk tiap format, dan petunjuk klik, siap diunggah pengguna ke Adobe Stock.
Semua hasilnya gambar diam. Bila pengguna meminta video, animasi, atau MOV, katakan skill ini tidak membuatnya.
Kepada pengguna, sebut jenisnya "gambar 3D", "gambar latar 3D", atau "objek 3D transparan". Hindari kata "adegan" karena mudah disangka video;
`adegan3d` hanya nama kode di brief.

Yang dibutuhkan hanya Blender 4.2 ke atas (disarankan 4.5 LTS). Python tidak perlu dipasang karena semua skrip memakai Python milik Blender.

Dua hal menentukan nasib akun, dan seluruh alur ini dibangun untuk keduanya:
- **Akun diblokir terutama karena volume dan karya yang mirip.** Karena itu ada kuota, batas variasi, dan cek kemiripan. Jangan mengakalinya dengan mengubah `config.json` tanpa persetujuan pengguna.
- **Lolos cek otomatis tidak berarti layak dijual.** Karena itu kritik visual tidak bisa dilewati.

Bicara dengan pengguna dalam bahasa mereka. Judul dan keyword selalu bahasa Inggris.

## Persiapan
`MS` = `${CLAUDE_SKILL_DIR}/scripts/ms.cmd`. File ini mencari Blender lalu menjalankan mesin skill. Dari Git Bash panggil
`"$MS" status`; dari PowerShell `& "$MS" status`. Setelah `mulai`, perintah bisa dijalankan dari folder mana pun:

```bash
"$MS" tes         # hanya pertama kali di komputer ini
"$MS" mulai       # hanya pertama kali, dijalankan dari folder kerja pengguna
"$MS" status      # awal setiap sesi: mode, kuota, antrean, pengingat, pelajaran
"$MS" kalender    # acara yang jendela unggahnya terbuka
```
Satu komputer hanya punya satu ruang kerja, dan letaknya diingat. Perintah selalu memakai ruang kerja itu dari folder mana pun; `status`
menampilkan lokasinya. Bila perintah bilang ruang kerja tidak ditemukan, cari foldernya bersama pengguna. Membuat yang baru berarti
kehilangan riwayat, kuota, dan cek kemiripan.

**Mode uji dan produksi.** Ruang kerja baru selalu mulai di mode uji: karya diperiksa seperti biasa, tetapi tidak memakai kuota, tidak
masuk antrean, dan tidak untuk diunggah. Jalankan `mode produksi` hanya bila pengguna bilang siap mengunggah sungguhan.

Bila ada kendala:
- "Blender tidak ditemukan": tanyakan lokasi `blender.exe` lalu isi variabel `BLENDER_EXE`. Jangan mengunduh Blender tanpa izin pengguna.
- Di Mac atau Linux pakai `scripts/ms.sh` dengan cara yang sama.

Baca `references/aturan-adobe.md` dan `references/gaya-3d.md` sebelum membangun adegan. Baca `references/niche.md` saat memilih konsep.
Bila `status` menampilkan REM, bahas alasan penolakannya dengan pengguna dulu; menambah karya saat banyak ditolak memperbesar risiko akun.
Bila ada baris Ingatkan, sampaikan ke pengguna sebelum mengusulkan karya baru.

## Alur

### 1. Konsep
Usulkan 4-6 konsep dari `niche.md`, `kalender`, dan riwayat `portfolio.csv`. Pilih yang kuat sebagai 3D: benda, still life, simbol,
ruangan kecil. Untuk masing-masing: pembeli, pemakaian, jenis (`adegan3d latar3d objek3d`), dan 2-3 frasa untuk dicek pengguna
di stock.adobe.com. Beri rekomendasi.

Jangan mengulang tema yang tertulis di `Tema terpakai` pada `status`. Bila pengguna sudah menyebut topik atau berkata "terserah", pilih
sendiri dan langsung lanjut sampai draf. Pengguna memutuskan dua kali: konsepnya di sini, dan drafnya di langkah 5.

### 2. Brief
Tulis `produksi/batch/<tanggal>-<nama>/brief.json`:

```json
{"karya": [{
  "id": "retirement_beach_3d",
  "konsep": "retirement party",
  "jenis": "adegan3d",
  "pembeli": "HR, perencana keuangan, toko kartu ucapan",
  "pemakaian": "undangan pensiun, artikel dana pensiun",
  "subjek": "kursi pantai, koper, jam weker, topi jerami",
  "siluet": "kursi lipat miring di bawah payung lebar",
  "warna_utama": "#E8674F",
  "komposisi": "still life tiga perempat dari kanan, ruang teks di kiri",
  "detail": ["rusuk dan roda koper", "lengkung kain kursi", "lonceng jam weker"],
  "judul": "Beach chair with suitcase and clock for retirement concept",
  "keyword": ["retirement", "beach chair", "..."],
  "kategori": 12,
  "orang_atau_properti_fiktif": false
}]}
```

Empat ciri dipakai untuk memperkirakan apakah karya ini cukup baru: tema (`konsep` dan `subjek`), `siluet`, `warna_utama`, dan `komposisi`.
Karya baru harus berbeda di **minimal 3 dari 4** ciri dari semua karya lama dan karya lain di batch ini. `cek-brief` membandingkannya
sebelum ada yang digambar, jadi isi dengan jujur dan spesifik: `siluet` adalah garis luar benda utama ("persegi tegak dengan busur di
atasnya"), `warna_utama` adalah warna benda utama (untuk `latar3d`, warna yang paling luas). `detail` berisi 2-5 bagian nyata yang membuat benda itu berfungsi;
wajib untuk `adegan3d` dan `objek3d`.

`id` menjadi nama file (maks. 26 karakter). Tulis judul dan 20-40 keyword sekarang, lalu cocokkan lagi setelah gambarnya jadi.
Sertakan "3d render" atau "3d illustration" sebagai keyword. Isi `orang_atau_properti_fiktif` dengan `true` bila ada bangunan,
ruangan, atau orang fiktif yang tampak nyata. Setiap karya beda subjek dan komposisi, bukan hanya warna atau sudut kamera.

```bash
"$MS" cek-brief <batch>
```
Perbaiki sampai tidak ada GAGAL.

### 3. Susun gambar 3D
Tulis satu skrip per karya di `batch/<batch>/gambar/<id>.py`. Kerangkanya ada di `gaya-3d.md`; skrip diawali
`from blkit import *` dan diakhiri `a.simpan()`. Jangan memakai model, HDRI, atau tekstur unduhan, termasuk yang CC0: Adobe
menolak konten buatan orang lain walaupun gratis.

```bash
"$MS" gambar <batch> <id>            # draf 1000-1500 px untuk dikritik
```
Baca daftar benda yang dicetak. Kamu tidak bisa melihat adegan 3D secara langsung, jadi daftar itu cara tercepat menemukan benda
yang melayang, tenggelam, saling menembus, atau salah ukuran.

### 4. Kritik, minimal dua putaran
Buka semua PNG di `pratinjau/` yang disebut perintah tadi dengan alat baca gambar, mulai dari `_sudut.png` yang memperlihatkan adegan dari
lima arah. Jawab audit bentuk di `gaya-3d.md`, lalu nilai dengan tabelnya. Nilai seperti
pembeli yang sedang membandingkan dengan 20 gambar lain. Lalu catat dengan jujur:

```bash
"$MS" ulas <batch> <id> --nilai fokus=4,bentuk=3,bahan=4,cahaya=3,komposisi=4,kerapian=4,guna=4 --catatan "koper terlalu kecil; bayangan terlalu keras"
```
Perbaiki skripnya, jalankan `gambar` lagi, nilai lagi. Karya lolos bila sudah dua putaran, semua nilai minimal 4, dan file tidak berubah
setelah penilaian terakhir. Putaran hanya bertambah bila gambarnya berubah. Bila putaran keempat masih di bawah 4, ganti komposisinya
atau buang karyanya.

Baris `<<` tentang benda melayang, terpisah, tenggelam, atau menembus ikut diperiksa saat `cek` dan menggagalkan karya. Perbaiki posisinya. Bila memang
disengaja, misalnya tiang yang ditancapkan ke pasir, jelaskan di brief: `"disengaja": {"umbrella | sand": "tiang ditancapkan ke pasir"}`.

### 5. Tunjukkan draf, lalu berhenti
Kamu yang menggambar dan kamu juga yang menilai, jadi nilaimu cenderung murah hati. Mata pengguna adalah pemeriksaan terakhir yang jujur.
Tunjukkan pratinjau setiap karya beserta `_sudut.png`-nya, sebelum render `--final`. Bila ada alat untuk mengirim file, kirim PNG-nya, karena pengguna bisa sedang memantau
dari perangkat lain. Sebut terus terang bagian yang masih kamu ragukan, tanyakan mana yang dipakai, dan tunggu jawabannya. Lalu catat:

```bash
"$MS" setuju <batch> <id> <id> --kata "oke, yang pintu dipakai"
```
`--kata` berisi jawaban pengguna apa adanya. Jangan mencatat persetujuan yang tidak pernah diberikan; bila di awal pengguna sudah meminta
langsung jadi tanpa ditanya, tulis permintaan itu. Bila skrip gambarnya berubah sesudah disetujui, tunjukkan lagi. Langkah ini berhenti
diwajibkan setelah 10 keputusan Adobe dengan minimal 70% diterima.

Setelah disetujui, render ukuran penuh:
```bash
"$MS" gambar <batch> <id> --final    # jalankan di latar belakang, bisa beberapa menit
```
Lihat hasil final dan nilai sekali lagi, karena penilaian terikat pada isi file. Bintik, tepi kasar, dan detail kecil baru terlihat
di ukuran penuh.

### 6. Metadata
Bandingkan judul dan keyword di brief dengan gambar jadi. Hapus yang tidak terlihat. Pastikan tiap karya punya judul dan
susunan keyword sendiri.

### 7. Cek dan paket
```bash
"$MS" cek <batch>
"$MS" paket <batch>
```
GAGAL harus diperbaiki di gambarnya, bukan di aturannya. PERIKSA berarti lihat sendiri lalu putuskan. TUNGGU berarti pengguna belum
menyetujui drafnya. Setiap `cek` juga membuat `_banding.png`: karya ini di sebelah karya lama yang paling dekat. Buka gambarnya, karena
mesin tidak mengerti makna dan bisa melewatkan ide yang sama yang digambar dengan cara lain. Hanya karya yang lolos yang
masuk paket dan memakai kuota.

### 8. Serahkan
Tampilkan pratinjau karya ke pengguna dan sebutkan folder `produksi/siap-upload/<batch>/` berisi:
- `jpg/`: gambar 3D dan gambar latar, beserta `metadata_jpg.csv`
- `png/`: objek transparan, beserta `metadata_png.csv`
- `CARA-UPLOAD.md`: langkah klik, termasuk centang **Created using generative AI tools**
- `pratinjau.html`: lembar untuk dilihat sebelum submit

Folder format hanya muncul bila ada isinya. CSV dipisah supaya setiap baris punya file di folder yang sama.

Pengguna sendiri yang login, mengunggah, dan menekan Submit. Jangan membuka atau membaca halaman Adobe secara otomatis;
ketentuannya melarang scraping dan akunlah taruhannya. Jangan menjanjikan karya pasti diterima atau laku.

### 9. Catat hasil
```bash
"$MS" catat diunggah <batch>
"$MS" catat diterima <id> <id>
"$MS" catat ditolak <id> --alasan "quality issues"
"$MS" catat terjual <id> --jumlah 3
```
Batch berikutnya mengikuti data ini.

- **Antrean.** Akun baru hanya boleh punya 5 karya yang menunggu kabar. Batasnya naik jadi 10 lalu 20 bila minimal 70% diterima.
- **Rem.** Produksi berhenti bila 3 karya berturut-turut ditolak, atau lebih dari separuh dari minimal 6 keputusan terakhir. Bahas penyebabnya
  dengan pengguna, sepakati perubahannya, lalu `lanjut "apa yang diubah"`. Rem menyala lagi sendiri bila penolakan baru menumpuk.
- **Revisi.** Karya yang ditolak karena kualitas boleh dikirim ulang sekali, setelah penyebabnya diperbaiki dan dengan nama file baru:
  `revisi <id_lama> <id_baru>` menyiapkan batch-nya. Penolakan karena mirip atau IP tidak bisa direvisi; buat konsep baru.

### 10. Catat pelajaran
Setelah kritik memperbaiki sebuah kesalahan, pengguna mengoreksi, atau Adobe menolak karya, tulis penyebabnya sebagai aturan yang bisa langsung dikerjakan:
```bash
"$MS" pelajaran "bantalan bando harus berhenti di atas buku" --kriteria bentuk --dari <id>
```
Tulis hanya yang bisa terulang di karya lain. `status` menampilkan semuanya di awal sesi berikutnya. Bila sebuah pelajaran terulang,
catatan saja tidak cukup: ubah cara menggambarnya, atau usulkan ke pengguna untuk memasukkannya ke panduan skill ini.

## Render
- GPU NVIDIA, AMD, dan Intel dideteksi sendiri. Tanpa GPU, final diturunkan ke sekitar 4,5 MP (tetap di atas batas 4 MP).
- Patokan tanpa GPU (Intel i5 empat inti): draf 0,5-1,5 menit, final sekitar 5-10 menit per karya. Dengan GPU jauh lebih cepat.
- Baris terakhir setiap `gambar` menyebut perangkat dan lamanya. Pakai angka itu untuk memperkirakan sisa batch.
- GPU laptop lama (contoh: GeForce 920MX) bisa kehabisan waktu di gambar yang berat: banyak benda, kaca, atau bahan tembus cahaya.
  Karya itu otomatis diulang dengan CPU di Blender yang baru, dan finalnya langsung memakai CPU. Ini bukan kesalahan skrip gambarnya.
  Patokan laptop itu: draf GPU sekitar 2 menit, draf berat di CPU sekitar 3,5 menit.
- Isi variabel `MSTOCK_CPU=1` bila Blender berhenti tanpa pesan atau driver GPU bermasalah.
- File `.blend` tersimpan di `gambar/` setiap kali final, supaya pengguna bisa membukanya di Blender sebagai file sumber.

## Ruang kerja
```
produksi/
├── config.json         mode, kuota (10 per 7 hari per laptop), dan ambang
├── portfolio.csv       riwayat semua karya
├── sidik.json          jejak gambar dan skrip untuk cek kemiripan
├── pelajaran.json      aturan dari kesalahan sebelumnya
├── rem.json            kapan rem dilepas dan apa yang diubah
├── cadangan/           riwayat dan zip skrip, dibuat otomatis (5 hari terakhir)
├── batch/<batch>/      brief.json, gambar/, karya/, pratinjau/, ulasan.json, setuju.json
└── siap-upload/<batch>/   jpg/ dan png/ (gambar + metadata_<format>.csv), CARA-UPLOAD.md, pratinjau.html
```

### Dua laptop, satu akun Adobe
Tanpa dihubungkan, laptop ini tidak tahu karya di laptop lain dan bisa membuat tema yang sama. Pilih salah satu, tanyakan ke pengguna:
- **Folder tersinkron** (OneDrive atau Google Drive di kedua laptop): `bersama "<folder>"`, dijalankan di masing-masing laptop. Tiap laptop
  menulis `riwayat-<laptop>.json` dan cadangannya sendiri di sana, dan membaca milik laptop lain.
- **Manual**: salin `cadangan/riwayat-<laptop>.json` dari laptop lain, lalu `gabung <file>`. Ulangi setelah ada karya baru.

Setelah terhubung, cek kemiripan, antrean, dan rem menghitung karya dari kedua laptop. Kuota tetap 10 per laptop. Cadangan di komputer yang
sama tidak menolong bila laptopnya rusak, jadi sarankan folder tersinkron.
