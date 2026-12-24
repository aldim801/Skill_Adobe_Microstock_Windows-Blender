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
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import media  # noqa: E402

REF = os.path.join(os.path.dirname(HERE), "references")
GAGAL, PERIKSA, OK = "GAGAL", "PERIKSA", "OK"

# Kuota 10 per laptop: dua laptop dengan satu akun Adobe = 20 per minggu, batas atas hasil riset.
CONFIG = {
    "kuota_mingguan": 10,
    "maks_variasi_per_konsep": 2,
    "mirip_gagal": 0.80,
    "mirip_periksa": 0.62,
    "min_putaran_ulasan": 2,
    "min_nilai_ulasan": 4,
    "rem_aktif": True,
}
KOLOM = ["id", "batch", "tanggal", "konsep", "jenis", "judul", "keyword", "kategori",
         "file", "status", "alasan", "terjual", "subjek", "siluet", "warna_utama", "komposisi"]
STATUS = ["siap", "diunggah", "diterima", "ditolak"]
KATEGORI = {1: "Animals", 2: "Buildings and Architecture", 3: "Business", 4: "Drinks",
            5: "The Environment", 6: "States of Mind", 7: "Food", 8: "Graphic Resources",
            9: "Hobbies and Leisure", 10: "Industry", 11: "Landscapes", 12: "Lifestyle",
            13: "People", 14: "Plants and Flowers", 15: "Culture and Religion", 16: "Science",
            17: "Social Issues", 18: "Sports", 19: "Technology", 20: "Transport", 21: "Travel"}


# ---------------------------------------------------------------- penyimpanan

