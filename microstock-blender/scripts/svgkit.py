"""svgkit: menggambar vektor bersih untuk microstock.

Semua hasil berupa path tertutup ber-fill (garis otomatis menjadi bentuk), tanpa transform, tanpa
transparansi, dan otomatis terpotong di tepi artboard. Koordinat: x ke kanan, y ke BAWAH, satuan px.
Sudut dalam derajat, searah jarum jam, 0 = kanan.
"""
import math
import os

UKURAN = {"lanskap": (4800, 3200), "persegi": (4000, 4000), "potret": (3200, 4800), "banner": (5600, 3150)}
EPS = 1e-6


# ------------------------------------------------------------------ warna

def _rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def _hex(v):
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(x))) for x in v)


def campur(a, b, t):
    """Campuran warna a ke b, t 0..1. Pengganti transparansi."""
    return _hex([x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))])


def terang(c, t=0.15):
    return campur(c, "#FFF6E5", t)


def gelap(c, t=0.18):
    """Bayangan condong ke biru tua, lebih hidup daripada dicampur hitam."""
    return campur(c, "#1B1F4B", t)


class Gradasi:
    """Gradasi linear. sudut 90 = dari atas (c1) ke bawah (c2). Boleh lebih dari dua warna."""
    def __init__(self, *warna, sudut=90):
        self.warna, self.sudut = warna, sudut

    def xml(self, id_):
        a = math.radians(self.sudut)
        x, y = math.cos(a) / 2, math.sin(a) / 2
        n = len(self.warna) - 1
        s = "".join('<stop offset="%.3g" stop-color="%s"/>' % (i / n, c) for i, c in enumerate(self.warna))
        return '<linearGradient id="%s" x1="%.3f" y1="%.3f" x2="%.3f" y2="%.3f">%s</linearGradient>' % (
            id_, .5 - x, .5 - y, .5 + x, .5 + y, s)


class Radial(Gradasi):
    """Gradasi dari pusat (c1) ke tepi (c2)."""
    def __init__(self, *warna, cx=.5, cy=.5, r=.6):
        self.warna, self.cx, self.cy, self.r = warna, cx, cy, r

    def xml(self, id_):
        n = len(self.warna) - 1
        s = "".join('<stop offset="%.3g" stop-color="%s"/>' % (i / n, c) for i, c in enumerate(self.warna))
        return '<radialGradient id="%s" cx="%.3f" cy="%.3f" r="%.3f">%s</radialGradient>' % (id_, self.cx, self.cy, self.r, s)


# ------------------------------------------------------------------ segmen: (p0,p1) atau (p0,c1,c2,p1)

def _ev(s, t):
    if len(s) == 2:
        return (s[0][0] + (s[1][0] - s[0][0]) * t, s[0][1] + (s[1][1] - s[0][1]) * t)
    u = 1 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return tuple(a * s[0][i] + b * s[1][i] + c * s[2][i] + d * s[3][i] for i in (0, 1))


def _tan(s, t):
    """Arah garis di t, dari turunan kurva. Titik kendali yang berimpit dilewati."""
    if len(s) == 2:
        kandidat = [(s[1][0] - s[0][0], s[1][1] - s[0][1])]
    else:
        u = 1 - t
        a, b, c = u * u, 2 * u * t, t * t
        kandidat = [tuple(a * (s[1][i] - s[0][i]) + b * (s[2][i] - s[1][i]) + c * (s[3][i] - s[2][i]) for i in (0, 1))]
        kandidat += [(s[2][0] - s[0][0], s[2][1] - s[0][1]) if t < .5 else (s[3][0] - s[1][0], s[3][1] - s[1][1]),
                     (s[3][0] - s[0][0], s[3][1] - s[0][1])]
    for dx, dy in kandidat:
        m = math.hypot(dx, dy)
        if m > 1e-6:
            return dx / m, dy / m
    return 1.0, 0.0


