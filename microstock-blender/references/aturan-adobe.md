# Aturan Adobe Stock yang dipakai skill ini

Dicek terakhir: 24 Desember 2026, dari helpx.adobe.com/stock/contributor. Bila tanggal ini sudah lewat 3 bulan,
minta pengguna membuka halaman di bagian "Sumber" dan membandingkan angkanya sebelum batch besar.

## Teknis: vektor
| Hal | Batas |
|---|---|
| Format | SVG, satu artboard, titik awal (0,0) |
| Artboard | 15-65 MP; adegan/set maks. 4800 px; desain digital besar maks. 7200 px |
| Icon sheet | latar transparan, 1000-4000 px, tiap ikon terpisah, tanpa judul atau teks |
| Berkas | maks. 45 MB, RGB |
| Isi | semua path ber-fill tertutup; garis dan teks sudah jadi bentuk; tanpa gambar raster, filter, layer kosong/tersembunyi, atau bentuk di luar artboard; layer bernama |
| Pola | harus menyambung tanpa terlihat sambungannya |

## Teknis: gambar render (JPEG dan PNG)
| Hal | Batas |
|---|---|
| JPEG | sRGB, 4-100 MP, maks. 45 MB, kualitas tinggi, tanpa upscale, bingkai, watermark, atau tanggal |
| PNG transparan | sRGB, 4-100 MP, maks. 45 MB, transparan sungguhan, dipotong rapat, bayangan minim |
| Dobel | karya yang sama jangan dikirim sebagai PNG dan JPEG sekaligus |
| Jenis | AI yang tampak seperti foto kamera = Photos; selain itu = Illustrations |

## Metadata
- Judul 5-70 karakter, bahasa Inggris, tanpa koma atau simbol, tidak huruf besar semua.
- Jangan menulis "generative AI" atau isi prompt di judul maupun keyword.
- Keyword 5-49, unik, urut dari yang terpenting. Sepuluh pertama paling berpengaruh.
- Hanya sebut hal yang benar-benar terlihat. Keyword tidak relevan adalah alasan penolakan.
- CSV: UTF-8, kolom `Filename,Title,Keywords,Category,Releases` (sudah dicocokkan dengan contoh resmi),
  nama file maks. 30 karakter dan persis sama dengan filenya.
- Kategori: 1 Animals, 2 Buildings and Architecture, 3 Business, 4 Drinks, 5 The Environment, 6 States of Mind,
  7 Food, 8 Graphic Resources, 9 Hobbies and Leisure, 10 Industry, 11 Landscapes, 12 Lifestyle, 13 People,
  14 Plants and Flowers, 15 Culture and Religion, 16 Science, 17 Social Issues, 18 Sports, 19 Technology,
  20 Transport, 21 Travel.

## Label saat submit (manual, tidak ada di CSV)
- **Created using generative AI tools**: selalu. Kode gambar yang ditulis Claude termasuk definisi ini.
- **People and Property are fictional**: bila ada orang atau properti fiktif yang tampak nyata.
- Karya AI tidak boleh masuk Illustrative Editorial.

## Kemiripan: penyebab blokir terbesar
Adobe membolehkan maks. 3 variasi per konsep; skill ini memakai 2. Yang **tidak** dihitung sebagai karya berbeda: ganti
warna, tebal garis, dibalik, diputar, dipotong, diberi filter atau bayangan. Judul atau keyword yang sama persis di
beberapa karya juga dinilai mirip. Pelanggaran berulang bisa berujung blokir permanen.

Cek otomatis membandingkan gambar pada banyak geseran, ukuran, putaran, dan cermin, serta membandingkan skrip gambarnya. Yang tidak bisa
dikenali mesin: ide yang sama yang digambar ulang dari nol. Untuk itu ada `_banding.png` dan aturan beda 3 dari 4 ciri.

## Karya yang ditolak
- Boleh dikirim ulang setelah penyebabnya diperbaiki, dengan nama file baru. Moderator forum Adobe
  memperingatkan bahwa mengirim ulang berkali-kali dianggap spam.
- Penolakan karena mirip atau IP tidak dibereskan dengan revisi. Buat konsep lain.

## IP
Dilarang di gambar, judul, dan keyword: merek, logo, desain produk khas, seniman, tokoh nyata atau fiksi, karya kreatif,
lembaga pemerintah, peristiwa berita. Aset gratis atau domain publik buatan orang lain juga ditolak, jadi semua bentuk
dibuat dari nol. Bentuk khas yang mudah terselip tanpa sadar:
- ponsel atau laptop dengan ciri produk tertentu; tata letak aplikasi yang dikenali; logo kripto
- balok mainan bertonjolan, kubus warna-warni 3x3, balok piksel ala gim, papan gim properti
- palang atau bulan sabit merah di atas putih (pakai hijau, biru, atau hati)
- lima cincin, tiga garis miring di pakaian, sol sepatu merah, motif monogram, kotak-kotak krem khas
- traktor hijau-kuning, trailer aluminium membulat, teko kopi kaca berpinggang kayu, botol kecap khas
- uang kertas utuh, prangko, lambang negara, seragam militer atau polisi
- bangunan terkenal, patung, tanda ikonik, kereta dan livery metro

## Akun
Satu orang satu akun. Tidak ada scraping (ketentuan umum Adobe 6.18). Batas submit ada tetapi angkanya tidak diumumkan; menurut
moderator forum, tiap akun berbeda dan naik seiring karya diterima. Karena itu penolakan di awal merugikan.
Ini info untuk pengguna; skill tidak membatasi jumlah unggahan. Skill tidak login, tidak mengunggah, dan tidak menekan Submit.

## Sumber (di bawah https://helpx.adobe.com/stock/contributor/)
- submit-your-content/submit-vectors/technical-requirements-for-vector-submissions.html
- submit-your-content/submit-vectors/variation-in-vector-submissions.html
- submit-your-content/submit-icons/technical-legal-requirements-vector-icons-sheets-submission.html
- submit-your-content/submit-pngs/technical-requirements-png-submission.html
- submit-your-content/submit-generative-ai-content/generative-ai-content-guidelines.html
- manage-your-portfolio/csv-requirements-content.html
- content-policies-guidelines/metadata/tips-effective-titles-keywords.html
- content-moderation/common-reasons-content-refusal.html
- help/reasons-for-content-rejection.html (kirim ulang dengan nama file baru)