class Ruang:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.f_config = os.path.join(self.root, "config.json")
        self.f_porto = os.path.join(self.root, "portfolio.csv")
        self.f_sidik = os.path.join(self.root, "sidik.json")
        self.f_pelajaran = os.path.join(self.root, "pelajaran.json")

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
            c.update(baca_json(self.f_config))
        return c

    def porto(self):
        if not os.path.exists(self.f_porto):
            return []
        with open(self.f_porto, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def simpan_porto(self, rows):
        with open(self.f_porto, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, KOLOM)
            w.writeheader()
            w.writerows(rows)

    def sidik(self):
        return baca_json(self.f_sidik) if os.path.exists(self.f_sidik) else {}

    def pelajaran(self):
        return baca_json(self.f_pelajaran) if os.path.exists(self.f_pelajaran) else []

    def batch(self, nama):
        d = nama if os.path.isdir(nama) else os.path.join(self.root, "batch", nama)
        if not os.path.exists(os.path.join(d, "brief.json")):
            sys.exit("brief.json tidak ditemukan di " + d)
        return d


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


def cek_id(it):
    id_ = it.get("id", "")
    panjang = len(id_) + max(len(e) for e in media.EKSTENSI)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", id_) or panjang > 30:
        return [(GAGAL, "id harus huruf kecil/angka/_/- dan nama file maks. 30 karakter (sekarang %d)" % panjang)]
    return []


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


def ciri_sama(x, y):
    """Dari empat ciri (tema, siluet, warna utama, komposisi), mana saja yang sama di kedua karya."""
    sama = lambda f, batas: jaccard(kata(x.get(f) or ""), kata(y.get(f) or "")) > batas
    out = []
    if x["konsep"].lower() == y["konsep"].lower() or sama("subjek", .5):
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


# ---------------------------------------------------------------- kuota dan rem

def minggu_ini(rows, hari=None):
    y, w, _ = (hari or dt.date.today()).isocalendar()[:3]
    n = 0
    for r in rows:
        try:
            if tuple(dt.date.fromisoformat(r["tanggal"]).isocalendar()[:2]) == (y, w):
                n += 1
        except ValueError:
            pass
    return n


def rem(rows):
    putus = [r for r in rows if r["status"] in ("diterima", "ditolak")][-20:]
    tolak = [r for r in putus if r["status"] == "ditolak"]
    if len(putus) >= 8 and len(tolak) / len(putus) > 0.5:
        alasan = {}
        for r in tolak:
            alasan[r["alasan"] or "tanpa alasan"] = alasan.get(r["alasan"] or "tanpa alasan", 0) + 1
        return "%d dari %d karya terakhir ditolak (%s)" % (
            len(tolak), len(putus), ", ".join("%s: %d" % x for x in sorted(alasan.items(), key=lambda x: -x[1])))
    return None


def cek_kapasitas(items, rows, cfg):
    """Kuota dan rem hanya berlaku untuk karya yang belum tercatat."""
    baru = [i for i in items if i["id"] not in {x["id"] for x in rows}]
    sisa = max(0, cfg["kuota_mingguan"] - minggu_ini(rows))
    out = []
    if len(baru) > sisa:
        out.append((GAGAL, "%d karya baru, sisa kuota minggu ini %d" % (len(baru), sisa)))
    if baru and cfg["rem_aktif"] and rem(rows):
        out.append((GAGAL, "produksi direm: " + rem(rows) + ". Bahas penyebabnya dengan pengguna dulu"))
    return out


# ---------------------------------------------------------------- kemiripan

def sidik_gambar(px, n=17):
    """Tanda arah terang-gelap pada kisi n x n. Tidak peduli warna, jadi ganti warna tetap terdeteksi."""
    out = []
    for y in range(n):
        for x in range(n):
            for dx, dy in ((1, 0), (0, 1)):
                if x + dx < n and y + dy < n:
                    d = px[y * n + x] - px[(y + dy) * n + x + dx]
                    out.append("0" if abs(d) < 5 else ("1" if d > 0 else "2"))
    return "".join(out)


def mirip(a, b):
    aktif = [(x, y) for x, y in zip(a, b) if x != "0" or y != "0"]
    return sum(x == y for x, y in aktif) / len(aktif) if aktif else 1.0


def hitung_sidik(path):
    n = 17
    px = media.abu(path, n, n)
    balik = [px[y * n + (n - 1 - x)] for y in range(n) for x in range(n)]
    return {"asli": sidik_gambar(px), "balik": sidik_gambar(balik)}


def cek_mirip(id_, s, semua, cfg):
    out = []
    for o, so in semua.items():
        if o == id_:
            continue
        a, b = mirip(s["asli"], so["asli"]), mirip(s["balik"], so["asli"])
        v, ket = (a, "") if a >= b else (b, " (dalam posisi terbalik)")
        if v >= cfg["mirip_gagal"]:
            out.append((GAGAL, "%.0f%% mirip dengan %s%s" % (v * 100, o, ket)))
        elif v >= cfg["mirip_periksa"]:
            out.append((PERIKSA, "%.0f%% mirip dengan %s%s; pastikan konsepnya beda" % (v * 100, o, ket)))
    return out


# ---------------------------------------------------------------- perintah

def tampil(judul, hasil):
    buruk = [h for h in hasil if h[0] != OK]
    level = GAGAL if any(h[0] == GAGAL for h in hasil) else (PERIKSA if buruk else OK)
    print("[%s] %s" % (level, judul))
    for lv, m in buruk:
        print("    %-7s %s" % (lv, m))
    return level


def cmd_status(r, a):
    rows, cfg = r.porto(), r.config
    n = minggu_ini(rows)
    print("Ruang kerja : " + r.root)
    print("Kuota minggu: %d dari %d terpakai, sisa %d" % (n, cfg["kuota_mingguan"], max(0, cfg["kuota_mingguan"] - n)))
    hit = {s: sum(x["status"] == s for x in rows) for s in STATUS}
    print("Portofolio  : %d karya (%s)" % (len(rows), ", ".join("%s %d" % x for x in hit.items())))
    laku = sorted((x for x in rows if x["terjual"] not in ("", "0")), key=lambda x: -int(x["terjual"]))
    for x in laku[:5]:
        print("  terjual %3s  %s [%s]" % (x["terjual"], x["judul"], x["konsep"]))
    if rem(rows):
        print("REM         : " + rem(rows))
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
        f = os.path.join(r.root, ".tes")
        with open(f, "w") as h:
            h.write("ok")
        os.remove(f)
        hasil.append((OK, "folder kerja bisa ditulis: " + r.root))
    except OSError as e:
        hasil.append((GAGAL, "folder kerja tidak bisa ditulis: %s" % e))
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
           ("Independence Day (US)", D(y, 7, 4), 0), ("Back to School", D(y, 8, 20), 0),
           ("International Day of Older Persons", D(y, 10, 1), 0), ("World Mental Health Day", D(y, 10, 10), 0),
           ("Halloween", D(y, 10, 31), 0), ("Thanksgiving (US)", ke(11, 3, 4), 0),
           ("Black Friday", ke(11, 3, 4) + dt.timedelta(1), 0), ("Christmas", D(y, 12, 25), 0)]
    bulan = {2027: (("Lunar New Year", (2, 6)), ("Eid al-Fitr", (3, 10)), ("Diwali", (10, 29))),
             2028: (("Lunar New Year", (1, 26)), ("Eid al-Fitr", (2, 27)), ("Diwali", (10, 17))),
             2029: (("Lunar New Year", (2, 13)), ("Eid al-Fitr", (2, 15)), ("Diwali", (11, 5)))}
    return out + [(n, D(y, *t), 1) for n, t in bulan.get(y, ())]