def _split(s, a, b):
    """Potongan segmen antara t=a dan t=b."""
    if len(s) == 2:
        return (_ev(s, a), _ev(s, b))
    def bagi(s, t):
        L = lambda p, q: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        p01, p12, p23 = L(s[0], s[1]), L(s[1], s[2]), L(s[2], s[3])
        p, q = L(p01, p12), L(p12, p23)
        m = L(p, q)
        return (s[0], p01, p, m), (m, q, p23, s[3])
    if b < 1:
        s = bagi(s, b)[0]
        a = a / b
    return bagi(s, a)[1] if a > 0 else s


def _busur(cx, cy, rx, ry, a0, a1):
    n = max(1, math.ceil(abs(a1 - a0) / 90 - 1e-9))
    out, st = [], math.radians(a1 - a0) / n
    k = 4 / 3 * math.tan(st / 4)
    for i in range(n):
        t0 = math.radians(a0) + st * i
        t1 = t0 + st
        c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
        out.append(((cx + rx * c0, cy + ry * s0), (cx + rx * (c0 - k * s0), cy + ry * (s0 + k * c0)),
                    (cx + rx * (c1 + k * s1), cy + ry * (s1 - k * c1)), (cx + rx * c1, cy + ry * s1)))
    return out


def _dekat(p, q, e=0.05):
    return abs(p[0] - q[0]) < e and abs(p[1] - q[1]) < e


# ------------------------------------------------------------------ bentuk

class Bentuk:
    """Satu atau beberapa loop tertutup. Semua operasi mengembalikan bentuk baru."""
    def __init__(self, loops, lubang=False):
        self.loops, self.lubang = [l for l in loops if l], lubang

    def _map(self, f):
        return Bentuk([[tuple(f(p) for p in s) for s in l] for l in self.loops], self.lubang)

    def geser(self, dx=0, dy=0):
        return self._map(lambda p: (p[0] + dx, p[1] + dy))

    def skala(self, sx, sy=None, pusat=None):
        sy = sx if sy is None else sy
        cx, cy = pusat or self.pusat
        return self._map(lambda p: (cx + (p[0] - cx) * sx, cy + (p[1] - cy) * sy))

    def putar(self, sudut, pusat=None):
        cx, cy = pusat or self.pusat
        c, s = math.cos(math.radians(sudut)), math.sin(math.radians(sudut))
        return self._map(lambda p: (cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c))

    def cermin(self, x=None):
        x = self.pusat[0] if x is None else x
        return self._map(lambda p: (2 * x - p[0], p[1]))

    @property
    def bbox(self):
        P = [_ev(s, t / 8) for l in self.loops for s in l for t in range(9)]
        xs, ys = [p[0] for p in P], [p[1] for p in P]
        return min(xs), min(ys), max(xs), max(ys)

    @property
    def pusat(self):
        a, b, c, d = self.bbox
        return (a + c) / 2, (b + d) / 2

    def __add__(self, o):
        """Gabung jadi satu path majemuk (untuk ikon)."""
        return Bentuk(self.loops + o.loops, self.lubang or o.lubang)

    def lubangi(self, o):
        """Kurangi dengan bentuk o yang seluruhnya berada DI DALAM bentuk ini."""
        return Bentuk(self.loops + o.loops, True)

    def potong(self, poligon):
        """Irisan dengan poligon CEMBUNG [(x,y),...]. Kurva tetap halus."""
        n = len(poligon)
        luas = sum(poligon[i][0] * poligon[(i + 1) % n][1] - poligon[(i + 1) % n][0] * poligon[i][1] for i in range(n))
        pts = poligon if luas > 0 else poligon[::-1]
        loops = self.loops
        for i in range(n):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            nx, ny = y1 - y0, -(x1 - x0)
            m = math.hypot(nx, ny)
            if m < EPS:
                continue
            nx, ny = nx / m, ny / m
            loops = [q for q in (_paruh(l, nx, ny, nx * x0 + ny * y0) for l in loops) if q]
        return Bentuk(loops, self.lubang)

    def kotak(self, x, y, w, h):
        return self.potong([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])

    def sisi(self, sudut, porsi=0.5):
        """Bagian bentuk di arah 'sudut' (0 kanan, 90 bawah). porsi = seberapa banyak yang diambil.
        Dipakai untuk bidang bayangan dan kilau: b.sisi(45, .4)."""
        nx, ny = math.cos(math.radians(sudut)), math.sin(math.radians(sudut))
        v = [p[0] * nx + p[1] * ny for l in self.loops for s in l for p in (_ev(s, t / 8) for t in range(9))]
        d = max(v) - (max(v) - min(v)) * porsi
        return Bentuk([q for q in (_paruh(l, -nx, -ny, -d) for l in self.loops) if q], self.lubang)

    def garis(self, tebal):
        """Garis tepi bentuk ini sebagai bentuk tertutup."""
        return Bentuk([x for l in self.loops for x in _garis(l, tebal, True, "bulat")])

    def d(self):
        f = lambda v: ("%.1f" % (v + 0.0)).rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < .05 else ("%.1f" % v).rstrip("0").rstrip(".")
        P = lambda p: f(p[0]) + " " + f(p[1])
        out = []
        for l in self.loops:
            out.append("M" + P(l[0][0]))
            for i, s in enumerate(l):
                if len(s) == 2:
                    if not _dekat(s[0], s[1]) and not (i == len(l) - 1 and _dekat(s[1], l[0][0])):
                        out.append("L" + P(s[1]))
                else:
                    out.append("C" + " ".join(P(p) for p in s[1:]))
            out.append("Z")
        return "".join(out)


