# Skill_Adobe_Microstock_Windows-Blender

Backup skill Claude Code `microstock-blender`: membuat gambar 3D untuk Adobe Stock dengan Blender di Windows, dari konsep sampai folder siap unggah.

**Hasilnya selalu gambar diam (JPEG atau PNG). Skill ini tidak membuat video atau animasi, jadi tidak ada file MOV atau MP4.**

| Jenis | Isinya | Format |
|---|---|---|
| Gambar 3D | Beberapa benda ditata dalam satu gambar, lengkap dengan latarnya | JPEG |
| Gambar latar 3D | Latar untuk ditempeli teks atau produk | JPEG |
| Objek 3D | Satu benda tanpa latar | PNG transparan |

> Sudah diuji dari brief sampai paket dengan Blender 4.5.18 di Mac tanpa GPU. Di Windows 10 dengan Blender 5.3.0, pemasangan, `ms.cmd`, dan render draf dengan GPU sudah jalan. Perbaikan terbaru untuk GPU yang kehabisan waktu dan cek benda yang saling menembus belum diuji di Blender asli. Unggah ke Adobe belum pernah diuji.

## Contoh hasil
Keduanya dirender saat menguji skill ini. Gambar di bawah hanya pratinjau kecil; hasil aslinya di atas 4 megapiksel.

| Gambar 3D (JPEG) | Objek 3D (PNG transparan) |
|---|---|
| <img src="contoh/adegan-3d.jpg" width="480" alt="Kursi pantai, payung, koper, dan jam weker di pulau pasir"> | <img src="contoh/objek-3d.png" width="300" alt="Headphone melingkari buku tertutup"> |

Setiap render juga menghasilkan lembar banyak sudut seperti ini, supaya bagian yang melayang atau saling menembus ketahuan sebelum render final:

<img src="contoh/lembar-sudut.png" width="640" alt="Headphone dan buku dilihat dari depan, samping, belakang, atas, dan dalam ukuran kecil">

## Yang dijaga skill ini
- **Tidak mengulang karya lama.** Tema, siluet, warna utama, dan komposisi dibandingkan dengan semua karya sebelumnya. Minimal 3 dari 4 harus berbeda, dicek sebelum menggambar.
- **Salinan yang diedit tertangkap.** Gambar yang digeser, dipotong, diputar, dibalik, atau diganti warna tetap dikenali. Setiap cek juga membuat gambar perbandingan dengan karya lama yang paling dekat.
- **Kamu yang memutuskan.** Claude menunjukkan drafnya dan menunggu jawabanmu. Karya tidak bisa dikemas sebelum kamu setuju.
- **Bentuknya diaudit.** Siluet, detail yang berfungsi, dan sambungan diperiksa dari lima arah, minimal dua putaran kritik.
- **Benda melayang atau saling menembus ditolak.** Jarak antar permukaan benda diukur di setiap render.
- **Akun tidak dikejar volume.** Maksimal 10 karya per 7 hari di tiap laptop. Akun baru hanya boleh punya 5 karya yang menunggu kabar Adobe, dan produksi berhenti setelah 3 penolakan berturut-turut.
- **Kesalahan jadi aturan.** Setiap kesalahan yang bisa terulang dicatat dan ditampilkan lagi di awal sesi berikutnya.

## Mode uji dan mode produksi
Ruang kerja baru selalu mulai di **mode uji**: karya diperiksa seperti biasa, tetapi tidak memakai kuota dan paketnya ditandai jangan diunggah.
Kalau sudah siap mengunggah sungguhan:
```text
ganti ke mode produksi
```

## Contoh prompt
Tulis saja dengan bahasa biasa, tidak perlu hafal perintah. Skill juga bisa dipanggil langsung dengan `/microstock-blender`.
Claude akan mengusulkan konsep dulu. Kalau kamu sudah menyebut topik atau bilang "terserah", ia langsung menggambar, lalu menunjukkan drafnya dan menunggu jawabanmu.

**Mulai dari nol**
```text
bikin konten microstock 3D, konsepnya terserah kamu, 1 karya dulu
```
```text
kasih ide konsep 3D yang jendela unggahnya lagi terbuka sekarang
```

**Minta jenis tertentu**
```text
bikin objek 3D transparan: celengan dengan tanaman tumbuh di atasnya, buat tema investasi
```
```text
bikin gambar 3D meja kerja dari rumah, warnanya hangat, sisi kiri kosong buat teks
```
```text
bikin gambar latar 3D abstrak buat presentasi perusahaan, warna biru dan krem
```

**Tes laptop dan catat pelajaran**
```text
tes laptop ini untuk skill microstock-blender
```
```text
catat pelajaran: roda koper jangan sampai tenggelam di lantai
```