def cmd_cek_brief(r, a):
    """Tolak konsep yang bermasalah sebelum waktu habis untuk menggambarnya."""
    d = r.batch(a.batch)
    items, rows, cfg = baca_json(os.path.join(d, "brief.json"))["karya"], r.porto(), r.config
    terlarang, lama = muat_terlarang(), ringkas_porto(rows)
    gagal = 0
    umum = []
    umum += cek_kapasitas(items, rows, cfg)
    if len({i["id"] for i in items}) != len(items):
        umum.append((GAGAL, "ada id yang dobel"))
    konsep = {}
    for k in [i["konsep"].lower() for i in items] + [x["konsep"].lower() for x in lama if x["id"] not in {i["id"] for i in items}]:
        konsep[k] = konsep.get(k, 0) + 1
    for k, n in konsep.items():
        if n > cfg["maks_variasi_per_konsep"] and k in {i["konsep"].lower() for i in items}:
            umum.append((GAGAL, "konsep '%s' sudah %d karya (maks. %d)" % (k, n, cfg["maks_variasi_per_konsep"])))
    gagal += tampil("Batch " + os.path.basename(d.rstrip("/\\")), umum) == GAGAL
    for it in items:
        h = cek_id(it)
        for f in ("konsep", "pembeli", "pemakaian", "subjek", "siluet", "komposisi"):
            if len(str(it.get(f, "")).strip()) < 4:
                h.append((GAGAL, "isian '%s' kosong" % f))
        if it.get("jenis") not in media.JENIS:
            h.append((GAGAL, "jenis harus salah satu dari: " + ", ".join(media.JENIS)))
        lain = lama + [x for x in items if x is not it]
        h += cek_ciri(it) + cek_beda(it, lain) + cek_meta(it, terlarang) + cek_metadata_kembar(it, lain)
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
        f = os.path.join(d, "gambar", id_ + ".py")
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
    f = os.path.join(d, "ulasan.json")
    u = baca_json(f) if os.path.exists(f) else {}
    u.setdefault(a.id, []).append({"putaran": len(u.get(a.id, [])) + 1, "sha": sha(p), "nilai": nilai, "catatan": a.catatan})
    tulis_json(f, u)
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
        out.append((GAGAL, "baru %d putaran kritik visual (minimal %d)" % (len(u), cfg["min_putaran_ulasan"])))
    if u:
        lemah = [k for k, v in u[-1]["nilai"].items() if v < cfg["min_nilai_ulasan"]]
        if u[-1]["sha"] != sha(p):
            out.append((GAGAL, "file berubah sejak kritik terakhir; lihat dan nilai ulang"))
        elif lemah:
            out.append((GAGAL, "nilai masih di bawah %d: %s" % (cfg["min_nilai_ulasan"], ", ".join(lemah))))
    return out


def periksa_batch(r, d):
    items, rows, cfg = baca_json(os.path.join(d, "brief.json"))["karya"], r.porto(), r.config
    terlarang, lama = muat_terlarang(), ringkas_porto(rows)
    semua = r.sidik()
    ada = {it["id"]: berkas_karya(d, it["id"]) for it in items}
    for id_, p in ada.items():
        if p:
            semua[id_] = hitung_sidik(p)
    hasil = {}
    for it in items:
        p = ada[it["id"]]
        lain = lama + [x for x in items if x is not it]
        h = cek_id(it) + cek_beda(it, lain) + cek_meta(it, terlarang) + cek_metadata_kembar(it, lain)
        if not p:
            h.append((GAGAL, "file karya belum ada"))
        else:
            h += media.periksa(p, it) + cek_mirip(it["id"], semua[it["id"]], semua, cfg) + cek_ulasan(d, it["id"], p, cfg)
        hasil[it["id"]] = h
    return items, ada, hasil, semua


def cmd_cek(r, a):
    items, ada, hasil, _ = periksa_batch(r, r.batch(a.batch))
    lv = [tampil("%s: %s" % (it["id"], it["judul"]), hasil[it["id"]]) for it in items]
    print("%d lolos, %d perlu dilihat, %d gagal" % (lv.count(OK), lv.count(PERIKSA), lv.count(GAGAL)))
    return 1 if GAGAL in lv else 0


def per_format(items, ada):
    """{'svg'|'jpg'|'png': [karya]}. Tiap format punya folder dan CSV sendiri di paket siap unggah."""
    out = {}
    for it in items:
        out.setdefault(os.path.splitext(ada[it["id"]])[1][1:].lower(), []).append(it)
    return out