def _paruh(loop, nx, ny, d):
    """Sisakan bagian loop dengan n.p <= d."""
    f = lambda p: nx * p[0] + ny * p[1] - d
    if all(f(p) <= 1e-4 for s in loop for p in s):
        return loop
    keep, terpotong = [], False
    for s in loop:
        if len(s) == 2:
            a, b = f(s[0]), f(s[1])
            akar = [a / (a - b)] if (a > 0) != (b > 0) else []
        else:
            akar, N = [], 24
            v = [f(_ev(s, i / N)) for i in range(N + 1)]
            for i in range(N):
                if (v[i] > 0) != (v[i + 1] > 0):
                    lo, hi, neg = i / N, (i + 1) / N, v[i] <= 0
                    for _ in range(40):
                        m = (lo + hi) / 2
                        if (f(_ev(s, m)) <= 0) == neg:
                            lo = m
                        else:
                            hi = m
                    akar.append((lo + hi) / 2)
        ts = [0.0] + akar + [1.0]
        for a, b in zip(ts, ts[1:]):
            if b - a > 1e-9 and f(_ev(s, (a + b) / 2)) <= 1e-7:
                keep.append(_split(s, a, b))
            else:
                terpotong = True
    if not keep or (terpotong and len(keep) == 1 and len(keep[0]) == 2):
        return None
    out = []
    for i, s in enumerate(keep):
        out.append(s)
        q = keep[(i + 1) % len(keep)][0]
        if not _dekat(s[-1], q, 1e-6):
            out.append((s[-1], q))
    return out


# ------------------------------------------------------------------ garis menjadi bentuk

def _offset(s, dist, L0, L1, total):
    """Geser segmen sejauh dist(u) ke kiri arah jalan. u = posisi 0..1 sepanjang garis."""
    u = lambda t: (L0 + (L1 - L0) * t) / total
    def O(t):
        p, (tx, ty) = _ev(s, t), _tan(s, t)
        k = dist(u(t))
        return (p[0] - ty * k, p[1] + tx * k)
    if len(s) == 2 and abs(dist(u(0)) - dist(u(1))) < 1e-6 and abs(dist(u(.5)) - dist(u(0))) < 1e-6:
        return [(O(0), O(1))]
    putar = 0
    ts = [_tan(s, i / 12) for i in range(13)]
    for a, b in zip(ts, ts[1:]):
        putar += abs(math.degrees(math.atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])))
    n = max(1, min(12, math.ceil(putar / 22)))
    if len(s) == 2:
        n = 3
    out, h = [], 1e-4
    dO = lambda t: tuple((q - p) / (min(1, t + h) - max(0, t - h)) for p, q in zip(O(max(0, t - h)), O(min(1, t + h))))
    for i in range(n):
        a, b = i / n, (i + 1) / n
        p, q, v, w = O(a), O(b), dO(a), dO(b)
        k = (b - a) / 3
        out.append((p, (p[0] + v[0] * k, p[1] + v[1] * k), (q[0] - w[0] * k, q[1] - w[1] * k), q))
    return out