**Mencatat kabar dari Adobe** (dipakai untuk memilih konsep berikutnya)
```text
batch kemarin sudah aku upload
```
```text
retirement_beach_3d diterima, audiobook_object_3d ditolak alasannya quality issues
```
```text
retirement_beach_3d laku 2 kali
```
```text
audiobook_object_3d ditolak karena kualitas, tolong siapkan revisinya
```

Setelah selesai, buka folder `produksi/siap-upload/<nama batch>/`. Isinya folder `jpg/` dan `png/` (gambar dan CSV-nya, dipisah per format), `pratinjau.html`,
dan `CARA-UPLOAD.md`. Unggah dan klik Submit tetap kamu lakukan sendiri, dan jangan lupa centang **Created using generative AI tools**.

## Cara pasang
Sekali saja, sekitar 10 menit.

1. **Pasang Blender 4.5 LTS.** Buka https://download.blender.org/release/Blender4.5/ (situs resmi), unduh
   `blender-4.5.18-windows-x64.msi` (sekitar 360 MB) atau nomor 4.5 yang lebih baru, lalu pasang di lokasi bawaannya.
   Python, Node, dan lainnya tidak perlu dipasang.
2. **Pastikan Claude Code ada di laptop itu** (aplikasi desktop Claude, tab Code).
3. **Salin skill-nya.** Unduh repo ini (**Code > Download ZIP**), klik kanan, *Extract All*, lalu pindahkan folder
   `microstock-blender` di dalamnya ke:
   ```
   C:\Users\NAMA_KAMU\.claude\skills\
   ```
   Bila folder `skills` belum ada, buat sendiri. Hasil akhirnya harus seperti ini:
   ```
   C:\Users\NAMA_KAMU\.claude\skills\microstock-blender\SKILL.md
   ```
4. **Buat folder kerja** `Documents\Microstock Windows`, lalu buka folder itu di Claude Code. Di Mac namanya `Microstock Mac`, supaya
   perintah tidak salah kirim saat sesinya dikendalikan dari jauh.
5. **Tes laptopnya.** Mulai sesi baru di folder itu, lalu ketik:
   > tes laptop ini untuk skill microstock-blender, lalu siapkan ruang kerjanya di folder ini

   Claude memeriksa versi Blender dan kartu grafis, membuat satu render kecil, lalu mendaftarkan folder ini sebagai satu-satunya ruang
   kerja di laptop. Hasilnya harus "SIAP dipakai". Ruang kerja baru selalu mulai di **mode uji**, jadi karyanya tidak dihitung.
6. **Coba.** Masih di sesi yang sama, ketik:
   > bikin konten microstock 3D, konsepnya terserah kamu, 1 karya dulu

   Claude akan menunjukkan drafnya dan menunggu jawabanmu sebelum render ukuran penuh.
7. **Kalau skill-nya sudah siap dipakai sungguhan**, ketik:
   > ganti ke mode produksi

## Bila ada masalah
| Gejala | Yang dilakukan |
|---|---|
| "Blender tidak ditemukan" | Beri tahu Claude lokasi `blender.exe`, atau pasang ulang di lokasi bawaan |
| Tes tertulis GAGAL | Kirim barisnya ke Claude; pesannya menyebut apa yang harus diperbaiki |
| Render sangat lama | Baris terakhir setiap render menyebut GPU atau CPU. Bila tertulis CPU padahal laptop punya GPU, perbarui driver-nya |
| Muncul "Render GPU gagal" | Wajar di kartu grafis lama bila gambarnya berat. Karya itu otomatis diulang dengan CPU, jadi tunggu saja |
| Blender macet saat mulai render | Minta Claude memakai `MSTOCK_CPU=1`; lebih lambat tetapi stabil |
| Skill tidak terpanggil | Tutup dan buka lagi sesi Claude Code, lalu ketik `/microstock-blender` |

## Satu akun, dua laptop
Mac dan Windows memakai akun Adobe yang sama, jadi batasnya digabung: 10 karya per 7 hari di tiap laptop, 20 total.
Supaya kedua laptop saling tahu karyanya dan punya cadangan, pakai satu folder OneDrive atau Google Drive yang tersinkron di keduanya.
Di masing-masing laptop, ketik:
```text
hubungkan riwayat microstock ke folder <lokasi folder tersinkron>
```

Folder `produksi/` (karya, riwayat, dan data kemiripan) tidak ikut di backup ini.
`scripts/mstock.py`, `scripts/kembar.py`, dan `scripts/svgkit.py` sama persis dengan milik skill `microstock-vector`; ubah keduanya bersamaan.

## Sumber
Gagasan lembar banyak sudut, audit bentuk, dan aturan "beda di beberapa ciri" diadaptasi dari
[blender-puffy-icons-skill](https://github.com/bagaspng/blender-puffy-icons-skill) (MIT, © Bagas Pangestu). Kodenya ditulis sendiri.
