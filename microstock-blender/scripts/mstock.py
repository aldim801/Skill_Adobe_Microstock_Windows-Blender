#!/usr/bin/env python3
"""mstock: mesin produksi microstock Adobe Stock (konsep -> cek -> paket siap unggah).

File ini sama persis di skill microstock-vector (Mac) dan microstock-blender (Windows).
Yang berbeda hanya media.py dan kit gambarnya. Hanya memakai pustaka standar Python 3.9+.

Tidak pernah login, scraping, atau submit ke Adobe. Tahap itu milik pengguna.
"""
import argparse
import colorsys
import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import runpy
import shutil
import stat
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kembar  # noqa: E402
import media  # noqa: E402

REF = os.path.join(os.path.dirname(HERE), "references")
GAGAL, TUNGGU, PERIKSA, OK = "GAGAL", "TUNGGU", "PERIKSA", "OK"  # TUNGGU = menunggu jawaban pengguna

CONFIG = {
    "maks_variasi_per_konsep": 2,
    "rupa_gagal": 0.76,             # diukur dengan 850 pasang gambar berbeda: tertinggi 0,74, 99% di bawah 0,64
    "rupa_periksa": 0.66,
    "min_putaran_ulasan": 2,
    "min_nilai_ulasan": 4,
    "persetujuan_draf": "otomatis",  # otomatis | selalu | tidak
    "folder_bersama": "",           # folder OneDrive/Google Drive yang sama di semua laptop
}
KOLOM = ["id", "batch", "tanggal", "konsep", "jenis", "judul", "keyword", "kategori",
         "file", "status", "alasan", "terjual", "subjek", "siluet", "warna_utama", "komposisi",
         "revisi_dari", "tgl_unggah", "tgl_putusan"]
STATUS = ["latihan", "siap", "diunggah", "diterima", "ditolak"]
MESIN = {"darwin": "mac", "win32": "windows"}.get(sys.platform, sys.platform)
TERDAFTAR = os.path.join(os.path.expanduser("~"), ".mstock.json")  # mencatat letak satu-satunya ruang kerja di komputer ini
KATEGORI = {1: "Animals", 2: "Buildings and Architecture", 3: "Business", 4: "Drinks",
            5: "The Environment", 6: "States of Mind", 7: "Food", 8: "Graphic Resources",
            9: "Hobbies and Leisure", 10: "Industry", 11: "Landscapes", 12: "Lifestyle",
            13: "People", 14: "Plants and Flowers", 15: "Culture and Religion", 16: "Science",
            17: "Social Issues", 18: "Sports", 19: "Technology", 20: "Transport", 21: "Travel"}


# ---------------------------------------------------------------- penyimpanan