def _panjang(s):
    if len(s) == 2:
        return math.dist(s[0], s[1])
    P = [_ev(s, i / 16) for i in range(17)]
    return sum(math.dist(a, b) for a, b in zip(P, P[1:]))


def _satu_sisi(segs, dist, tutup, total, sambung):
    keping, L = [], 0
    for s in segs:
        p = _panjang(s)
        keping.append(_offset(s, dist, L, L + p, total))
        L += p
    n = len(segs)
    extra = [[] for _ in range(n)]
    for i in range(n if tutup else n - 1):
        j = (i + 1) % n
        A, B = keping[i][-1][-1], keping[j][0][0]
        if _dekat(A, B, 0.02):
            continue
        t1, t2 = _tan(segs[i], 1), _tan(segs[j], 0)
        sudut = segs[i][-1]
        k = dist(0.5)
        silang = t1[0] * t2[1] - t1[1] * t2[0]
        if abs(silang) < .02 and t1[0] * t2[0] + t1[1] * t2[1] > 0:  # sambungan praktis lurus
            extra[i] = [(A, B)]
            continue
        si, sj = keping[i][-1], keping[j][0]
        titik = None
        if len(si) == 2 and len(sj) == 2 and abs(silang) > 1e-6:
            r = ((sj[0][0] - si[0][0]) * t2[1] - (sj[0][1] - si[0][1]) * t2[0]) / silang
            titik = (si[0][0] + t1[0] * r, si[0][1] + t1[1] * r)
        if silang * k > 0:  # sisi dalam
            if titik and len(keping[i]) == 1 and len(keping[j]) == 1:
                keping[i][-1], keping[j][0] = (si[0], titik), (titik, sj[1])
            else:
                extra[i] = [(A, sudut), (sudut, B)]
        elif sambung == "lancip" and titik and math.dist(titik, sudut) < 4 * abs(k):
            extra[i] = [(A, titik), (titik, B)]
        else:
            a0 = math.degrees(math.atan2(A[1] - sudut[1], A[0] - sudut[0]))
            a1 = math.degrees(math.atan2(B[1] - sudut[1], B[0] - sudut[0]))
            a1 = a0 + (a1 - a0 + 180) % 360 - 180
            extra[i] = _busur(sudut[0], sudut[1], abs(k), abs(k), a0, a1)
    return [s for i in range(n) for s in keping[i] + extra[i]]


def _balik(segs):
    return [tuple(reversed(s)) for s in reversed(segs)]


def _garis(segs, tebal, tutup, ujung, sambung="bulat", profil=None):
    segs = [s for s in segs if _panjang(s) > 0.01]
    if tutup and not _dekat(segs[-1][-1], segs[0][0]):
        segs.append((segs[-1][-1], segs[0][0]))
    total = sum(_panjang(s) for s in segs)
    w = (lambda u: tebal / 2 * profil(u)) if profil else (lambda u: tebal / 2)
    kiri = _satu_sisi(segs, w, tutup, total, sambung)
    kanan = _balik(_satu_sisi(segs, lambda u: -w(u), tutup, total, sambung))
    if tutup:
        return [kiri, kanan]
    def topi(p, q, pusat):
        r = math.dist(p, q) / 2
        if r < .5 or ujung == "rata":
            return [(p, q)]
        a = math.degrees(math.atan2(p[1] - pusat[1], p[0] - pusat[0]))
        return _busur(pusat[0], pusat[1], r, r, a, a - 180)
    akhir, awal = segs[-1][-1], segs[0][0]
    return [kiri + topi(kiri[-1][-1], kanan[0][0], akhir) + kanan + topi(kanan[-1][-1], kiri[0][0], awal)]


