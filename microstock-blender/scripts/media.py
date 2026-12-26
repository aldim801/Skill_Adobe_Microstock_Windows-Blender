"""Bagian khusus Blender: baca hasil render, pratinjau, dan aturan teknis JPEG/PNG Adobe Stock."""
import hashlib
import json
import os
import tempfile

try:
    import numpy as np
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit("Jalankan lewat ms.cmd (Windows) atau ms.sh; skrip ini memakai Python milik Blender.")

import blkit
import kembar
from blkit import baca_gambar, tulis_png

EKSTENSI = [".jpg", ".png"]
JENIS = {
    "adegan3d": {"portal": "Illustrations", "catatan": "pilih Photos bila hasilnya tampak seperti foto kamera", "detail": True},
    "latar3d": {"portal": "Illustrations", "catatan": ""},
    "objek3d": {"portal": "Illustrations", "catatan": "PNG transparan", "detail": True},
}
KRITERIA = ["fokus", "bentuk", "bahan", "cahaya", "komposisi", "kerapian", "guna"]


def _alas(a, warna):
    """Tempelkan gambar transparan di atas warna polos."""
    al = a[..., 3:4]
    return a[..., :3] * al + np.array(warna, dtype=np.float32) * (1 - al)


def _kecilkan(a, k):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k, -1).mean(axis=(1, 3))