class Ruang:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        f = lambda *n: os.path.join(self.root, *n)
        self.f_config, self.f_porto, self.f_sidik = f("config.json"), f("portfolio.csv"), f("sidik.json")
        self.f_pelajaran = f("pelajaran.json")
        self.d_lain, self.d_cadangan = f("riwayat-lain"), f("cadangan")

    def siapkan(self):
        os.makedirs(os.path.join(self.root, "batch"), exist_ok=True)
        if not os.path.exists(self.f_config):
            tulis_json(self.f_config, CONFIG)
        if not os.path.exists(self.f_porto):
            self.simpan_porto([])

    @property
    def config(self):
        c = dict(CONFIG)
        if os.path.exists(self.f_config):
            c.update({k: v for k, v in baca_json(self.f_config).items() if k in CONFIG})
        return c

    def atur(self, **ubah):
        tulis_json(self.f_config, {**self.config, **ubah})

    def porto(self):
        if not os.path.exists(self.f_porto):
            return []
        with open(self.f_porto, newline="", encoding="utf-8") as f:
            rows = [{k: x.get(k) or "" for k in KOLOM} for x in csv.DictReader(f)]
        for x in rows:
            x["status"] = "latihan" if x["status"] == "uji" else x["status"]  # sebutan di versi lama
        return rows

    def simpan_porto(self, rows):
        with open(self.f_porto + ".baru", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, KOLOM, restval="", extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        os.replace(self.f_porto + ".baru", self.f_porto)  # tidak pernah meninggalkan riwayat setengah tertulis

    def sidik(self):
        """Jejak gambar karya di komputer ini. Jejak buatan versi lama dihitung ulang dari berkasnya."""
        s = baca_json(self.f_sidik) if os.path.exists(self.f_sidik) else {}
        for x in self.porto():
            if "rupa" not in s.get(x["id"], {}):
                d = os.path.join(self.root, "batch", x["batch"])
                p = berkas_karya(d, x["id"])
                s.pop(x["id"], None)
                if p:
                    s[x["id"]] = hitung_sidik(d, x["id"], p)
        return {k: v for k, v in s.items() if "rupa" in v}

    def pelajaran(self):
        return baca_json(self.f_pelajaran) if os.path.exists(self.f_pelajaran) else []

    def lain(self):
        """Riwayat laptop lain: {mesin: {"tanggal", "karya", "sidik"}}. Hanya dibaca, tidak pernah ditulis dari sini."""
        out = {}
        for d in (self.d_lain, self.config["folder_bersama"]):
            for f in sorted(os.listdir(d)) if d and os.path.isdir(d) else ():
                if re.fullmatch(r"riwayat-[\w-]+\.json", f) and f != "riwayat-%s.json" % MESIN:
                    x = baca_json(os.path.join(d, f))
                    if x["mesin"] not in out or x["tanggal"] >= out[x["mesin"]]["tanggal"]:
                        out[x["mesin"]] = x
        return out

    def semua(self):
        """Karya di komputer ini dan di laptop lain. Karya laptop lain diberi awalan nama mesinnya."""
        return self.porto() + [{**{k: "" for k in KOLOM}, **x, "id": "%s:%s" % (m, x["id"])}
                               for m, r in self.lain().items() for x in r["karya"]]

    def semua_sidik(self):
        return {**self.sidik(), **{"%s:%s" % (m, k): v for m, r in self.lain().items() for k, v in r["sidik"].items()}}

    def tertunda(self, d):
        """Karya di batch lain yang sudah digambar tetapi belum dikemas: (ringkasan brief, jejak gambar). Tanpa ini, dua batch yang
        dikerjakan bersamaan tidak saling tahu."""
        tercatat, item, sidik = {x["id"] for x in self.porto()}, [], {}
        induk = os.path.join(self.root, "batch")
        for n in sorted(os.listdir(induk)) if os.path.isdir(induk) else ():
            b = os.path.join(induk, n)
            f, simpanan = os.path.join(b, "brief.json"), os.path.join(b, "sidik.json")
            if not os.path.exists(f) or os.path.realpath(b) == os.path.realpath(d):
                continue
            tahu = baca_json(simpanan) if os.path.exists(simpanan) else {}
            baru = {}
            for it in baca_json(f)["karya"]:
                p = berkas_karya(b, it["id"])
                if p and it["id"] not in tercatat:
                    k = sha(p)
                    baru[it["id"]] = tahu[it["id"]] if tahu.get(it["id"], {}).get("sha") == k else {**hitung_sidik(b, it["id"], p), "sha": k}
                    item.append({f: it.get(f) or "" for f in ("id", "judul", "konsep", "jenis", "subjek", "siluet", "warna_utama", "komposisi")})
                    item[-1]["keyword"] = [str(q) for q in it.get("keyword") or ()]
            if baru != tahu:
                tulis_json(simpanan, baru)
            sidik.update(baru)
        return item, sidik

    def cadangkan(self):
        """Riwayat untuk laptop lain, dan zip berisi semua yang tidak bisa dibuat ulang. Gambar tidak ikut karena bisa digambar lagi."""
        b = self.config["folder_bersama"]
        tujuan = b if b and os.path.isdir(b) else self.d_cadangan
        os.makedirs(tujuan, exist_ok=True)
        tulis_json(os.path.join(tujuan, "riwayat-%s.json" % MESIN),
                   {"mesin": MESIN, "tanggal": dt.datetime.now().isoformat(timespec="seconds"), "karya": self.porto(), "sidik": self.sidik()})
        z = os.path.join(tujuan, "cadangan-%s-%s.zip" % (MESIN, dt.date.today().isoformat()))
        with zipfile.ZipFile(z + ".baru", "w", zipfile.ZIP_DEFLATED) as f:
            for d, sub, isi in os.walk(self.root):
                sub[:] = [x for x in sub if x not in ("cadangan", "siap-upload", "karya", "pratinjau", "__pycache__")]
                for n in isi:
                    if n.endswith((".json", ".csv", ".py")):
                        f.write(os.path.join(d, n), os.path.relpath(os.path.join(d, n), os.path.dirname(self.root)))
        os.replace(z + ".baru", z)
        for lama in sorted(x for x in os.listdir(tujuan) if x.startswith("cadangan-%s-" % MESIN) and x.endswith(".zip"))[:-5]:
            os.remove(os.path.join(tujuan, lama))
        return tujuan

    def batch(self, nama):
        d = nama if os.path.isdir(nama) else os.path.join(self.root, "batch", nama)
        if not os.path.exists(os.path.join(d, "brief.json")):
            sys.exit("brief.json tidak ditemukan di " + d)
        return d


def cari_ruang(eksplisit):
    """Satu komputer, satu ruang kerja. Tanpa ini, menjalankan skill dari folder lain memulai riwayat dari nol."""
    if eksplisit:
        if not os.path.exists(os.path.join(eksplisit, "portfolio.csv")):
            sys.exit("Belum ada ruang kerja di %s. Jalankan perintah mulai dengan --dir yang sama." % eksplisit)
        return Ruang(eksplisit), None
    d, sini = os.getcwd(), None
    while sini is None:
        if os.path.exists(os.path.join(d, "produksi", "portfolio.csv")):
            sini = os.path.join(d, "produksi")
        elif os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    daftar = baca_json(TERDAFTAR).get("ruang") if os.path.exists(TERDAFTAR) else None
    if daftar and os.path.exists(os.path.join(daftar, "portfolio.csv")):
        beda = sini and os.path.realpath(sini) != os.path.realpath(daftar)
        return Ruang(daftar), "Catatan: %s juga berisi riwayat, tetapi tidak dipakai. Yang terdaftar: %s" % (sini, daftar) if beda else None
    if sini:
        tulis_json(TERDAFTAR, {"ruang": sini})
        return Ruang(sini), "Ruang kerja didaftarkan: " + sini
    if daftar:
        sys.exit("Ruang kerja terdaftar tidak ditemukan: %s\nBila foldernya dipindah atau diganti nama, jalankan dari folder barunya. "
                 "Jangan membuat yang baru, supaya riwayat tidak hilang." % daftar)
    sys.exit("Belum ada ruang kerja di komputer ini. Buka folder kerja pengguna, lalu jalankan: mulai")


def baca_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def tulis_json(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def berkas_skrip(d, id_):
    return os.path.join(d, "gambar", id_ + ".py")


def berkas_karya(d, id_):
    for e in media.EKSTENSI:
        p = os.path.join(d, "karya", id_ + e)
        if os.path.exists(p):
            return p
    return None


# ---------------------------------------------------------------- metadata

def muat_terlarang():
    blok, konteks = [], []
    with open(os.path.join(REF, "kata-terlarang.txt"), encoding="utf-8") as f:
        for line in f:
            k = line.split("#")[0].strip().lower()
            if k:
                (konteks if k.startswith("?") else blok).append(k.lstrip("? "))
    buat = lambda ks: [(k, re.compile(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])")) for k in ks]
    return buat(blok), buat(konteks)


def kata(s):
    berhenti = {"the", "and", "with", "for", "from", "on", "in", "of", "a", "an", "at", "to", "by",
                "yang", "dan", "dengan", "di", "ke", "dari", "pada", "untuk"}
    return {re.sub(r"s$", "", w) for w in re.findall(r"[a-z0-9]+", s.lower())} - berhenti


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def cek_meta(it, terlarang):
    out = []
    g = lambda m: out.append((GAGAL, m))
    p = lambda m: out.append((PERIKSA, m))
    judul, kws = it.get("judul", ""), [str(k).strip() for k in it.get("keyword", [])]
    if not 5 <= len(judul) <= 70:
        g("judul %d karakter (harus 5-70)" % len(judul))
    if not re.fullmatch(r"[A-Za-z0-9 \-]*", judul):
        g("judul hanya boleh huruf, angka, spasi, dan tanda hubung (tanpa koma)")
    if judul.isupper():
        g("judul huruf besar semua")
    if not 5 <= len(kws) <= 49:
        g("jumlah keyword %d (harus 5-49)" % len(kws))
    elif len(kws) < 15:
        p("keyword hanya %d; 20-40 yang relevan biasanya lebih mudah ditemukan" % len(kws))
    kecil = [k.lower() for k in kws]
    dobel = sorted({k for k in kecil if kecil.count(k) > 1})
    if dobel:
        g("keyword dobel: " + ", ".join(dobel))
    if any("," in k or not k or not k.isascii() for k in kws):
        g("keyword tidak boleh kosong, mengandung koma, atau huruf non-ASCII (pakai bahasa Inggris)")
    if judul and not kata(judul) & kata(" ".join(kws[:10])):
        p("tidak ada kata judul di 10 keyword pertama, padahal 10 itu paling berpengaruh")
    teks = (judul + " | " + " | ".join(kws)).lower()
    blok, konteks = terlarang
    kena = [k for k, r in blok if r.search(teks)]
    ragu = [k for k, r in konteks if r.search(teks)]
    if kena:
        g("kata terlarang: " + ", ".join(kena))
    if ragu:
        p("bisa bermakna merek, pastikan maksudnya umum: " + ", ".join(ragu))
    try:
        if int(it.get("kategori", 0)) not in KATEGORI:
            raise ValueError
    except (TypeError, ValueError):
        g("kategori harus angka 1-21")
    return out


def cek_id(it, terlarang):
    id_ = it.get("id", "")
    panjang = len(id_) + max(len(e) for e in media.EKSTENSI)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", id_) or panjang > 30:
        return [(GAGAL, "id harus huruf kecil/angka/_/- dan nama file maks. 30 karakter (sekarang %d)" % panjang)]
    kena = [k for k, r in terlarang[0] if r.search(re.sub(r"[_-]", " ", id_))]
    return [(GAGAL, "nama file memuat kata terlarang: " + ", ".join(kena))] if kena else []


def cek_metadata_kembar(it, lain):
    out = []
    a = {k.lower() for k in it.get("keyword", [])}
    for o in lain:
        if o["id"] == it["id"]:
            continue
        if o["judul"].lower() == it.get("judul", "").lower():
            out.append((GAGAL, "judul sama dengan " + o["id"]))
        j = jaccard(a, {k.strip().lower() for k in o["keyword"]})
        if j > 0.85:
            out.append((GAGAL, "keyword %.0f%% sama dengan %s; Adobe menilai metadata kembar sebagai konten mirip" % (j * 100, o["id"])))
        elif j > 0.70:
            out.append((PERIKSA, "keyword %.0f%% sama dengan %s" % (j * 100, o["id"])))
    return out


def ringkas_porto(rows):
    out = [{"id": r["id"], "judul": r["judul"], "keyword": r["keyword"].split("|"), "konsep": r["konsep"]} for r in rows]
    for o, r in zip(out, rows):  # portofolio dari versi lama belum punya kolom ini
        o.update({f: r.get(f) or "" for f in ("jenis", "subjek", "siluet", "warna_utama", "komposisi")})
    return out


# ---------------------------------------------------------------- beda 3 dari 4

def warna_sama(a, b):
    """Dua warna yang bagi pembeli terbaca sebagai warna yang sama (koral dan salem, bukan koral dan biru)."""
    if not all(re.fullmatch(r"#[0-9A-Fa-f]{6}", x or "") for x in (a, b)):
        return False
    (h1, s1, v1), (h2, s2, v2) = (colorsys.rgb_to_hsv(*(int(x[i:i + 2], 16) / 255 for i in (1, 3, 5))) for x in (a, b))
    if s1 < .15 or s2 < .15:  # putih, abu, hitam
        return s1 < .15 and s2 < .15 and abs(v1 - v2) < .25
    beda = abs(h1 - h2)
    return min(beda, 1 - beda) * 360 < 25 and abs(v1 - v2) < .35


# Kata gaya dan kegunaan yang wajar ada di banyak karya, jadi tidak menandakan tema yang sama.
UMUM = set("""vector|flat illustration|illustration|flat design|flat|clipart|3d|3d render|render|3d illustration|background|wallpaper|banner|template|design
|graphic|graphic element|element|icon|icons|icon sheet|icon set|set|collection|symbol|sign|seamless pattern|repeat pattern|pattern|texture|cute|modern|minimal
|simple|clean|pastel|colorful|soft light|still life|object|concept|isolated|transparent|copy space|infographic|decoration|creative""".replace("\n", "").split("|"))


def tema_keyword(x, y):
    """Keyword mengungkap tema yang sama walaupun brief-nya ditulis dengan kata lain. Hanya 15 pertama, karena subjek ditulis di depan."""
    a, b = (set([k for k in (str(k).strip().lower() for k in z.get("keyword") or ()) if k not in UMUM][:15]) for z in (x, y))
    return jaccard(a, b)


def ciri_sama(x, y):
    """Dari empat ciri (tema, siluet, warna utama, komposisi), mana saja yang sama di kedua karya."""
    sama = lambda f, batas: jaccard(kata(x.get(f) or ""), kata(y.get(f) or "")) > batas
    out = []
    if x["konsep"].lower() == y["konsep"].lower() or sama("subjek", .5) or tema_keyword(x, y) > .3:
        out.append("tema")
    if sama("siluet", .5):
        out.append("siluet")
    if warna_sama(x.get("warna_utama"), y.get("warna_utama")):
        out.append("warna utama")
    # Semua icon sheet tersusun dalam kisi dan semua pola tersebar rata, jadi komposisinya tidak dihitung.
    tetap = x.get("jenis") == y.get("jenis") and media.JENIS.get(x.get("jenis"), {}).get("susunan_tetap")
    if not tetap and sama("komposisi", .6):
        out.append("komposisi")
    return out


def cek_beda(it, lain):
    """Karya baru harus berbeda di minimal 3 dari 4 ciri, dari karya lama maupun karya lain di batch yang sama."""
    out = []
    for o in lain:
        if o["id"] == it["id"]:
            continue
        s = ciri_sama(it, o)
        if s == ["tema"]:
            out.append((PERIKSA, "temanya sama dengan %s; pastikan gambarnya benar-benar lain" % o["id"]))
        if len(s) >= 2:
            # Warna dan komposisi saja yang sama itu wajar begitu portofolio besar; cukup diperingatkan.
            inti = "tema" in s or "siluet" in s
            out.append((GAGAL if inti else PERIKSA, "%s sama dengan %s; ubah sampai hanya satu ciri yang sama" % (" dan ".join(s), o["id"])))
    return out


def cek_ciri(it):
    """Isian brief yang dipakai aturan beda 3 dari 4 dan audit bentuk."""
    out = []
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(it.get("warna_utama", ""))):
        out.append((GAGAL, "warna_utama harus #RRGGBB: warna benda utama, atau warna terluas untuk pola dan latar"))
    if media.JENIS.get(it.get("jenis"), {}).get("detail"):
        d = it.get("detail")
        if not isinstance(d, list) or not 2 <= len([x for x in d if len(str(x).strip()) >= 4]) <= 5:
            out.append((GAGAL, "detail harus berisi 2-5 bagian nyata dari benda utama, misalnya engsel, jahitan, tutup"))
    return out


# ---------------------------------------------------------------- info unggah

def tanggal(s):
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def putusan(rows):
    """Karya yang sudah diputuskan Adobe, urut dari yang terlama."""
    return sorted((r for r in rows if r["status"] in ("diterima", "ditolak")), key=lambda r: r["tgl_putusan"])


def porsi_diterima(p):
    return sum(r["status"] == "diterima" for r in p) / len(p) if p else 0.0


BATAS_ADOBE = ("Adobe punya batas kirim mingguan per akun yang angkanya tidak diumumkan. Untuk akun baru, 10-20 karya per minggu "
               "adalah saran dari hasil riset, bukan aturan Adobe. Jumlahnya kamu yang menentukan.")


def info_unggah(semua):
    """Keterangan saja. Pengguna sendiri yang mengunggah dan memutuskan jumlahnya, jadi tidak ada karya yang ditahan karena ini."""
    hari, p = dt.date.today(), putusan(semua)
    n = sum(1 for r in semua for t in [tanggal(r["tgl_unggah"])] if t and 0 <= (hari - t).days < 7)
    out = ["%d karya diunggah dalam 7 hari terakhir, %d menunggu kabar Adobe" % (n, sum(r["status"] == "diunggah" for r in semua))]
    if p:
        alasan = {}
        for r in p:
            if r["status"] == "ditolak":
                alasan[r["alasan"] or "tanpa alasan"] = alasan.get(r["alasan"] or "tanpa alasan", 0) + 1
        out.append("%d dari %d karya yang sudah diputuskan diterima%s" % (sum(r["status"] == "diterima" for r in p), len(p), "; penolakan: " + ", ".join(
            "%s %d" % x for x in sorted(alasan.items(), key=lambda x: -x[1])) if alasan else ""))
    return out


# ---------------------------------------------------------------- revisi karya yang ditolak

BUKAN_REVISI = re.compile(r"similar|mirip|spam|intellectual|\bip\b|trademark|merek|copyright|hak cipta|propert", re.I)


def cek_revisi(it, rows, semua, d):
    """Adobe membolehkan kirim ulang bila penyebabnya diperbaiki dan nama filenya baru."""
    lama = it.get("revisi_dari")
    if not lama:
        return []
    o = next((x for x in rows if x["id"] == lama), None)
    if not o or o["status"] != "ditolak":
        return [(GAGAL, "revisi_dari harus id karya yang tercatat ditolak")]
    if BUKAN_REVISI.search(o["alasan"]):
        return [(GAGAL, "%s ditolak karena '%s'; itu tidak bisa dibereskan dengan revisi. Buat konsep baru" % (lama, o["alasan"]))]
    out = []
    if o["revisi_dari"] or any(x["revisi_dari"] == lama and x["id"] != it["id"] for x in rows):
        out.append((PERIKSA, "%s sudah pernah direvisi. Info: menurut moderator Adobe, mengirim ulang berkali-kali dianggap spam" % lama))
    a, b = semua.get(it["id"]), semua.get(lama)
    if a and b and kembar.mirip_rupa(kembar.Rupa(a["rupa"]), kembar.Rupa(b["rupa"])) > .97 and kembar.mirip_kode(a["kode"], b["kode"]) > .95:
        out.append((PERIKSA, "hampir sama dengan versi yang ditolak karena '%s'; pastikan penyebabnya benar-benar diperbaiki" % o["alasan"]))
    return out


# ---------------------------------------------------------------- kemiripan

def hitung_sidik(d, id_, p):
    f = berkas_skrip(d, id_)
    kode = []
    if os.path.exists(f):
        with open(f, encoding="utf-8") as h:
            kode = kembar.buat_kode(h.read())
    return {"rupa": media.rupa(p, kembar.N), "kode": kode}


def cek_mirip(id_, semua, cfg, abaikan=()):
    """Hasil pemeriksaan, dan karya lama yang paling dekat untuk dilihat berdampingan."""
    out, dekat = [], []
    baru = kembar.Rupa(semua[id_]["rupa"])
    for o, so in semua.items():
        if o == id_ or o in abaikan:
            continue
        v, k = kembar.mirip_rupa(baru, kembar.Rupa(so["rupa"])), kembar.mirip_kode(semua[id_]["kode"], so["kode"])
        if v >= cfg["rupa_gagal"]:
            out.append((GAGAL, "gambarnya %.0f%% cocok dengan %s; menggeser, memotong, memutar, atau mengganti warna tidak dihitung karya baru" % (v * 100, o)))
        elif k >= .6:
            out.append((GAGAL, "%.0f%% skripnya sama dengan %s; menata ulang atau mengganti sudut kamera tidak dihitung karya baru" % (k * 100, o)))
        elif v >= cfg["rupa_periksa"] or k >= .35:
            out.append((PERIKSA, "agak mirip dengan %s (gambar %.0f%%, skrip %.0f%%)" % (o, v * 100, k * 100)))
        dekat.append((max(v, k), o))
    return out, [o for v, o in sorted(dekat, reverse=True)[:3]]


# ---------------------------------------------------------------- perintah

def tampil(judul, hasil):
    buruk = [h for h in hasil if h[0] != OK]
    level = next((lv for lv in (GAGAL, TUNGGU) if any(h[0] == lv for h in hasil)), PERIKSA if buruk else OK)
    print("[%s] %s" % (level, judul))
    for lv, m in buruk:
        print("    %-7s %s" % (lv, m))
    return level


def cmd_mulai(r, a):
    """Buat ruang kerja dan daftarkan sebagai satu-satunya di komputer ini."""
    root = os.path.abspath(a.dir or "produksi")
    if "%s.claude%s" % (os.sep, os.sep) in root + os.sep:
        sys.exit("Ini folder skill, bukan folder kerja. Pindah ke folder kerja pengguna dulu.")
    lama = baca_json(TERDAFTAR).get("ruang") if os.path.exists(TERDAFTAR) else None
    if not a.dir and lama and os.path.realpath(lama) != os.path.realpath(root) and os.path.exists(os.path.join(lama, "portfolio.csv")) and not a.pindah:
        sys.exit("Komputer ini sudah punya ruang kerja: %s\nPakai yang itu. Bila pengguna memang ingin pindah, ulangi dengan --pindah." % lama)
    r = Ruang(root)
    r.siapkan()
    if not a.dir:
        tulis_json(TERDAFTAR, {"ruang": root})
    print("Ruang kerja siap: " + root)


def cmd_bersama(r, a):
    d = os.path.abspath(os.path.expanduser(a.folder))
    if not os.path.isdir(d):
        sys.exit("Folder tidak ditemukan: " + d)
    r.atur(folder_bersama=d)
    r.cadangkan()
    print("Riwayat dan cadangan sekarang disimpan ke: " + d)
    print("Laptop lain yang terbaca: " + (", ".join(r.lain()) or "belum ada; jalankan perintah yang sama di laptop satunya"))


def cmd_gabung(r, a):
    x = baca_json(a.berkas)
    if not {"mesin", "tanggal", "karya", "sidik"} <= set(x) or not re.fullmatch(r"[\w-]+", x["mesin"]):
        sys.exit("Ini bukan file riwayat-<laptop>.json buatan skill ini.")
    if x["mesin"] == MESIN:
        sys.exit("File ini berasal dari jenis laptop yang sama dengan yang sedang dipakai.")
    os.makedirs(r.d_lain, exist_ok=True)
    tulis_json(os.path.join(r.d_lain, "riwayat-%s.json" % x["mesin"]), x)
    print("Riwayat %s dibaca: %d karya (per %s)" % (x["mesin"], len(x["karya"]), x["tanggal"][:10]))


def cmd_status(r, a):
    rows, semua, cfg, hari = r.porto(), r.semua(), r.config, dt.date.today()
    print("Ruang kerja : " + r.root)
    hit = {s: sum(x["status"] == s for x in rows) for s in STATUS}
    print("Portofolio  : %d karya (%s)" % (len(rows), ", ".join("%s %d" % x for x in hit.items())))
    for s, judul in (("siap", "Siap unggah "), ("latihan", "Latihan     ")):
        x = [q["id"] for q in rows if q["status"] == s]
        if x:
            print("%s: %s%s" % (judul, ", ".join(x[:12]), ", dan %d lagi" % (len(x) - 12) if len(x) > 12 else ""))
    for x in info_unggah(semua):
        print("Info unggah : " + x)
    lain = r.lain()
    print("Laptop lain : " + (", ".join("%s %d karya (per %s)" % (m, len(x["karya"]), x["tanggal"][:10]) for m, x in lain.items())
                              or "belum terhubung; karya di sana tidak ikut dicek kemiripannya"))
    if not (cfg["folder_bersama"] and os.path.isdir(cfg["folder_bersama"])):
        print("Cadangan    : hanya di komputer ini (%s)" % r.d_cadangan)
    x = [q for q in rows if q["status"] == "diunggah"]
    t = [q for q in (tanggal(y["tgl_unggah"]) for y in x) if q]
    if t and (hari - min(t)).days >= 3:
        print("Tanyakan    : %d karya diunggah sejak %s dan belum ada kabarnya: %s" % (len(x), min(t), ", ".join(q["id"] for q in x[:6])))
    laku = sorted((x for x in rows if x["terjual"] not in ("", "0")), key=lambda x: -int(x["terjual"]))
    for x in laku[:5]:
        print("  terjual %3s  %s [%s]" % (x["terjual"], x["judul"], x["konsep"]))
    if semua:
        print("Tema terpakai: " + ", ".join(sorted({x["konsep"] for x in semua})))
    if r.pelajaran():
        print("Pelajaran dari karya sebelumnya (terapkan sebelum menggambar):")
        tampil_pelajaran(r.pelajaran())


def tampil_pelajaran(semua):
    for i, x in enumerate(semua, 1):
        print("  %2d. [%s] %s%s" % (i, x["kriteria"], x["aturan"], " (terulang %dx)" % x["kali"] if x["kali"] > 1 else ""))
    if len(semua) > 20:
        print("  Sudah %d pelajaran, terlalu panjang untuk diingat. Gabungkan yang serupa lalu hapus sisanya dengan --hapus." % len(semua))


def cmd_pelajaran(r, a):
    """Kesalahan yang bisa terulang ditulis sebagai aturan, lalu dibaca lagi di awal setiap sesi."""
    semua = r.pelajaran()
    if a.hapus:
        if not 1 <= a.hapus <= len(semua):
            sys.exit("Nomor pelajaran 1-%d" % len(semua) if semua else "Belum ada pelajaran")
        print("Dihapus: " + semua.pop(a.hapus - 1)["aturan"])
        tulis_json(r.f_pelajaran, semua)
    elif a.aturan:
        aturan = " ".join(a.aturan.split())
        if len(aturan) < 15:
            sys.exit("Tulis aturan yang bisa langsung dikerjakan, misalnya: 'bantalan bando harus berhenti di atas buku'")
        for x in semua:
            if jaccard(kata(x["aturan"]), kata(aturan)) > 0.6:
                x["kali"] += 1
                print("Sudah tercatat dan kini terulang %dx: %s" % (x["kali"], x["aturan"]))
                print("Catatan saja tidak cukup. Ubah cara menggambarnya, atau minta izin pengguna untuk menambahkannya ke panduan skill.")
                break
        else:
            semua.append({"tanggal": dt.date.today().isoformat(), "kriteria": a.kriteria, "dari": a.dari or "", "aturan": aturan, "kali": 1})
            print("Dicatat sebagai pelajaran nomor %d." % len(semua))
        tulis_json(r.f_pelajaran, semua)
    elif semua:
        tampil_pelajaran(semua)
    else:
        print("Belum ada pelajaran.")


def cmd_tes(r, a):
    """Pastikan komputer ini siap sebelum waktu habis untuk menggambar."""
    print("Python %s | %s" % (sys.version.split()[0], sys.platform))
    hasil = []
    try:
        r, _ = cari_ruang(a.dir)
        f = os.path.join(r.root, ".tes")
        with open(f, "w") as h:
            h.write("ok")
        os.remove(f)
        hasil.append((OK, "folder kerja bisa ditulis: " + r.root))
    except OSError as e:
        hasil.append((GAGAL, "folder kerja tidak bisa ditulis: %s" % e))
    except SystemExit as e:
        hasil.append((PERIKSA, str(e)))
    try:
        hasil += media.tes()
    except Exception as e:  # apa pun sebabnya, pengguna perlu melihat pesannya, bukan jejak program
        hasil.append((GAGAL, "tes render berhenti: %s: %s" % (type(e).__name__, str(e).strip()[-400:])))
    for lv, m in hasil:
        print("  %-7s %s" % (lv, m))
    gagal = any(lv == GAGAL for lv, _ in hasil)
    print("BELUM SIAP: perbaiki yang GAGAL dulu." if gagal else "SIAP dipakai.")
    return 1 if gagal else 0


def cmd_kalender(r, a):
    hari = dt.date.fromisoformat(a.tanggal) if a.tanggal else dt.date.today()
    print("Jendela unggah = 2-3 bulan sebelum acara (panduan Adobe). Hari ini %s." % hari)
    baris = []
    for th in (hari.year, hari.year + 1):
        for nama, tgl, kira in acara(th):
            buka, tutup = tgl - dt.timedelta(91), tgl - dt.timedelta(61)
            if tutup < hari or buka > hari + dt.timedelta(120):
                continue
            baris.append((tutup, "SEKARANG" if buka <= hari else "segera", nama, tgl, buka, tutup, kira))
    for t, st, nama, tgl, buka, tutup, kira in sorted(baris):
        print("%-8s  %-34s acara %s%s | unggah %s s.d. %s" % (st, nama, tgl, " (perkiraan)" if kira else "", buka, tutup))


def acara(y):
    D = dt.date

    def ke(bulan, hari, n):  # hari: Senin=0; n: urutan ke-n, -1 = terakhir
        if n > 0:
            d = D(y, bulan, 1)
            return d + dt.timedelta((hari - d.weekday()) % 7 + 7 * (n - 1))
        d = D(y + bulan // 12, bulan % 12 + 1, 1) - dt.timedelta(1)
        return d - dt.timedelta((d.weekday() - hari) % 7)

    a, b, c = y % 19, y // 100, y % 100  # Paskah, algoritme Gregorian
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    paskah = D(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
    out = [("New Year", D(y, 1, 1), 0), ("Valentine's Day", D(y, 2, 14), 0),
           ("International Women's Day", D(y, 3, 8), 0), ("St Patrick's Day", D(y, 3, 17), 0),
           ("Easter", paskah, 0), ("Earth Day", D(y, 4, 22), 0),
           ("Teacher Appreciation Week (US)", ke(5, 0, 1), 0), ("Mother's Day (US)", ke(5, 6, 2), 0),
           ("Graduation season", D(y, 5, 25), 0), ("Father's Day (US)", ke(6, 6, 3), 0),
           ("World Environment Day", D(y, 6, 5), 0), ("Independence Day (US)", D(y, 7, 4), 0),
           ("International Friendship Day", D(y, 7, 30), 0), ("Back to School", D(y, 8, 20), 0),
           ("Labor Day (US)", ke(9, 0, 1), 0), ("Grandparents Day (US)", ke(9, 0, 1) + dt.timedelta(6), 0),
           ("International Day of Older Persons", D(y, 10, 1), 0), ("World Mental Health Day", D(y, 10, 10), 0),
           ("Halloween", D(y, 10, 31), 0), ("Thanksgiving (US)", ke(11, 3, 4), 0),
           ("Black Friday", ke(11, 3, 4) + dt.timedelta(1), 0), ("Christmas", D(y, 12, 25), 0)]
    bulan = {2027: (("Lunar New Year", (2, 6)), ("Ramadan", (2, 8)), ("Eid al-Fitr", (3, 10)), ("Eid al-Adha", (5, 16)), ("Diwali", (10, 29))),
             2028: (("Lunar New Year", (1, 26)), ("Ramadan", (1, 28)), ("Eid al-Fitr", (2, 27)), ("Eid al-Adha", (5, 5)), ("Diwali", (10, 17))),
             2029: (("Lunar New Year", (2, 13)), ("Ramadan", (1, 16)), ("Eid al-Fitr", (2, 15)), ("Eid al-Adha", (4, 24)), ("Diwali", (11, 5)))}
    return out + [(n, D(y, *t), 1) for n, t in bulan.get(y, ())]


def cmd_cek_brief(r, a):
    """Tolak konsep yang bermasalah sebelum waktu habis untuk menggambarnya."""
    d = r.batch(a.batch)
    items, rows, cfg = baca_json(os.path.join(d, "brief.json"))["karya"], r.porto(), r.config
    terlarang, lama = muat_terlarang(), ringkas_porto(r.semua()) + r.tertunda(d)[0]
    gagal = 0
    umum = []
    if len({i["id"] for i in items}) != len(items):
        umum.append((GAGAL, "ada id yang dobel"))
    ids = {i["id"] for i in items}
    for it in items:
        if it.get("revisi_dari"):
            continue
        sama = [x["id"] for x in lama + items if x["id"] != it["id"] and not (x in lama and x["id"] in ids)
                and (x["konsep"].lower() == it["konsep"].lower() or tema_keyword(x, it) > .3)]
        if len(sama) >= cfg["maks_variasi_per_konsep"]:
            umum.append((GAGAL, "tema '%s' sudah dipakai %d karya lain (%s); maks. %d per tema" % (it["konsep"], len(sama), ", ".join(sama[:4]), cfg["maks_variasi_per_konsep"])))
    gagal += tampil("Batch " + os.path.basename(d.rstrip("/\\")), umum) == GAGAL
    for it in items:
        h = cek_id(it, terlarang)
        for f in ("konsep", "pembeli", "pemakaian", "subjek", "siluet", "komposisi"):
            if len(str(it.get(f, "")).strip()) < 4:
                h.append((GAGAL, "isian '%s' kosong" % f))
        if it.get("jenis") not in media.JENIS:
            h.append((GAGAL, "jenis harus salah satu dari: " + ", ".join(media.JENIS)))
        benda = " | ".join([str(it.get("subjek", ""))] + [str(x) for x in it.get("detail") or ()]).lower()
        kena = [k for k, x in terlarang[0] if x.search(benda)]
        if kena:
            h.append((GAGAL, "benda di brief memuat merek atau hal terlarang: " + ", ".join(kena)))
        lain = [x for x in lama + [x for x in items if x is not it] if x["id"] != it.get("revisi_dari")]
        h += cek_ciri(it) + cek_beda(it, lain) + cek_meta(it, terlarang) + cek_metadata_kembar(it, lain) + cek_revisi(it, rows, {}, d)
        gagal += tampil("%s: %s" % (it["id"], it.get("judul", "")), h) == GAGAL
    return 1 if gagal else 0


def buat_pratinjau(d, it):
    p = berkas_karya(d, it["id"])
    if not p:
        print("belum ada: karya/" + it["id"])
        return
    os.makedirs(os.path.join(d, "pratinjau"), exist_ok=True)
    for f in media.pratinjau(p, os.path.join(d, "pratinjau", it["id"]), it):
        print("lihat: " + f)


def cmd_gambar(r, a):
    """Jalankan gambar/<id>.py. Kit tahu sendiri tempat menyimpannya dari MSTOCK_KELUAR."""
    d = r.batch(a.batch)
    items = {i["id"]: i for i in baca_json(os.path.join(d, "brief.json"))["karya"]}
    os.makedirs(os.path.join(d, "karya"), exist_ok=True)
    for id_ in a.id or list(items):
        f = berkas_skrip(d, id_)
        if id_ not in items or not os.path.exists(f):
            sys.exit("Tidak ada di brief.json atau skripnya belum ditulis: " + f)
        os.environ["MSTOCK_KELUAR"] = os.path.join(os.path.abspath(d), "karya", id_)
        os.environ["MSTOCK_MODE"] = "final" if a.final else "draf"
        runpy.run_path(f, run_name="__main__")
        buat_pratinjau(d, items[id_])


def cmd_pratinjau(r, a):
    d = r.batch(a.batch)
    for it in baca_json(os.path.join(d, "brief.json"))["karya"]:
        if not a.id or it["id"] in a.id:
            buat_pratinjau(d, it)


def cmd_ulas(r, a):
    d = r.batch(a.batch)
    p = berkas_karya(d, a.id)
    if not p:
        sys.exit("Belum ada karya untuk " + a.id)
    try:
        nilai = {k.strip(): int(v) for k, v in (x.split("=") for x in a.nilai.split(","))}
    except ValueError:
        sys.exit("Format --nilai: fokus=4,cahaya=5,...")
    it = next((x for x in baca_json(os.path.join(d, "brief.json"))["karya"] if x["id"] == a.id), {})
    kurang = set(media.KRITERIA) - set(nilai)
    if kurang or not all(1 <= v <= 5 for v in nilai.values()):
        sys.exit("Nilai 1-5 untuk semua kriteria. Belum ada: " + (", ".join(sorted(kurang)) or "-"))
    if len(a.catatan.strip()) < 20:
        sys.exit("Catatan harus menyebut apa yang dilihat: bagian yang lemah, atau apa yang sudah dibetulkan.")
    f = os.path.join(d, "ulasan.json")
    u = baca_json(f) if os.path.exists(f) else {}
    semua = u.setdefault(a.id, [])
    ulang = bool(semua) and semua[-1]["sha"] == sha(p)
    if ulang:  # gambar yang sama boleh dinilai ulang, tetapi tidak menambah putaran
        semua.pop()
    semua.append({"putaran": len(semua) + 1, "sha": sha(p), "nilai": nilai, "catatan": a.catatan.strip()})
    tulis_json(f, u)
    if ulang:
        print("Gambar belum berubah sejak penilaian terakhir, jadi nilainya diganti dan putarannya tidak bertambah.")
    batas = r.config["min_nilai_ulasan"]
    lemah = [k for k, v in nilai.items() if v < batas]
    print("Putaran %d dicatat untuk %s. %s" % (len(u[a.id]), a.id, "Perbaiki: " + ", ".join(lemah) if lemah else "Semua kriteria cukup."))
    beres = [k for k, v in (u[a.id][-2]["nilai"].items() if len(u[a.id]) > 1 else ()) if v < batas <= nilai.get(k, 0)]
    if it.get("detail"):
        print("Detail yang dijanjikan brief, semuanya harus terlihat: " + ", ".join(it["detail"]))
    if beres:
        print("Sudah beres: %s. Bila penyebabnya bisa terulang di karya lain, catat dengan perintah pelajaran." % ", ".join(beres))


def cek_ulasan(d, id_, p, cfg):
    f = os.path.join(d, "ulasan.json")
    u = (baca_json(f) if os.path.exists(f) else {}).get(id_, [])
    out = []
    if len(u) < cfg["min_putaran_ulasan"]:
        out.append((GAGAL, "baru %d putaran kritik visual (minimal %d, dan gambarnya harus berubah di antaranya)" % (len(u), cfg["min_putaran_ulasan"])))
    if u:
        lemah = [k for k, v in u[-1]["nilai"].items() if v < cfg["min_nilai_ulasan"]]
        if u[-1]["sha"] != sha(p):
            out.append((GAGAL, "file berubah sejak kritik terakhir; lihat dan nilai ulang"))
        elif lemah:
            out.append((GAGAL, "nilai masih di bawah %d: %s" % (cfg["min_nilai_ulasan"], ", ".join(lemah))))
    return out


# ---------------------------------------------------------------- persetujuan pengguna

def kunci_gambar(d, id_):
    """Persetujuan terikat pada skrip gambarnya, jadi render final dari skrip yang sama tidak perlu disetujui lagi."""
    f = berkas_skrip(d, id_)
    return sha(f if os.path.exists(f) else berkas_karya(d, id_))


def perlu_setuju(rows, cfg):
    p = putusan(rows)
    return {"selalu": True, "tidak": False}.get(cfg["persetujuan_draf"], len(p) < 10 or porsi_diterima(p) < .7)


def cek_setuju(d, id_, rows, cfg):
    if not perlu_setuju(rows, cfg):
        return []
    f = os.path.join(d, "setuju.json")
    s = (baca_json(f) if os.path.exists(f) else {}).get(id_)
    if not s:
        return [(TUNGGU, "belum disetujui pengguna; tunjukkan pratinjaunya, tunggu jawabannya, lalu catat dengan perintah setuju")]
    if s["kunci"] != kunci_gambar(d, id_):
        return [(TUNGGU, "gambar berubah sejak disetujui pengguna; tunjukkan lagi")]
    return []


def cmd_setuju(r, a):
    """Catat jawaban pengguna. Hanya boleh dipakai setelah pengguna melihat gambarnya."""
    d, cfg = r.batch(a.batch), r.config
    if len(a.kata.strip()) < 2:
        sys.exit("Isi --kata dengan jawaban pengguna.")
    f = os.path.join(d, "setuju.json")
    s = baca_json(f) if os.path.exists(f) else {}
    for id_ in a.id:
        p = berkas_karya(d, id_)
        if not p:
            sys.exit("Belum ada karya untuk " + id_)
        kurang = [m for _, m in cek_ulasan(d, id_, p, {**cfg, "min_putaran_ulasan": 1})]
        if kurang or not os.path.exists(os.path.join(d, "ulasan.json")):
            sys.exit("%s belum siap ditunjukkan: %s" % (id_, "; ".join(kurang) or "belum dinilai"))
        s[id_] = {"kunci": kunci_gambar(d, id_), "tanggal": dt.date.today().isoformat(), "kata": a.kata.strip()}
        print("Disetujui: " + id_)
    tulis_json(f, s)


# ---------------------------------------------------------------- cek dan paket

def periksa_batch(r, d):
    items, rows, cfg = baca_json(os.path.join(d, "brief.json"))["karya"], r.porto(), r.config
    tunda, sidik_tunda = r.tertunda(d)
    terlarang, lama = muat_terlarang(), ringkas_porto(r.semua()) + tunda
    tercatat = {x["id"]: x for x in rows}
    semua = {**sidik_tunda, **r.semua_sidik()}
    ada = {it["id"]: berkas_karya(d, it["id"]) for it in items}
    for id_, p in ada.items():
        if p:
            semua[id_] = hitung_sidik(d, id_, p)
    hasil, dekat = {}, {}
    for it in items:
        id_, p, asal = it["id"], ada[it["id"]], it.get("revisi_dari")
        lain = [x for x in lama + [x for x in items if x is not it] if x["id"] != asal]
        h = cek_id(it, terlarang) + cek_beda(it, lain) + cek_meta(it, terlarang) + cek_metadata_kembar(it, lain) + cek_revisi(it, rows, semua, d)
        if tercatat.get(id_, {}).get("status") == "ditolak":
            h.append((GAGAL, "sudah ditolak Adobe; jangan dikirim ulang dengan nama yang sama. Pakai perintah revisi atau buat konsep baru"))
        if not p:
            h.append((GAGAL, "file karya belum ada"))
        else:
            m, dekat[id_] = cek_mirip(id_, semua, cfg, {asal})
            h += media.periksa(p, it) + m + cek_ulasan(d, id_, p, cfg) + cek_setuju(d, id_, r.semua(), cfg)
        hasil[id_] = h
    return items, ada, hasil, semua, dekat


def lembar_banding(r, d, id_, dekat):
    """Karya ini di kiri, lalu karya lama yang paling dekat. Mesin tidak mengerti makna gambar, jadi keputusan akhirnya tetap dari melihat."""
    induk = os.path.join(r.root, "batch")
    batch = {o: os.path.join(induk, n) for n in os.listdir(induk) for o in dekat if os.path.exists(os.path.join(induk, n, "pratinjau", o + ".png"))}
    f = [os.path.join(d, "pratinjau", id_ + ".png")]
    nama = []
    for o in dekat:
        p = os.path.join(batch.get(o, d), "pratinjau", o + ".png")
        if os.path.exists(p):
            f.append(p)
            nama.append(o)
    if nama and os.path.exists(f[0]):
        out = os.path.join(d, "pratinjau", id_ + "_banding.png")
        media.lembar(f, out)
        print("    lihat   %s (kiri: karya ini; berikutnya: %s)" % (out, ", ".join(nama)))


def cmd_cek(r, a):
    d = r.batch(a.batch)
    items, ada, hasil, _, dekat = periksa_batch(r, d)
    lv = []
    for it in items:
        lv.append(tampil("%s: %s" % (it["id"], it["judul"]), hasil[it["id"]]))
        lembar_banding(r, d, it["id"], dekat.get(it["id"], ()))
    print("%d lolos, %d perlu dilihat, %d menunggu persetujuan pengguna, %d gagal" % tuple(lv.count(x) for x in (OK, PERIKSA, TUNGGU, GAGAL)))
    return 1 if GAGAL in lv or TUNGGU in lv else 0


def per_format(items, ada):
    """{'svg'|'jpg'|'png': [karya]}. Tiap format punya folder dan CSV sendiri di paket siap unggah."""
    out = {}
    for it in items:
        out.setdefault(os.path.splitext(ada[it["id"]])[1][1:].lower(), []).append(it)
    return out


def hapus_folder(d):
    """Seperti shutil.rmtree. Windows menolak menghapus folder atau file bertanda ReadOnly, jadi tandanya dilepas dulu."""
    if os.name == "nt":
        for akar, _, isi in os.walk(d):
            for p in [akar] + [os.path.join(akar, n) for n in isi]:
                os.chmod(p, stat.S_IWRITE)
    shutil.rmtree(d)


def pulihkan_paket(out):
    """Bereskan sisa perintah paket yang terputus di tengah jalan."""
    if os.path.isdir(out + ".lama") and not os.path.isdir(out):
        os.rename(out + ".lama", out)
    for sisa in (out + ".baru", out + ".lama"):
        if os.path.isdir(sisa):
            hapus_folder(sisa)


def tukar_paket(baru, out):
    """Paket lama baru dilepas setelah paket baru lengkap, supaya kegagalan di tengah jalan tidak menghilangkannya."""
    lama = out + ".lama"
    try:
        if os.path.isdir(out):
            os.rename(out, lama)
        os.rename(baru, out)
    except OSError as e:
        if os.path.isdir(lama) and not os.path.isdir(out):
            os.rename(lama, out)
        sys.exit("Paket lama tidak bisa diganti dan tetap utuh: %s\nTutup jendela atau program yang membuka %s, lalu jalankan paket lagi." % (e, out))
    if os.path.isdir(lama):
        try:
            hapus_folder(lama)
        except OSError as e:
            print("Paket baru sudah jadi, tetapi sisa paket lama belum terhapus: %s (%s)" % (lama, e))


def cmd_paket(r, a):
    d = r.batch(a.batch)
    nama = os.path.basename(os.path.abspath(d))
    items, ada, hasil, semua, _ = periksa_batch(r, d)
    rows = r.porto()
    lama = {x["id"]: x for x in rows}
    lolos = []
    for it in items:
        if lama.get(it["id"], {}).get("status") in ("diunggah", "diterima"):
            print("[LEWAT] %s: sudah %s, tidak dikemas lagi" % (it["id"], lama[it["id"]]["status"]))
        elif lama.get(it["id"], {}).get("status") == "latihan":
            print("[LEWAT] %s: tercatat latihan. Bila pengguna mau mengunggahnya: catat siap %s, lalu paket lagi" % (it["id"], it["id"]))
        elif tampil("%s: %s" % (it["id"], it["judul"]), hasil[it["id"]]) in (OK, PERIKSA):
            lolos.append(it)
    if not lolos:
        print("Tidak ada karya yang bisa dikemas, paket tidak dibuat.")
        return 1
    out = os.path.join(r.root, "siap-upload", nama)
    pulihkan_paket(out)
    baru = out + ".baru"
    try:
        for fmt, isi in per_format(lolos, ada).items():
            os.makedirs(os.path.join(baru, fmt))
            with open(os.path.join(baru, fmt, "metadata_%s.csv" % fmt), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
                for it in isi:
                    shutil.copy2(ada[it["id"]], os.path.join(baru, fmt))
                    w.writerow([os.path.basename(ada[it["id"]]), it["judul"], ", ".join(it["keyword"]), it["kategori"], ""])
        tulis_panduan(baru, d, lolos, ada, hasil, info_unggah(r.semua()))
        tukar_paket(baru, out)
    except BaseException:  # termasuk Ctrl+C; sisa .baru bisa disangka paket yang siap diunggah
        try:
            if os.path.isdir(baru):
                hapus_folder(baru)
        except OSError:
            print("Abaikan folder %s, itu bukan paket jadi. Perintah paket berikutnya membersihkannya." % baru)
        raise
    sidik = dict(r.sidik())
    for it in lolos:
        sidik[it["id"]] = semua[it["id"]]
        if it["id"] not in lama:
            rows.append({"id": it["id"], "terjual": "0"})
        x = next(q for q in rows if q["id"] == it["id"])
        if x.get("status") != "siap":
            x.update(status="siap", tanggal=dt.date.today().isoformat(), alasan="")
        x.update(batch=nama, konsep=it["konsep"], jenis=it["jenis"], judul=it["judul"], keyword="|".join(it["keyword"]),
                 kategori=it["kategori"], file=os.path.basename(ada[it["id"]]), revisi_dari=it.get("revisi_dari", ""),
                 **{f: it.get(f, "") for f in ("subjek", "siluet", "warna_utama", "komposisi")})
    r.simpan_porto(rows)
    tulis_json(r.f_sidik, sidik)
    r.cadangkan()
    print("\nPaket siap: %s (%d karya)" % (out, len(lolos)))
    print("Lihat pratinjau.html, lalu ikuti CARA-UPLOAD.md")
    for x in info_unggah(r.semua()):
        print("Info unggah: " + x)
    return 0


def tulis_panduan(out, d, lolos, ada, hasil, info):
    fmt = per_format(lolos, ada)
    L = ["# Cara unggah batch ini", "",
         "1. Buka https://contributor.stock.adobe.com, pilih **Upload**, lalu seret gambarnya saja, tanpa file CSV: "
         + ", ".join("%d file `.%s` di folder `%s/`" % (len(v), k, k) for k, v in fmt.items()) + ".",
         "2. Di tab **New**, tunggu pratinjau muncul, pilih **Upload CSV**, unggah "
         + ", lalu ".join("`%s/metadata_%s.csv`" % (k, k) for k in fmt) + ", kemudian klik **Refresh**.",
         "3. Pilih semua karya, lalu centang **Created using generative AI tools**. Ini wajib dan tidak bisa lewat CSV.",
         "4. Isi per karya sesuai tabel di bawah, periksa sekali lagi dengan mata sendiri, lalu klik **Submit**.", "",
         "Bahasa judul dan keyword di portal harus **English**.", "",
         "| File | Jenis di portal | People and Property are fictional | Catatan |", "|---|---|---|---|"]
    for it in lolos:
        j = media.JENIS[it["jenis"]]
        cat = [j["catatan"]] if j["catatan"] else []
        cat += [m for lv, m in hasil[it["id"]] if lv == PERIKSA]
        L.append("| %s | %s | %s | %s |" % ("%s/%s" % (os.path.splitext(ada[it["id"]])[1][1:].lower(), os.path.basename(ada[it["id"]])), j["portal"],
                                            "Centang" if it.get("orang_atau_properti_fiktif") else "Tidak perlu", "; ".join(cat) or "-"))
    L += ["", "**Info:** " + "; ".join(info) + ". " + BATAS_ADOBE, "",
          "Setelah ada kabar dari Adobe, beri tahu Claude karya mana yang diterima, ditolak (beserta alasannya), atau terjual.",
          "Catatan itu dipakai untuk memilih konsep berikutnya."]
    with open(os.path.join(out, "CARA-UPLOAD.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    os.makedirs(os.path.join(out, "pratinjau"))
    kartu = []
    for it in lolos:
        n = it["id"] + ".png"
        media.pratinjau(ada[it["id"]], os.path.join(out, "pratinjau", it["id"]), it, saja_utama=True)
        kartu.append('<figure><img src="pratinjau/%s" alt=""><figcaption><b>%s</b><br>%s<br><small>%s</small></figcaption></figure>' % (
            n, html.escape(it["judul"]), html.escape(it["pembeli"]), html.escape(", ".join(it["keyword"]))))
    with open(os.path.join(out, "pratinjau.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                "<title>Pratinjau batch</title><style>body{font:15px/1.5 system-ui,sans-serif;margin:24px;background:#f4f4f2;color:#222}"
                "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(420px,100%),1fr));gap:20px}figure{margin:0;background:#fff;"
                "border:1px solid #ddd}img{width:100%;display:block}figcaption{padding:12px}small{color:#666}</style><main>"
                + "".join(kartu) + "</main></html>")


def cmd_catat(r, a):
    rows = r.porto()
    ids = set(a.id)
    kena = [x for x in rows if x["id"] in ids or x["file"] in ids or x["batch"] in ids]
    if not kena:
        sys.exit("Tidak ada karya yang cocok di portfolio.csv")
    if a.hasil == "ditolak" and not a.alasan:
        sys.exit("Isi --alasan sesuai alasan dari Adobe, misalnya: similar content, quality issues")
    if a.hasil in ("latihan", "siap", "diunggah"):  # menyebut nama batch tidak boleh menghapus keputusan Adobe yang sudah tercatat
        kena = [x for x in kena if x["status"] not in ("diterima", "ditolak") or x["id"] in ids or x["file"] in ids]
    if a.hasil == "latihan":
        kena = [x for x in kena if x["status"] != "diunggah" or x["id"] in ids or x["file"] in ids]
    if a.hasil == "diunggah":
        lewat = [x["id"] for x in kena if x["status"] == "latihan" and not (x["id"] in ids or x["file"] in ids)]
        kena = [x for x in kena if x["id"] not in lewat]
        if lewat:
            print("Tetap latihan: %s. Bila ini juga diunggah, sebutkan id-nya." % ", ".join(lewat))
    hari = dt.date.today().isoformat()
    for x in kena:
        if a.hasil == "terjual":
            x["terjual"] = str(int(x["terjual"] or 0) + a.jumlah)
            continue
        x["status"], x["alasan"] = a.hasil, a.alasan or ""
        if a.hasil == "diunggah":
            x["tgl_unggah"], x["tgl_putusan"] = hari, ""
        elif a.hasil in ("diterima", "ditolak"):
            x["tgl_unggah"], x["tgl_putusan"] = x["tgl_unggah"] or x["tanggal"], hari
        else:
            x["tgl_unggah"] = x["tgl_putusan"] = ""
    r.simpan_porto(rows)
    r.cadangkan()
    print("%d karya dicatat: %s" % (len(kena), a.hasil))
    if a.hasil == "latihan":
        for b in sorted({x["batch"] for x in kena if os.path.isdir(os.path.join(r.root, "siap-upload", x["batch"]))}):
            print("Paket siap-upload/%s dibuat sebelum ini dan masih memuatnya. Bila batch itu masih punya karya siap, jalankan paket lagi." % b)
    if a.hasil == "ditolak":
        print("Lihat lagi karyanya, cari penyebabnya, lalu catat dengan: pelajaran \"...\" --kriteria penolakan --dari <id>")
        print("Bila penyebabnya kualitas dan bisa diperbaiki: revisi <id> <id_baru>" if not BUKAN_REVISI.search(a.alasan)
              else "Penolakan jenis ini tidak bisa dibereskan dengan revisi; buat konsep baru.")


def cmd_revisi(r, a):
    """Siapkan batch berisi salinan karya yang ditolak, dengan nama baru, untuk diperbaiki."""
    rows = r.porto()
    o = next((x for x in rows if x["id"] == a.lama), None)
    if not o:
        sys.exit("Tidak ada di portfolio.csv: " + a.lama)
    asal, it = os.path.join(r.root, "batch", o["batch"]), {"id": a.baru, "revisi_dari": a.lama}
    salah = cek_id(it, muat_terlarang()) + cek_revisi(it, rows, {}, asal)
    if a.baru in {x["id"] for x in rows}:
        salah.append((GAGAL, "id baru sudah dipakai"))
    if any(lv == GAGAL for lv, _ in salah):
        sys.exit("Tidak bisa direvisi: " + "; ".join(m for lv, m in salah if lv == GAGAL))
    for _, m in salah:
        print(m)
    f = os.path.join(asal, "brief.json")
    brief = next((x for x in baca_json(f)["karya"] if x["id"] == a.lama), None) if os.path.exists(f) else None
    if not brief or not os.path.exists(berkas_skrip(asal, a.lama)):
        sys.exit("Brief atau skrip gambar %s tidak ada lagi di %s" % (a.lama, asal))
    it = {**brief, **it}
    d = os.path.join(r.root, "batch", "%s-revisi-%s" % (dt.date.today().isoformat(), a.baru))
    os.makedirs(os.path.join(d, "gambar"))
    shutil.copy2(berkas_skrip(asal, a.lama), berkas_skrip(d, a.baru))
    tulis_json(os.path.join(d, "brief.json"), {"karya": [it]})
    print("Batch revisi: %s\nAlasan penolakan: %s\nPerbaiki penyebab itu di %s, lalu ikuti alur biasa mulai dari gambar." % (d, o["alasan"], berkas_skrip(d, a.baru)))


def main(argv):
    ap = argparse.ArgumentParser(prog="mstock", description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=os.environ.get("MSTOCK_DIR"), help="ruang kerja (default: yang terdaftar di komputer ini)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("mulai", help="buat ruang kerja di folder ini, sekali per komputer")
    p.add_argument("--pindah", action="store_true", help="ganti ruang kerja yang sudah terdaftar"); p.set_defaults(f=cmd_mulai)
    sp.add_parser("status", help="riwayat, info unggah, tema terpakai, dan pelajaran").set_defaults(f=cmd_status)
    p = sp.add_parser("kalender", help="acara yang jendela unggahnya terbuka")
    p.add_argument("--tanggal"); p.set_defaults(f=cmd_kalender)
    for n, f, h in (("cek-brief", cmd_cek_brief, "periksa konsep dan metadata sebelum produksi"),
                    ("cek", cmd_cek, "periksa karya jadi"), ("paket", cmd_paket, "buat folder siap unggah")):
        p = sp.add_parser(n, help=h); p.add_argument("batch"); p.set_defaults(f=f)
    p = sp.add_parser("gambar", help="jalankan skrip gambar lalu buat pratinjaunya")
    p.add_argument("batch"); p.add_argument("id", nargs="*")
    p.add_argument("--final", action="store_true", help="ukuran penuh (hanya berpengaruh di Blender)"); p.set_defaults(f=cmd_gambar)
    p = sp.add_parser("pratinjau", help="buat ulang pratinjau tanpa menggambar")
    p.add_argument("batch"); p.add_argument("id", nargs="*"); p.set_defaults(f=cmd_pratinjau)
    p = sp.add_parser("ulas", help="catat satu putaran kritik visual")
    p.add_argument("batch"); p.add_argument("id")
    p.add_argument("--nilai", required=True, help=",".join(k + "=1-5" for k in media.KRITERIA))
    p.add_argument("--catatan", required=True); p.set_defaults(f=cmd_ulas)
    p = sp.add_parser("setuju", help="catat persetujuan pengguna atas draf")
    p.add_argument("batch"); p.add_argument("id", nargs="+")
    p.add_argument("--kata", required=True, help="jawaban pengguna, apa adanya"); p.set_defaults(f=cmd_setuju)
    p = sp.add_parser("revisi", help="siapkan perbaikan karya yang ditolak karena kualitas")
    p.add_argument("lama"); p.add_argument("baru"); p.set_defaults(f=cmd_revisi)
    p = sp.add_parser("bersama", help="simpan riwayat dan cadangan di folder OneDrive/Google Drive")
    p.add_argument("folder"); p.set_defaults(f=cmd_bersama)
    p = sp.add_parser("gabung", help="baca riwayat-<laptop>.json dari laptop lain")
    p.add_argument("berkas"); p.set_defaults(f=cmd_gabung)
    p = sp.add_parser("pelajaran", help="lihat, catat, atau hapus aturan dari kesalahan sebelumnya")
    p.add_argument("aturan", nargs="?"); p.add_argument("--dari", help="id karya asalnya")
    p.add_argument("--kriteria", default="umum", choices=media.KRITERIA + ["konsep", "metadata", "penolakan", "umum"])
    p.add_argument("--hapus", type=int, metavar="NOMOR"); p.set_defaults(f=cmd_pelajaran)
    sp.add_parser("tes", help="periksa apakah komputer ini siap dipakai").set_defaults(f=cmd_tes)
    p = sp.add_parser("catat", help="catat hasil dari Adobe")
    p.add_argument("hasil", choices=["latihan", "siap", "diunggah", "diterima", "ditolak", "terjual"])
    p.add_argument("id", nargs="+", help="id, nama file, atau nama batch")
    p.add_argument("--alasan"); p.add_argument("--jumlah", type=int, default=1); p.set_defaults(f=cmd_catat)
    a = ap.parse_args(argv)
    if a.f in (cmd_mulai, cmd_tes, cmd_kalender):  # bisa jalan sebelum ada ruang kerja
        return a.f(None, a) or 0
    r, catatan = cari_ruang(a.dir)
    if catatan:
        print(catatan)
    return a.f(r, a) or 0


if __name__ == "__main__":
    for aliran in (sys.stdout, sys.stderr):
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(errors="replace")  # terminal Windows bisa menolak huruf non-ASCII
    # Di dalam Blender, argumen skrip ada setelah "--".
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))