class Jalur:
    """Garis terbuka atau tertutup. Panggil .garis(tebal) untuk menjadikannya bentuk."""
    def __init__(self, segs, tutup=False):
        self.segs, self.tutup = segs, tutup

    def garis(self, tebal, ujung="bulat", sambung="bulat", profil=None):
        """ujung: bulat|rata. sambung: bulat|lancip. profil(u) = pengali tebal, u 0..1 (sapuan kuas)."""
        return Bentuk(_garis(self.segs, tebal, self.tutup, ujung, sambung, profil))

    def isi(self):
        return Bentuk([self.segs + ([(self.segs[-1][-1], self.segs[0][0])] if not _dekat(self.segs[-1][-1], self.segs[0][0]) else [])])

    def titik(self, t):
        """Posisi dan sudut arah pada t 0..1, untuk menempel daun, manik, dan sejenisnya."""
        n = len(self.segs)
        i = min(n - 1, int(t * n))
        x, y = _tan(self.segs[i], t * n - i)
        return _ev(self.segs[i], t * n - i), math.degrees(math.atan2(y, x))


def garis_lurus(*pts, tutup=False):
    q = list(pts) + ([pts[0]] if tutup else [])
    return Jalur([(a, b) for a, b in zip(q, q[1:])], tutup)


def kurva(*pts, tutup=False, tegang=1.0):
    """Garis halus melewati semua titik."""
    n = len(pts)
    P = lambda i: pts[i % n] if tutup else pts[max(0, min(n - 1, i))]
    out = []
    for i in range(n if tutup else n - 1):
        a, b, c, d = P(i - 1), P(i), P(i + 1), P(i + 2)
        k = tegang / 6
        out.append((b, (b[0] + (c[0] - a[0]) * k, b[1] + (c[1] - a[1]) * k),
                    (c[0] - (d[0] - b[0]) * k, c[1] - (d[1] - b[1]) * k), c))
    return Jalur(out, tutup)


def busur(cx, cy, r, a0, a1):
    return Jalur(_busur(cx, cy, r, r, a0, a1))


def bezier(*p):
    """bezier(p0, c1, c2, p1, c1, c2, p2, ...) untuk kontrol penuh."""
    return Jalur([tuple(p[i:i + 4]) for i in range(0, len(p) - 1, 3)])


# ------------------------------------------------------------------ bentuk dasar

def poligon(pts, r=0):
    """Poligon; r = jari-jari sudut membulat (angka atau daftar per titik)."""
    n = len(pts)
    rs = r if isinstance(r, (list, tuple)) else [r] * n
    sudut = []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        la, lc = math.dist(a, b), math.dist(b, c)
        if rs[i] <= 0 or la < EPS or lc < EPS:
            sudut.append((b, None, None, b)); continue
        u, v = ((a[0] - b[0]) / la, (a[1] - b[1]) / la), ((c[0] - b[0]) / lc, (c[1] - b[1]) / lc)
        th = math.acos(max(-1, min(1, u[0] * v[0] + u[1] * v[1])))
        if math.pi - th < 1e-3:
            sudut.append((b, None, None, b)); continue
        t = min(rs[i] / math.tan(th / 2), la / 2, lc / 2)
        rr = t * math.tan(th / 2)
        k = t - 4 / 3 * math.tan((math.pi - th) / 4) * rr
        sudut.append(((b[0] + u[0] * t, b[1] + u[1] * t), (b[0] + u[0] * k, b[1] + u[1] * k),
                      (b[0] + v[0] * k, b[1] + v[1] * k), (b[0] + v[0] * t, b[1] + v[1] * t)))
    out = []
    for i, (p, c1, c2, q) in enumerate(sudut):
        if c1:
            out.append((p, c1, c2, q))
        nx = sudut[(i + 1) % n][0]
        if not _dekat(q, nx, 1e-6):
            out.append((q, nx))
    return Bentuk([out])


def kotak(x, y, w, h, r=0):
    """Persegi panjang; r angka atau [kiri-atas, kanan-atas, kanan-bawah, kiri-bawah]."""
    return poligon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], r)


def lingkaran(cx, cy, r):
    return Bentuk([_busur(cx, cy, r, r, 0, 360)])


def elips(cx, cy, rx, ry):
    return Bentuk([_busur(cx, cy, rx, ry, 0, 360)])


def gumpal(*pts, tegang=1.0):
    """Bentuk organik halus melewati titik-titik (awan, bukit, noda, kelopak)."""
    return Bentuk([kurva(*pts, tutup=True, tegang=tegang).segs])


def cincin(cx, cy, R, r):
    return lingkaran(cx, cy, R).lubangi(lingkaran(cx, cy, r))


