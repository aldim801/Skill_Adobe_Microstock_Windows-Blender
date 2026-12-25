"""kembar: menemukan karya yang terlalu mirip, walaupun digeser, diperkecil, dipotong, diputar, dibalik, atau diganti warna.

File ini sama persis di kedua skill. Hanya memakai pustaka standar Python 3.9+.

Dua jejak disimpan per karya:
- rupa: gambar abu-abu kecil. Dibandingkan pada ribuan posisi, ukuran, dan putaran, jadi menggeser gambar tidak meloloskannya.
- kode: potongan khas dari skrip gambarnya. Menangkap adegan yang sama dengan susunan atau sudut kamera lain.
"""
import base64
import functools
import hashlib
import math
import re

N = 48  # sisi terpanjang gambar abu-abu
T = 16  # titik banding per sisi terpanjang
RATA = 7  # beda terang yang dianggap datar (0..255)


# ---------------------------------------------------------------- rupa

def buat_rupa(w, h, px):
    """px: kecerahan 0..255 sebanyak w x h, sisi terpanjang N."""
    return {"w": w, "h": h, "px": base64.b64encode(bytes(max(0, min(255, round(v))) for v in px)).decode()}


def _letak(w, h, cermin, u, a, gx, gy):
    """Letak titik banding di gambar w x h untuk satu kombinasi cermin, ukuran, putaran, dan geseran. -1 = di luar gambar."""
    s, tengah = N / T, (T - 1) / 2
    c, d = math.cos(math.radians(a)) * u * s, math.sin(math.radians(a)) * u * s
    ox, oy, out = w / 2 + gx, h / 2 + gy, []
    for j in range(T):
        y = j - tengah
        for i in range(T):
            x = (i - tengah) * cermin
            px, py = math.floor(ox + x * c - y * d), math.floor(oy + x * d + y * c)
            out.append(py * w + px if 0 <= px < w and 0 <= py < h else -1)
    return out


@functools.lru_cache(maxsize=None)
def _varian(w, h):
    """Kombinasi kasar yang dicoba untuk setiap gambar; yang terbaik dihaluskan di mirip_rupa."""
    out = []
    for cermin in (1, -1):
        for u in (.64, .76, .88, 1.0, 1.15, 1.32, 1.52):
            for a in (0, -9, 9, 90, 180, 270):
                m = 3 if a in (0, 90, 180, 270) else 2
                for gy in range(-m, m + 1):
                    for gx in range(-m, m + 1):
                        p = (cermin, u, a, gx * 2.4, gy * 2.4)
                        idx = _letak(w, h, *p)
                        if sum(q >= 0 for q in idx) >= .45 * min(w * h * (T / N) ** 2, T * T):
                            out.append((p, idx))
    return out


def _halus(w, h, px):
    """Rata-rata 3 x 3 supaya pergeseran kecil tidak mengubah hasil."""
    p = [px[max(0, y) * w:max(0, y) * w + w] for y in range(h)]
    out = []
    for y in range(h):
        a, b, c = p[max(0, y - 1)], p[y], p[min(h - 1, y + 1)]
        k = [a[x] + b[x] + c[x] for x in range(w)]
        out += [(k[max(0, x - 1)] + k[x] + k[min(w - 1, x + 1)]) / 9 for x in range(w)]
    return out


KOSONG = 1e5
# Pasangan titik bertetangga: mendatar, tegak, dan miring.
_PASANG = [(j * T + i, (j + dy) * T + i + dx) for j in range(T) for i in range(T) for dx, dy in ((1, 0), (0, 1), (1, 1)) if i + dx < T and j + dy < T]
_SEMUA = (1 << len(_PASANG)) - 1