def rupa(path, n):
    """Gambar abu-abu kecil untuk cek kemiripan; sisi terpanjangnya n."""
    lum = _alas(baca_gambar(path), (1, 1, 1)) @ np.array([.299, .587, .114], dtype=np.float32) * 255
    H, W = lum.shape
    w, h = max(1, round(n * min(1, W / H))), max(1, round(n * min(1, H / W)))
    return kembar.buat_rupa(w, h, [float(lum[y * H // h:(y + 1) * H // h, x * W // w:(x + 1) * W // w].mean()) for y in range(h) for x in range(w)])


def lembar(gambar, out, sisi=700, sela=16):
    """Jajarkan beberapa pratinjau PNG dalam satu gambar."""
    kanvas = np.full((sisi, len(gambar) * sisi + (len(gambar) - 1) * sela, 3), .43, dtype=np.float32)
    for i, f in enumerate(gambar):
        a = _alas(baca_gambar(f), (1, 1, 1))
        k = max(a.shape[:2]) / sisi
        h, w = min(sisi, int(a.shape[0] / k)), min(sisi, int(a.shape[1] / k))
        y, x = (np.arange(h) * k).astype(int), (np.arange(w) * k).astype(int)
        y0, x0 = (sisi - h) // 2, i * (sisi + sela) + (sisi - w) // 2
        kanvas[y0:y0 + h, x0:x0 + w] = a[y][:, x]
    tulis_png(kanvas, out)


def cek_laporan(path, it):
    """Benda yang melayang, tenggelam, atau saling menembus saat render. Yang memang disengaja harus dijelaskan di brief."""
    f = os.path.join(os.path.dirname(os.path.dirname(path)), "pratinjau", os.path.basename(path)[:-4] + "_laporan.json")
    if not os.path.exists(f):
        return [("GAGAL", "laporan posisi benda belum ada; jalankan gambar lagi")]
    with open(f, encoding="utf-8") as h:
        lap = json.load(h)
    with open(path, "rb") as h:
        if lap["berkas"] != hashlib.sha256(h.read()).hexdigest()[:16]:
            return [("GAGAL", "laporan posisi benda bukan dari gambar ini; jalankan gambar lagi")]
    sengaja = {k: str(v) for k, v in (it.get("disengaja") or {}).items() if len(str(v).strip()) >= 10}
    return [("PERIKSA", "%s: %s (disengaja: %s)" % (b, m, sengaja[b])) if b in sengaja else
            ("GAGAL", '%s: %s. Perbaiki, atau bila memang disengaja isi "disengaja": {"%s": "alasannya"} di brief' % (b, m, b))
            for b, m in lap["peringatan"]]


def pratinjau(path, dasar, it, saja_utama=False):
    a = baca_gambar(path)
    sisi = max(a.shape[:2])
    besar = _kecilkan(a, max(1, round(sisi / 1600)))
    out = [(dasar + ".png", _alas(besar, (1, 1, 1)))]
    if not saja_utama:
        # Ukuran kecil = tampilan di halaman pencarian Adobe. Karya harus terbaca di sini.
        out.append((dasar + "_kecil.png", _alas(_kecilkan(a, max(1, round(sisi / 320))), (1, 1, 1))))
        if it["jenis"] == "objek3d":
            out.append((dasar + "_gelap.png", _alas(besar, (.12, .14, .2))))  # memperlihatkan sisa tepi putih
    for f, x in out:
        tulis_png(x, f)
    sudut = [dasar + "_sudut.png"] if not saja_utama and os.path.exists(dasar + "_sudut.png") else []  # dibuat blkit saat render
    return sudut + [f for f, _ in out]


def tes():
    """Versi Blender, perangkat render, dan satu render kecil yang diperiksa pikselnya."""
    out, v = [], bpy.app.version
    if v < (4, 2, 0):
        return [("GAGAL", "Blender %s terlalu lama; pasang 4.5 LTS" % bpy.app.version_string)]
    if v >= (5, 4, 0):
        out.append(("PERIKSA", "Blender %s lebih baru dari yang pernah diuji (4.5 dan 5.3); 4.5 LTS lebih aman" % bpy.app.version_string))
    else:
        out.append(("OK", "Blender " + bpy.app.version_string))
    print("Menguji render. Bila Blender berhenti tepat di sini, jalankan lagi dengan MSTOCK_CPU=1.", flush=True)
    a = blkit.Adegan((900, 900), latar="#CDE9EC")
    blkit.bola(1, (0, 0, 0), blkit.bahan("#E4694F", "plastik"))
    with tempfile.TemporaryDirectory() as t:
        a.simpan(os.path.join(t, "tes"), sudut=False)
        g = baca_gambar(os.path.join(t, "tes.jpg"))[..., :3]
    h, w = g.shape[:2]
    bola, latar = g[h // 2 - 9:h // 2 + 9, w // 2 - 9:w // 2 + 9].mean((0, 1)), g[:20, :20].mean((0, 1))
    if not (bola[0] > bola[2] + .2 and latar.min() > .5):
        out.append(("GAGAL", "hasil render salah warna atau kosong (bola %s, latar %s); coba MSTOCK_CPU=1" % (bola.round(2), latar.round(2))))
    elif a.perangkat:
        out.append(("OK", "render memakai GPU %s, %.0f detik" % (a.perangkat, a.lama)))
    else:
        out.append(("PERIKSA", "render memakai CPU, %.0f detik. Bila laptop ini punya kartu grafis, perbarui driver-nya; "
                               "tanpa GPU skill tetap jalan, hanya lebih lama" % a.lama))
    return out


def periksa(path, it):
    out = cek_laporan(path, it)
    g = lambda m: out.append(("GAGAL", m))
    p = lambda m: out.append(("PERIKSA", m))
    if os.path.getsize(path) > 45e6:
        g("file lebih dari 45 MB")
    png = path.endswith(".png")
    if png != (it["jenis"] == "objek3d"):
        g("jenis %s harus berupa %s" % (it["jenis"], "PNG transparan" if it["jenis"] == "objek3d" else "JPEG"))
    if os.path.exists(path[:-4] + (".jpg" if png else ".png")):
        g("karya yang sama ada sebagai JPEG dan PNG; Adobe hanya mau salah satu")
    a = baca_gambar(path)
    h, w = a.shape[:2]
    mp = w * h / 1e6
    if mp < 4:
        g("%d x %d = %.1f MP, masih draf; jalankan gambar dengan --final (minimal 4 MP)" % (w, h, mp))
    elif mp > 100:
        g("%.0f MP (maks. 100 MP)" % mp)
    al = a[..., 3]
    if png:
        if al.min() > .02:
            g("latar belum transparan")
        else:
            ys, xs = np.nonzero(al.max(axis=1) > .03)[0], np.nonzero(al.max(axis=0) > .03)[0]
            sisa = (xs[0] / w, 1 - (xs[-1] + 1) / w, ys[0] / h, 1 - (ys[-1] + 1) / h)
            if min(sisa) <= .001:
                g("benda menyentuh tepi gambar, kemungkinan terpotong")
            if min(sisa[0] + sisa[1], sisa[2] + sisa[3]) > .16:
                p("ruang kosong di sekeliling benda terlalu lebar; Adobe meminta potongan rapat")
    isi = a[..., :3][al > .5]
    if len(isi):
        lum = isi @ np.array([.2126, .7152, .0722], dtype=np.float32)
        putih, hitam = float((isi.min(axis=1) > .995).mean()), float((lum < .02).mean())
        if putih > .06:
            p("%.0f%% bidang putih polos tanpa detail; turunkan pajanan" % (putih * 100))
        if hitam > .35:
            p("%.0f%% bidang hampir hitam; pastikan memang disengaja" % (hitam * 100))
        if lum.std() < .05:
            p("kontras sangat rendah; gambar bisa tampak kusam di ukuran kecil")
    return out