def juring(cx, cy, R, r, a0, a1):
    """Potongan donat (r>0) atau pai (r=0), untuk diagram."""
    luar = _busur(cx, cy, R, R, a0, a1)
    dalam = _busur(cx, cy, r, r, a1, a0) if r > 0 else [((cx, cy), (cx, cy))]
    return Bentuk([luar + [(luar[-1][-1], dalam[0][0])] + (dalam if r > 0 else []) + [(dalam[-1][-1], luar[0][0])]])


def bintang(cx, cy, R, r=None, n=5, bulat=0, sudut=-90):
    r = R * 0.45 if r is None else r
    return poligon([(cx + (R if i % 2 == 0 else r) * math.cos(math.radians(sudut + 180 / n * i)),
                     cy + (R if i % 2 == 0 else r) * math.sin(math.radians(sudut + 180 / n * i))) for i in range(2 * n)], bulat)


def segi(cx, cy, R, n, bulat=0, sudut=-90):
    return poligon([(cx + R * math.cos(math.radians(sudut + 360 / n * i)), cy + R * math.sin(math.radians(sudut + 360 / n * i))) for i in range(n)], bulat)


def hati(cx, cy, w):
    """Hati selebar w."""
    s = w / 100
    P = lambda x, y: (cx + x * s, cy + y * s)
    return Bentuk([bezier(P(0, 44), P(-16, 30), P(-50, 10), P(-50, -16), P(-50, -34), P(-37, -46), P(-24, -46), P(-13, -46), P(-4, -39), P(0, -29),
                          P(4, -39), P(13, -46), P(24, -46), P(37, -46), P(50, -34), P(50, -16), P(50, 10), P(16, 30), P(0, 44)).segs])


def tetes(cx, cy, w, h):
    """Tetesan, ujung lancip di atas."""
    P = lambda x, y: (cx + x * w / 2, cy + y * h / 2)
    return Bentuk([bezier(P(0, -1), P(.18, -.55), P(1, -.1), P(1, .36), P(1, .72), P(.55, 1), P(0, 1), P(-.55, 1), P(-1, .72), P(-1, .36), P(-1, -.1), P(-.18, -.55), P(0, -1)).segs])


def daun(x0, y0, x1, y1, lebar, lengkung=0.0, gemuk=0.45):
    """Daun dari pangkal ke ujung. lengkung -1..1; gemuk = letak bagian terlebar 0..1."""
    dx, dy = x1 - x0, y1 - y0
    P = lambda t, s: (x0 + dx * t - dy * s, y0 + dy * t + dx * s)
    L = math.hypot(dx, dy)
    a, b = lebar / L * 0.68, lengkung * 0.4
    g = gemuk
    return Bentuk([bezier(P(0, 0), P(g * .35, b * .5 + a), P(g * 1.3, b + a), P(1, 0), P(g * 1.3, b - a), P(g * .35, b * .5 - a), P(0, 0)).segs])


def urat(x0, y0, x1, y1, lengkung=0.0, gemuk=0.45):
    """Garis tengah untuk daun dengan parameter yang sama."""
    dx, dy = x1 - x0, y1 - y0
    b = lengkung * 0.4
    P = lambda t, s: (x0 + dx * t - dy * s, y0 + dy * t + dx * s)
    return bezier(P(0, 0), P(gemuk * .35, b * .5), P(gemuk * 1.3, b), P(1, 0))


def awan(x, y, w, h=None):
    """Awan dengan dasar rata, sudut kiri-bawah di (x, y)."""
    h = h or w * .5
    P = lambda a, b: (x + a * w, y - b * h)
    return Bentuk([bezier(P(.16, 0), P(.06, 0), P(0, .13), P(0, .27), P(0, .43), P(.09, .55), P(.2, .55), P(.24, .83), P(.37, 1), P(.52, 1),
                          P(.67, 1), P(.79, .85), P(.81, .63), P(.92, .62), P(1, .47), P(1, .31), P(1, .13), P(.93, 0), P(.84, 0)).segs + [(P(.84, 0), P(.16, 0))]])