def cmd_paket(r, a):
    d = r.batch(a.batch)
    nama = os.path.basename(os.path.abspath(d))
    items, ada, hasil, semua = periksa_batch(r, d)
    lolos = []
    for it in items:
        if tampil("%s: %s" % (it["id"], it["judul"]), hasil[it["id"]]) != GAGAL:
            lolos.append(it)
    if not lolos:
        print("Tidak ada karya yang lolos, paket tidak dibuat.")
        return 1
    rows = r.porto()
    lama = {x["id"]: x for x in rows}
    penuh = cek_kapasitas(lolos, rows, r.config)
    if penuh:
        tampil("Paket tidak dibuat", penuh)
        return 1
    out = os.path.join(r.root, "siap-upload", nama)
    if os.path.isdir(out):
        shutil.rmtree(out)  # folder hasil perintah ini sendiri, selalu bisa dibuat ulang dari batch/
    for fmt, isi in per_format(lolos, ada).items():
        os.makedirs(os.path.join(out, fmt))
        with open(os.path.join(out, fmt, "metadata_%s.csv" % fmt), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
            for it in isi:
                shutil.copy2(ada[it["id"]], os.path.join(out, fmt))
                w.writerow([os.path.basename(ada[it["id"]]), it["judul"], ", ".join(it["keyword"]), it["kategori"], ""])
    sidik = r.sidik()
    for it in lolos:
        sidik[it["id"]] = semua[it["id"]]
        if it["id"] not in lama:
            rows.append({"id": it["id"], "batch": nama, "tanggal": dt.date.today().isoformat(), "status": "siap",
                         "alasan": "", "terjual": "0"})
        x = next(q for q in rows if q["id"] == it["id"])
        x.update(konsep=it["konsep"], jenis=it["jenis"], judul=it["judul"], keyword="|".join(it["keyword"]),
                 kategori=it["kategori"], file=os.path.basename(ada[it["id"]]),
                 **{f: it.get(f, "") for f in ("subjek", "siluet", "warna_utama", "komposisi")})
    r.simpan_porto(rows)
    tulis_json(r.f_sidik, sidik)
    tulis_panduan(out, d, lolos, ada, hasil)
    print("\nPaket siap: %s (%d karya)" % (out, len(lolos)))
    print("Lihat pratinjau.html, lalu ikuti CARA-UPLOAD.md")
    return 0


def tulis_panduan(out, d, lolos, ada, hasil):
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
    L += ["", "Setelah ada kabar dari Adobe, beri tahu Claude karya mana yang diterima, ditolak (beserta alasannya), atau terjual.",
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
    for x in kena:
        if a.hasil == "terjual":
            x["terjual"] = str(int(x["terjual"] or 0) + a.jumlah)
        else:
            x["status"], x["alasan"] = a.hasil, a.alasan or ""
    r.simpan_porto(rows)
    print("%d karya dicatat: %s" % (len(kena), a.hasil))
    if a.hasil == "ditolak":
        print("Lihat lagi karyanya, cari penyebabnya, lalu catat dengan: pelajaran \"...\" --kriteria penolakan --dari <id>")
    if rem(rows):
        print("REM: " + rem(rows))


def main(argv):
    ap = argparse.ArgumentParser(prog="mstock", description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=os.environ.get("MSTOCK_DIR", "produksi"), help="ruang kerja (default: ./produksi)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("status", help="kuota, portofolio, dan rem produksi").set_defaults(f=cmd_status)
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
    p = sp.add_parser("pelajaran", help="lihat, catat, atau hapus aturan dari kesalahan sebelumnya")
    p.add_argument("aturan", nargs="?"); p.add_argument("--dari", help="id karya asalnya")
    p.add_argument("--kriteria", default="umum", choices=media.KRITERIA + ["konsep", "metadata", "penolakan", "umum"])
    p.add_argument("--hapus", type=int, metavar="NOMOR"); p.set_defaults(f=cmd_pelajaran)
    sp.add_parser("tes", help="periksa apakah komputer ini siap dipakai").set_defaults(f=cmd_tes)
    p = sp.add_parser("catat", help="catat hasil dari Adobe")
    p.add_argument("hasil", choices=["diunggah", "diterima", "ditolak", "terjual"])
    p.add_argument("id", nargs="+", help="id, nama file, atau nama batch")
    p.add_argument("--alasan"); p.add_argument("--jumlah", type=int, default=1); p.set_defaults(f=cmd_catat)
    a = ap.parse_args(argv)
    r = Ruang(a.dir)
    r.siapkan()
    return a.f(r, a) or 0


if __name__ == "__main__":
    for aliran in (sys.stdout, sys.stderr):
        if hasattr(aliran, "reconfigure"):
            aliran.reconfigure(errors="replace")  # terminal Windows bisa menolak huruf non-ASCII
    # Di dalam Blender, argumen skrip ada setelah "--".
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))