def _tanda(g, idx):
    """(naik, turun, sah) sebagai bilangan bit: arah terang-gelap di tiap pasangan titik. Tidak peduli warna."""
    v = [g[q] if q >= 0 else KOSONG for q in idx]
    d = [v[a] - v[b] for a, b in _PASANG]
    # Titik di luar gambar bernilai KOSONG, jadi selisihnya raksasa atau persis nol.
    sah = ["0" if x > 9e3 or x < -9e3 or v[a] == KOSONG else "1" for x, (a, _) in zip(d, _PASANG)] if KOSONG in v else None
    if sah:
        d = [x if s == "1" else 0 for x, s in zip(d, sah)]
    return (int("".join(["1" if x > RATA else "0" for x in d]), 2), int("".join(["1" if x < -RATA else "0" for x in d]), 2),
            int("".join(sah), 2) if sah else _SEMUA)


def _hit(x):
    return bin(x).count("1")


class Rupa:
    """Satu gambar yang siap dibandingkan. Varian dihitung sekali, lalu dipakai untuk semua karya lama."""
    def __init__(self, r):
        self.w, self.h = r["w"], r["h"]
        self.g = _halus(self.w, self.h, list(base64.b64decode(r["px"])))

    def tanda(self, p):
        return _tanda(self.g, _letak(self.w, self.h, *p))

    @functools.cached_property
    def dasar(self):
        return self.tanda((1, 1.0, 0, 0, 0))

    @functools.cached_property
    def varian(self):
        return [(p, _tanda(self.g, idx)) for p, idx in _varian(self.w, self.h)]


def _cocok(a, b, isi):
    (n1, t1, s1), (n2, t2, s2) = a, b
    sah = s1 & s2
    aktif = _hit((n1 | t1 | n2 | t2) & sah)
    if aktif < 40 or _hit((n2 | t2) & sah) < .5 * isi:
        return 0.0
    return _hit(((n1 & n2) | (t1 & t2)) & sah) / aktif


def mirip_rupa(baru, lama):
    """0..1: kecocokan terbaik gambar baru dengan gambar lama pada semua geseran, ukuran, putaran, dan cermin."""
    dasar = lama.dasar
    isi = _hit(dasar[0] | dasar[1])
    nilai = sorted(((_cocok(t, dasar, isi), p) for p, t in baru.varian), reverse=True)[:3]
    terbaik = nilai[0][0] if nilai else 0.0
    if terbaik < .45:
        return terbaik
    for v, p in nilai:  # haluskan: langkah makin kecil di sekitar tiga calon terbaik
        for k in (1.0, .5, .25):
            maju = True
            while maju:
                maju = False
                c, u, a, x, y = p
                for q in ((c, u, a, x + 1.6 * k, y), (c, u, a, x - 1.6 * k, y), (c, u, a, x, y + 1.6 * k), (c, u, a, x, y - 1.6 * k),
                          (c, u * (1 + .08 * k), a, x, y), (c, u / (1 + .08 * k), a, x, y), (c, u, a + 5 * k, x, y), (c, u, a - 5 * k, x, y)):
                    n = _cocok(baru.tanda(q), dasar, isi) if .5 < q[1] < 1.8 else 0
                    if n > v:
                        v, p, maju = n, q, True
        terbaik = max(terbaik, v)
    return terbaik


# ---------------------------------------------------------------- kode

def buat_kode(teks, k=128, n=7):
    """Jejak skrip gambar: potongan 7 kata, disimpan k yang terkecil. Komentar dan spasi diabaikan."""
    teks = re.sub(r"(?m)^\s*#.*$|(?<=\s)#\s.*$", "", teks)
    kata = re.findall(r"[A-Za-z_]\w*|\d+\.?\d*|\.\d+|[^\s\w]", teks)
    pot = {" ".join(kata[i:i + n]) for i in range(max(0, len(kata) - n + 1))}
    return sorted(int(hashlib.md5(p.encode()).hexdigest()[:8], 16) for p in pot)[:k]


def mirip_kode(a, b):
    """0..1: perkiraan bagian skrip yang sama."""
    if len(a) < 30 or len(b) < 30:
        return 0.0
    k = min(len(a), len(b))
    gabung = sorted(set(a) | set(b))[:k]
    return len(set(gabung) & set(a) & set(b)) / k