def plus(cx, cy, R, tebal, bulat=0):
    a, b = R, tebal / 2
    return poligon([(cx + x, cy + y) for x, y in ((-b, -a), (b, -a), (b, -b), (a, -b), (a, b), (b, b), (b, a), (-b, a), (-b, b), (-a, b), (-a, -b), (-b, -b))],
                   [bulat if i % 3 != 2 else 0 for i in range(12)])


def centang(cx, cy, w, tebal):
    return garis_lurus((cx - w * .5, cy + w * .02), (cx - w * .14, cy + w * .36), (cx + w * .5, cy - w * .34)).garis(tebal)


def panah(x0, y0, x1, y1, tebal, kepala=None):
    k = kepala or tebal * 2.6
    L = math.dist((x0, y0), (x1, y1))
    s = poligon([(0, -tebal / 2), (L - k * .9, -tebal / 2), (L - k * .9, -k / 2), (L, 0), (L - k * .9, k / 2), (L - k * .9, tebal / 2), (0, tebal / 2)], tebal * .12)
    return s.putar(math.degrees(math.atan2(y1 - y0, x1 - x0)), (0, 0)).geser(x0, y0)


def gir(cx, cy, R, gigi=10, lubang=.38, dalam=.8):
    pts, st = [], 360 / gigi
    for i in range(gigi):
        for f, q in ((-.30, dalam), (-.19, 1), (.19, 1), (.30, dalam)):
            a = math.radians(st * (i + f))
            pts.append((cx + R * q * math.cos(a), cy + R * q * math.sin(a)))
    b = poligon(pts, R * .05)
    return b.lubangi(lingkaran(cx, cy, R * lubang)) if lubang else b


def perisai(cx, cy, w, h):
    P = lambda a, b: (cx + a * w / 2, cy + b * h / 2)
    return Bentuk([bezier(P(0, -1), P(.3, -.82), P(.65, -.72), P(1, -.72), P(1.04, .1), P(.75, .68), P(0, 1), P(-.75, .68), P(-1.04, .1), P(-1, -.72), P(-.65, -.72), P(-.3, -.82), P(0, -1)).segs])


class Iso:
    """Proyeksi isometrik. (0,0,0) jatuh di (ox, oy); u = px per satuan; z ke atas."""
    def __init__(self, ox, oy, u):
        self.ox, self.oy, self.u = ox, oy, u

    def __call__(self, x, y, z=0):
        return (self.ox + (x - y) * self.u * .8660254, self.oy + (x + y) * self.u * .5 - z * self.u)

    def bidang(self, pts, r=0):
        return poligon([self(*p) for p in pts], r)

    def kotak(self, layer, x, y, z, dx, dy, dz, warna, atas=None):
        """Balok dengan tiga sisi: atas terang, kiri sedang, kanan gelap."""
        a = [(x, y, z + dz), (x + dx, y, z + dz), (x + dx, y + dy, z + dz), (x, y + dy, z + dz)]
        layer.tambah(self.bidang([(x, y + dy, z), (x + dx, y + dy, z), a[2], a[3]]), gelap(warna, .10))
        layer.tambah(self.bidang([(x + dx, y, z), (x + dx, y + dy, z), a[2], a[1]]), gelap(warna, .28))
        layer.tambah(self.bidang(a), atas or terang(warna, .22))

    def tabung(self, layer, x, y, z, r, h, warna, atas=None):
        cx, cy = self(x, y, z)
        rx, ry, hh = r * self.u * 1.2247, r * self.u * .7071, h * self.u
        badan = Bentuk([_busur(cx, cy, rx, ry, 0, 180) + [((cx - rx, cy), (cx - rx, cy - hh)), ((cx - rx, cy - hh), (cx + rx, cy - hh)), ((cx + rx, cy - hh), (cx + rx, cy))]])
        layer.tambah(badan, Gradasi(terang(warna, .1), gelap(warna, .05), gelap(warna, .3), sudut=0))
        layer.tambah(elips(cx, cy - hh, rx, ry), atas or terang(warna, .22))


# ------------------------------------------------------------------ kanvas

