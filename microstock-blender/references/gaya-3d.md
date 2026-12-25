# Membuat adegan 3D yang layak jual dengan blkit

## Kerangka skrip
```python
from blkit import *

KRIM, KORAL, TEAL, KUNING, HIJAU = "#F6E7D8", "#E4694F", "#1F6F78", "#F6BD4E", "#6FAE86"
a = Adegan("lanskap", latar=KRIM)                       # lanskap | persegi | potret | banner
meja = kotak((4.2, 2.4, .22), (0, 0, 0), bahan("#C98F5A", "kayu"), bulat=.06, nama="table")
z = atas(meja)
cangkir = wadah([(.34, 0), (.42, .12), (.46, .78)], .05, (-.5, 0, z), bahan(TEAL, "keramik"), nama="cup")
gagang = tabung([(-.06, 0, .62), (-.36, 0, .56), (-.36, 0, .24), (-.04, 0, .18)], .045, bahan(TEAL, "keramik"), pos=(-.92, 0, z))
hati3d = ekstrusi(svgkit.hati(0, 0, 100), .8, .24, (.8, .2, z), bahan(KORAL, "plastik"), nama="heart")
a.kamera(azimut=24, elevasi=20, lensa=70, isi=.74, geser=(.12, -.05))
a.cahaya("lembut", arah=-42)
a.simpan()
```
Sumbu: x kanan, y menjauh dari kamera, z atas. `pos` selalu titik tengah **alas** benda, jadi menumpuk cukup dengan `atas(benda_di_bawahnya)`.

## Isi blkit
- **Benda**: `kotak((x,y,z), pos, bhn, bulat)`, `silinder(r, t, r2=)`, `bola(r, skala=)`, `cincin(R, r)`, `putaran([(r,z),...], bulat=)` untuk benda bubut, `wadah([(r,z),...], tebal)` untuk cangkir/pot/mangkuk, `tabung([(x,y,z),...], r)` untuk gagang/tangkai/tali, `ekstrusi(bentuk2D, lebar, tebal, tegak=)`, `lembar([[(x,y,z),...],...], tebal)` untuk kain, payung, kelopak, dan kertas melengkung
- **Bentuk 2D** lewat `svgkit`: `hati bintang daun gir perisai centang plus panah awan segi kotak lingkaran poligon gumpal`; bisa `.lubangi(...)`
- **Susun**: `grup([..], pos, rot, skala)`, `salin(o, pos, rot, skala)`, `haluskan(o)`, `kurangi(o, pemotong)`, `atas(o)`, `batas(o)`
- **Bahan**: `bahan(warna, jenis)` dengan jenis `doff plastik keramik tanahliat karet kertas kain logam kaca kayu pancar`
- **Adegan**: `a.kamera(azimut, elevasi, lensa, isi, geser, blur, fokus, orto)`, `a.cahaya("lembut|terang|dramatis|senja", arah, pajanan)`, `a.panggung(warna)`, `a.simpan()`

Kecerahan dan jarak kamera disetel otomatis. Baca `scripts/blkit.py` bila butuh urutan parameter, dan `contoh-adegan.py` untuk melihat satu adegan utuh (tekniknya saja, jangan konsepnya).
Setiap `gambar` mencetak daftar benda dan memeriksa jarak antar permukaannya:
- `<< melayang`: tidak tersambung ke lantai, langsung maupun lewat benda lain. `<< tenggelam`: menembus lantai.
- `<< terpisah` (hanya `objek3d`): tidak menyentuh kelompok utama. Wajar untuk uap atau hati kecil, salah untuk cangkir yang
  terangkat dari piringnya.
- `<< saling menembus`: dua benda saling masuk. Wajar untuk tiang yang ditancapkan ke pasir, salah untuk dua benda padat. Batasnya ikut
  ukuran benda yang lebih kecil. Tembusan tipis di bawah batas itu tidak dilaporkan, jadi tetap perbesar titik temu benda yang berdekatan.

Semuanya menggagalkan `cek` sampai diperbaiki, atau dijelaskan di brief lewat `disengaja` dengan nama benda persis seperti yang dicetak.
Bagian di dalam satu `grup` tidak dibandingkan satu sama lain, jadi grupkan per benda nyata, bukan seluruh adegan. Celah di dalam grup,
misalnya antara gagang dan cangkir, hanya terlihat di `_sudut.png`.

**Jangan biarkan dua permukaan berimpit.** Dua bagian yang sisinya berada di bidang yang sama berebut tampil dan menjadi bergerigi atau
berbintik di ukuran penuh, sedangkan draf dan daftar benda tidak memperlihatkannya. Penyebab tersering: lebar atau tebal yang sama persis.
- Bagian yang membungkus atau menempel dibuat lebih besar sekitar 1,5% per sisi: kop kalender 1.81 di atas papan 1.75, bukan 1.75 di atas 1.75.
- Hiasan rata seperti garis kartu atau lubang kunci dibuat sedikit menonjol, sedikit masuk, atau menjadi satu bentuk dengan alasnya.
- Setelah final, perbesar sisi samping dan sambungan setiap bagian yang bertumpuk sebelum menilai `kerapian`.

