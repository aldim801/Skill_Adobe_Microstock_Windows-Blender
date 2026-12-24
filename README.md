# Skill_Adobe_Microstock_Windows-Blender

Backup skill Claude Code `microstock-blender`: membuat render 3D untuk Adobe Stock dengan Blender di Windows, dari konsep sampai folder siap unggah.

> Sudah diuji dengan Blender 4.5.18 di Mac tanpa GPU. Peluncur Windows (`ms.cmd`) dan render GPU belum pernah diuji.

## Contoh hasil
Keduanya dirender saat menguji skill ini. Gambar di bawah hanya pratinjau kecil; hasil aslinya di atas 4 megapiksel.

| Adegan 3D (JPEG) | Objek 3D (PNG transparan) |
|---|---|
| <img src="contoh/adegan-3d.jpg" width="480" alt="Kursi pantai, payung, koper, dan jam weker di pulau pasir"> | <img src="contoh/objek-3d.png" width="300" alt="Headphone melingkari buku tertutup"> |

## Contoh prompt
Tulis saja dengan bahasa biasa, tidak perlu hafal perintah. Skill juga bisa dipanggil langsung dengan `/microstock-blender`.
Claude akan mengusulkan konsep dulu. Kalau kamu sudah menyebut topik atau bilang "terserah", ia langsung mengerjakan sampai folder siap unggah.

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
bikin adegan 3D meja kerja dari rumah, warnanya hangat, sisi kiri kosong buat teks
```
```text
bikin latar 3D abstrak buat presentasi perusahaan, warna biru dan krem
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

Setelah selesai, buka folder `produksi/siap-upload/<nama batch>/`. Isinya file karya, `metadata.csv` (judul dan keyword), `pratinjau.html`,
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
4. **Buat folder kerja**, misalnya `Documents\Microstock`, dan buka folder itu di Claude Code.
5. **Coba.** Mulai sesi baru, lalu ketik:
   > bikin konten microstock 3D, konsepnya terserah kamu, 1 karya dulu

## Bila ada masalah
| Gejala | Yang dilakukan |
|---|---|
| "Blender tidak ditemukan" | Beri tahu Claude lokasi `blender.exe`, atau pasang ulang di lokasi bawaan |
| Render sangat lama | Baris terakhir setiap render menyebut GPU atau CPU. Bila tertulis CPU padahal laptop punya GPU, perbarui driver-nya |
| Blender macet saat mulai render | Minta Claude memakai `MSTOCK_CPU=1`; lebih lambat tetapi stabil |
| Skill tidak terpanggil | Tutup dan buka lagi sesi Claude Code, lalu ketik `/microstock-blender` |

## Satu akun, dua laptop
Mac dan Windows memakai akun Adobe yang sama, jadi batasnya digabung: 10 karya per minggu di tiap laptop, 20 total.
Supaya cek kemiripan juga melihat karya dari laptop lain, simpan folder `produksi` di OneDrive atau Google Drive, lalu minta Claude di
kedua laptop mengarahkan `MSTOCK_DIR` ke folder itu.

Folder `produksi/` (karya, riwayat, dan data kemiripan) tidak ikut di backup ini.
`scripts/mstock.py` dan `scripts/svgkit.py` sama persis dengan milik skill `microstock-vector`; ubah keduanya bersamaan.