class Layer:
    def __init__(self, art, nama):
        self.art, self.nama, self.isi = art, nama, []

    def tambah(self, bentuk, warna):
        """Gambar bentuk dan kembalikan bentuknya. Yang belakangan menutupi yang duluan."""
        self.isi.append((bentuk, warna))
        return bentuk

    def grup(self, nama):
        g = Layer(self.art, nama)
        self.isi.append((g, None))
        return g

    def padat(self, bentuk, warna, bayang=.16, kilau=0, arah=35, porsi=.38):
        """Bentuk dengan bidang bayangan di sisi 'arah' dan kilau tipis di sisi seberang.
        Pakai 'arah' yang sama di satu karya supaya sumber cahayanya konsisten."""
        self.tambah(bentuk, warna)
        if kilau:
            self.tambah(bentuk.sisi(arah + 180, .14), terang(warna, kilau))
        if bayang:
            self.tambah(bentuk.sisi(arah, porsi), gelap(warna, bayang))
        return bentuk

    def bayang_lantai(self, cx, y, lebar, warna_lantai, tinggi=None, kuat=.16):
        """Bayangan kontak di bawah benda. Tanpa ini benda tampak melayang."""
        h = tinggi or lebar * .07
        self.tambah(elips(cx, y, lebar / 2, h / 2), gelap(warna_lantai, kuat * .55))
        self.tambah(elips(cx, y, lebar * .42, h * .32), gelap(warna_lantai, kuat))


class Art:
    def __init__(self, ukuran="lanskap", latar=None, pola=False):
        self.w, self.h = UKURAN[ukuran] if isinstance(ukuran, str) else ukuran
        self.pola, self.layers = pola, []
        if latar:
            self.layer("background").tambah(kotak(0, 0, self.w, self.h), latar)

    def layer(self, nama):
        """Layer baru di atas yang sudah ada. Nama pendek bahasa Inggris, misalnya 'teapot'."""
        l = Layer(self, nama)
        self.layers.append(l)
        return l

    def _salinan(self, b):
        if not self.pola:
            return [b]
        x0, y0, x1, y1 = b.bbox
        if x1 - x0 >= self.w - 1 and y1 - y0 >= self.h - 1:
            return [b]
        return [b.geser(i * self.w, j * self.h) for i in (-1, 0, 1) for j in (-1, 0, 1)
                if x1 + i * self.w > 0 and x0 + i * self.w < self.w and y1 + j * self.h > 0 and y0 + j * self.h < self.h]

    def simpan(self, path=None):
        """Tanpa path: simpan ke karya/<id>.svg milik batch (dijalankan lewat 'mstock.py gambar')."""
        path = path or os.environ["MSTOCK_KELUAR"] + ".svg"
        grads, body, dipakai = [], [], {}

        def isi(l):
            out = []
            for b, warna in l.isi:
                if isinstance(b, Layer):
                    dalam = isi(b)
                    if dalam:
                        out.append('<g id="%s">%s</g>' % (unik(b.nama), dalam))
                    continue
                for c in self._salinan(b):
                    x0, y0, x1, y1 = c.bbox
                    if x0 < 0 or y0 < 0 or x1 > self.w or y1 > self.h:
                        c = c.kotak(0, 0, self.w, self.h)
                    if not c.loops:
                        continue
                    f = warna
                    if isinstance(warna, Gradasi):
                        k = warna.xml("@")
                        if k not in grads:
                            grads.append(k)
                        f = "url(#grad-%d)" % (grads.index(k) + 1)
                    out.append('<path d="%s" fill="%s"%s/>' % (c.d(), f, ' fill-rule="evenodd"' if c.lubang else ""))
            return "\n".join(out)

        def unik(n):
            dipakai[n] = dipakai.get(n, 0) + 1
            return n if dipakai[n] == 1 else "%s-%d" % (n, dipakai[n])

        for l in self.layers:
            s = isi(l)
            if s:
                body.append('<g id="%s">\n%s\n</g>' % (unik(l.nama), s))
        defs = "<defs>%s</defs>\n" % "".join(k.replace('"@"', '"grad-%d"' % (i + 1)) for i, k in enumerate(grads)) if grads else ""
        with open(path, "w", encoding="utf-8") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">\n%s%s\n</svg>\n' % (
                self.w, self.h, self.w, self.h, defs, "\n".join(body)))
        print(path)