## Yang membedakan karya jual dan render pemula
1. **Satu cerita.** Bukan "cangkir di atas meja" tetapi "pagi tenang sebelum kerja". Dua sampai lima benda yang saling menjelaskan.
2. **Tepi membulat di semua benda.** Tepi tajam sempurna adalah ciri render murahan. `bulat` 2-5% dari ukuran benda.
3. **Bahan yang kontras.** Padukan minimal dua sifat: doff dengan mengilap, kayu dengan keramik. Semua plastik tampak seperti mainan.
   Urat `kayu` cocok untuk papan dan balok; tongkat tipis lebih bersih dengan `doff` berwarna kayu.
4. **Skala yang jujur.** Bandingkan dengan ukuran nyata sebelum menulis angka: cangkir 9 cm, buku 21 cm, laptop 32 cm.
5. **Cahaya dari samping.** `arah` -35 sampai -60 memberi bentuk. Cahaya depan membuat benda datar.
6. **Lensa 60-100.** Lensa pendek membuat benda tampak melengkung; `orto=True` dengan azimut 45 dan elevasi 35 untuk gaya isometrik.
7. **Palet 4-6 warna**, latar lebih pucat daripada benda utama, satu warna aksen.
8. **Variasi kecil.** Putar benda 3-12 derajat, jangan sejajarkan semuanya. Benda berulang diberi ukuran dan sudut berbeda.
9. **Ruang teks.** `geser=(.25, 0)` memindahkan susunan ke kanan dan menyisakan ruang di kiri.
10. **Detail khas.** Jahitan, tutup, label polos, tekukan, uap. Dua detail tepat lebih baik daripada sepuluh acak.

## Per jenis
- **adegan3d** (JPEG): still life dengan cerita. Pilihan utama.
- **latar3d** (JPEG): susunan bentuk dengan ruang kosong terarah. Hindari podium kosong; kontributor melaporkan jenis itu sering ditolak karena terlalu mirip.
- **objek3d** (PNG): `Adegan("persegi", transparan=True)`. Satu benda atau satu kelompok rapat. Tanpa lantai dan bayangan. Periksa `_gelap.png`.

## Hindari
Teks dan angka, wajah, tangan, hewan realistis, logo, layar dengan tampilan aplikasi yang dikenali, produk dengan bentuk khas
milik merek (lihat bagian IP di `aturan-adobe.md`), dan model atau tekstur unduhan. Semua harus dibuat dari nol.

## Audit bentuk: jawab sebelum memberi nilai
Buka `_sudut.png`. Baris atas: hasil jadi, tampak depan, tampak samping kanan. Baris bawah: tampak belakang, tampak atas, lalu ukuran
kecil di atas putih dan gelap. Satu sudut kamera sering menyembunyikan kesalahan. Satu jawaban "tidak" berarti nilai `bentuk` paling tinggi 3.
1. **Siluet asli.** Tampak depan dan samping terbaca seperti benda nyata, bukan gumpalan atau mainan?
2. **Detail yang berfungsi.** Semua `detail` di brief terlihat? Koper punya roda, rusuk, dan gagang; kunci punya lubang dan gerigi.
3. **Tanpa tempelan.** Tidak ada lencana, kilau, atau pelat bertumpuk yang tidak ada di benda aslinya?
4. **Menempel kuat.** Gagang, kaki, roda, dan tutup menyentuh badannya dari semua sudut, tanpa celah udara?
5. **Tidak saling menembus.** Tidak ada baris `<<` yang tidak disengaja, dan tampak atas serta belakang bersih?
6. **Bidang tetap terbaca.** Tepi membulat halus, tetapi sisi datarnya masih datar, tidak menggembung seperti bantal?

## Kritik visual: cara menilai 1-5
Lihat gambar besar, `_sudut.png`, **dan** `_kecil.png`. Nilai 3 berarti "ada yang mengganggu". Jangan memberi 4 bila kamu bisa menyebut
perbaikan yang jelas; kerjakan dulu perbaikannya.

| Kriteria | Pertanyaan |
|---|---|
| fokus | Dalam satu detik di ukuran kecil, jelas ini gambar apa? |
| bentuk | Proporsi masuk akal, tidak ada benda saling menembus, melayang, atau patah? |
| bahan | Setiap bahan dikenali? Kayu tampak kayu, logam memantulkan sesuatu? |
| cahaya | Ada sisi terang dan gelap, bayangan menempel di alas, tidak ada bidang putih gosong? |
| komposisi | Susunan seimbang, tidak ada benda terpotong canggung atau bertumpuk membingungkan? |
| kerapian | Tidak ada bintik, segi-segi kasar, garis batas latar, atau tepi bergerigi? |
| guna | Pembeli di brief benar-benar bisa langsung memakainya? |

## Sumber
Gagasan lembar banyak sudut, audit bentuk, dan aturan "beda di beberapa ciri" diadaptasi dari
[blender-puffy-icons-skill](https://github.com/bagaspng/blender-puffy-icons-skill) (MIT, © Bagas Pangestu). Kodenya ditulis sendiri.
