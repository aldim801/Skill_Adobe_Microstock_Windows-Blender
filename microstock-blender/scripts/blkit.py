"""blkit: membangun dan merender adegan 3D untuk microstock di Blender 4.2 ke atas (acuan: 4.5 LTS).

Semua bentuk dibuat dari nol. Satuan bebas; benda utama enaknya 1-3 satuan. Sumbu: x kanan, y menjauh dari kamera,
z atas. `pos` selalu titik tengah ALAS benda, jadi benda dengan pos z=0 pasti menapak di lantai.
"""
import hashlib
import json
import math
import os
import random  # noqa: F401  (dipakai skrip gambar lewat import *)
import sys
import tempfile
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import svgkit
from svgkit import campur, gelap, terang  # noqa: F401

UKURAN = {"lanskap": (4800, 3200), "persegi": (4000, 4000), "potret": (3200, 4800), "banner": (5600, 3150)}


# ------------------------------------------------------------------ bahan

def _linear(c):
    v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v) + (1.0,)


JENIS_BAHAN = {
    "doff": {"Roughness": .60},
    "plastik": {"Roughness": .30, "Coat Weight": .20, "Coat Roughness": .12},
    "keramik": {"Roughness": .20, "Coat Weight": .55, "Coat Roughness": .06},
    "tanahliat": {"Roughness": .72, "Subsurface Weight": .10, "Subsurface Scale": .06},
    "karet": {"Roughness": .48, "Specular IOR Level": .35},
    "kertas": {"Roughness": .88, "Specular IOR Level": .25},
    "kain": {"Roughness": .92, "Sheen Weight": .55, "Sheen Roughness": .4},
    "logam": {"Metallic": 1.0, "Roughness": .24},
    "kaca": {"Transmission Weight": 1.0, "Roughness": .02, "IOR": 1.45},
    "kayu": {"Roughness": .52},
    "pancar": {"Roughness": .5, "Emission Strength": 1.5},
}
_TEKSTUR = {"tanahliat": (3.5, 3, .10), "kain": (110, 2, .18), "kertas": (45, 3, .04)}  # skala, detail, kuat
_cache = {}


def bahan(warna, jenis="doff", serat="x", rapat=1.0, **ubah):
    """bahan("#E4694F", "keramik"). Jenis: lihat JENIS_BAHAN. serat = arah urat kayu (x, y, z);
    rapat = kerapatan urat atau tekstur, naikkan untuk benda kecil. Tongkat tipis lebih baik "doff" berwarna kayu.
    ubah: nama masukan Principled BSDF dengan garis bawah, misalnya Roughness=.4, Coat_Weight=.8."""
    kunci = (warna, jenis, serat, rapat, tuple(sorted(ubah.items())))
    if kunci in _cache:
        return _cache[kunci]
    m = bpy.data.materials.new("%s %s" % (jenis, warna))
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nilai = dict(JENIS_BAHAN[jenis])
    nilai.update({k.replace("_", " "): v for k, v in ubah.items()})
    nilai["Base Color"] = _linear(warna)
    if jenis == "pancar":
        nilai["Emission Color"] = _linear(warna)
    if jenis == "tanahliat":
        nilai["Subsurface Radius"] = tuple(max(.15, x) for x in _linear(warna)[:3])
    for k, v in nilai.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
        else:
            print("peringatan: Blender ini tidak punya masukan bahan '%s'" % k)
    if jenis == "kayu":
        _serat_kayu(nt, b, warna, serat, rapat)
    elif jenis in _TEKSTUR:
        skala, detail, kuat = _TEKSTUR[jenis]
        _benjol(nt, b, _derau(nt, (skala * rapat,) * 3, detail), kuat)
    m.diffuse_color = _linear(warna)
    _cache[kunci] = m
    return m


def _derau(nt, skala, detail):
    """Tekstur derau pada koordinat benda; mengembalikan soket nilainya."""
    k = nt.nodes.new("ShaderNodeTexCoord")
    p = nt.nodes.new("ShaderNodeMapping")
    n = nt.nodes.new("ShaderNodeTexNoise")
    p.inputs["Scale"].default_value = skala
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = detail
    nt.links.new(k.outputs["Object"], p.inputs["Vector"])
    nt.links.new(p.outputs["Vector"], n.inputs["Vector"])
    return n.outputs[0]


def _benjol(nt, b, nilai, kuat):
    n = nt.nodes.new("ShaderNodeBump")
    n.inputs["Strength"].default_value = kuat
    n.inputs["Distance"].default_value = .02
    nt.links.new(nilai, n.inputs["Height"])
    nt.links.new(n.outputs["Normal"], b.inputs["Normal"])


def _serat_kayu(nt, b, warna, serat, rapat):
    skala = {"x": (.9, 9, 9), "y": (9, .9, 9), "z": (9, 9, .9)}[serat]
    d = _derau(nt, [k * rapat for k in skala], 5)
    r = nt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = .32, _linear(gelap(warna, .26))
    e[1].position, e[1].color = .66, _linear(terang(warna, .14))
    t = e.new(.50)
    t.color = _linear(warna)
    nt.links.new(d, r.inputs[0])
    nt.links.new(r.outputs[0], b.inputs["Base Color"])
    _benjol(nt, b, d, .06)


# ------------------------------------------------------------------ pembuat benda

def _pasang(data, nama, pos, rot, bhn):
    o = bpy.data.objects.new(nama, data)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = [math.radians(a) for a in rot]
    if bhn is not None and data is not None:
        data.materials.append(bahan(bhn) if isinstance(bhn, str) else bhn)
    return o


def _mesh(bm, nama, sudut=38):
    """bmesh menjadi mesh berpermukaan halus, dengan tepi tajam bila sudutnya di atas `sudut` derajat."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nama)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(sudut))
    me.update()
    return me


def _normal_rata(o):
    """Bidang rata tetap rata di samping tepi yang membulat; tanpa ini muncul gradasi aneh."""
    m = o.modifiers.new("Normal", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    return o


def kotak(ukuran, pos=(0, 0, 0), bhn=None, bulat=.04, rot=(0, 0, 0), nama="box"):
    """Balok (lebar x, tebal y, tinggi z) dengan tepi membulat. Tepi setajam silet tampak palsu, jadi bulat jangan 0."""
    x, y, z = ukuran
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, z / 2)) @ Matrix.Diagonal((x, y, z, 1)))
    o = _pasang(_mesh(bm, nama, 180 if bulat > 0 else 38), nama, pos, rot, bhn)
    if bulat > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = min(bulat, min(ukuran) * .49), 10, "ANGLE"
        m.harden_normals = True
    return o


def _bulatkan(p, r, tutup=False, langkah=16):
    """Bulatkan sudut garis 2D."""
    out, n = [], len(p)
    for i in range(n):
        if (not tutup and i in (0, n - 1)) or r <= 0:
            out.append(p[i])
            continue
        a, b, c = Vector(p[i - 1]), Vector(p[i]), Vector(p[(i + 1) % n])
        u, v = a - b, c - b
        if u.length < 1e-6 or v.length < 1e-6 or u.angle(v) > math.radians(172):
            out.append(tuple(b))
            continue
        th = u.angle(v)
        t = min(r / math.tan(th / 2), u.length * .49, v.length * .49)
        q0, q1 = b + u.normalized() * t, b + v.normalized() * t
        for k in range(langkah + 1):
            f = k / langkah
            out.append(tuple(q0 * (1 - f) ** 2 + b * 2 * f * (1 - f) + q1 * f * f))
    return out


def putaran(profil, pos=(0, 0, 0), bhn=None, bulat=0.0, rot=(0, 0, 0), nama="lathe", tertutup=False, n=192):
    """Benda bubut dari profil [(jari-jari, tinggi), ...] bawah ke atas. Ujung ditutup otomatis.
    tertutup=True: profil berupa lingkaran penuh yang tidak menyentuh sumbu (cincin, donat)."""
    p = [tuple(map(float, q)) for q in profil]
    if not tertutup:
        p = ([(0.0, p[0][1])] if p[0][0] > 1e-6 else []) + p + ([(0.0, p[-1][1])] if p[-1][0] > 1e-6 else [])
    p = _bulatkan(p, bulat, tertutup)
    bm = bmesh.new()
    cincin_ = []
    for r, z in p:
        if r <= 1e-6:
            cincin_.append([bm.verts.new((0, 0, z))])
        else:
            cincin_.append([bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)])
    for a, b in zip(cincin_, cincin_[1:] + ([cincin_[0]] if tertutup else [])):
        for i in range(n):
            j = (i + 1) % n
            v = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            v = [q for k, q in enumerate(v) if q not in v[:k]]
            if len(v) >= 3:
                bm.faces.new(v)
    return _normal_rata(_pasang(_mesh(bm, nama), nama, pos, rot, bhn))


def silinder(r, t, pos=(0, 0, 0), bhn=None, bulat=.03, rot=(0, 0, 0), nama="cylinder", r2=None):
    """r2 = jari-jari atas bila meruncing."""
    return putaran([(r, 0), (r if r2 is None else r2, t)], pos, bhn, bulat, rot, nama)


def wadah(profil, tebal, pos=(0, 0, 0), bhn=None, rot=(0, 0, 0), nama="vessel"):
    """Cangkir, pot, mangkuk, vas: beri profil LUAR dari alas ke bibir, dinding dalam dibuat otomatis."""
    luar = [tuple(map(float, q)) for q in profil]
    dalam = [(max(.001, r - tebal), z) for r, z in luar if z > luar[0][1] + tebal * 1.5]
    dalam[-1] = (dalam[-1][0], luar[-1][1])
    lantai = (max(.001, luar[0][0] - tebal), luar[0][1] + tebal)
    return putaran(luar + dalam[::-1] + [lantai, (0.0, lantai[1])], pos, bhn, tebal * .45, rot, nama)


def bola(r, pos=(0, 0, 0), bhn=None, skala=(1, 1, 1), rot=(0, 0, 0), nama="sphere"):
    """Bola atau elipsoid; pos tetap di titik terbawahnya."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=64, radius=r)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, r * skala[2])) @ Matrix.Diagonal((*skala, 1)), verts=bm.verts)
    return _pasang(_mesh(bm, nama), nama, pos, rot, bhn)


def cincin(R, r, pos=(0, 0, 0), bhn=None, rot=(0, 0, 0), nama="ring"):
    """Donat rebah: R jari-jari besar, r tebal badannya."""
    k = 72
    return putaran([(R + r * math.cos(2 * math.pi * i / k), r + r * math.sin(2 * math.pi * i / k)) for i in range(k)], pos, bhn, 0, rot, nama, True)


def tabung(titik, r, bhn=None, tutup=False, lurus=False, nama="tube", pos=(0, 0, 0), rot=(0, 0, 0)):
    """Pipa halus melewati titik 3D [(x,y,z), ...]: gagang, tangkai, kabel, tali. r = jari-jari, ujungnya bulat.
    lurus=True untuk garis patah."""
    c = bpy.data.curves.new(nama, "CURVE")
    c.dimensions, c.fill_mode = "3D", "FULL"
    c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps = r, 18, 48, True
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(titik) - 1)
    for b, q in zip(s.bezier_points, titik):
        b.co = q
        b.handle_left_type = b.handle_right_type = "VECTOR" if lurus else "AUTO"
    s.use_cyclic_u = tutup
    o = _pasang(c, nama, pos, rot, bhn)
    if not tutup:
        for q in (titik[0], titik[-1]):
            u = bola(r, (q[0], q[1], q[2] - r), c.materials[0] if c.materials else None, nama=nama + " end")
            u.parent = o
    return o


def lembar(baris, tebal=.02, bhn=None, pos=(0, 0, 0), rot=(0, 0, 0), nama="sheet"):
    """Permukaan bebas dari kisi titik 3D: kain, payung, kelopak, kertas melengkung.
    baris = [[(x,y,z), ...], ...], semua baris sama panjang. Buat 12 titik atau lebih per lengkungan supaya halus."""
    bm = bmesh.new()
    v = [[bm.verts.new(q) for q in b] for b in baris]
    for i in range(len(v) - 1):
        for j in range(len(v[0]) - 1):
            bm.faces.new((v[i][j], v[i + 1][j], v[i + 1][j + 1], v[i][j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)  # titik yang bertemu di satu ujung
    o = _pasang(_mesh(bm, nama, 60), nama, pos, rot, bhn)
    m = o.modifiers.new("Tebal", "SOLIDIFY")
    m.thickness, m.offset = tebal, 0
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method, b.harden_normals = tebal * .3, 3, "ANGLE", True
    return o


def ekstrusi(bentuk, lebar, tebal, pos=(0, 0, 0), bhn=None, bulat=None, tegak=True, rot=(0, 0, 0), nama="shape"):
    """Bentuk 2D svgkit menjadi benda tebal: ekstrusi(svgkit.hati(0, 0, 100), 1.2, .3).
    lebar = lebar jadi. tegak=True berdiri menghadap kamera, False rebah di lantai."""
    x0, y0, x1, y1 = bentuk.bbox
    s, cx = lebar / (x1 - x0), (x0 + x1) / 2
    q = min(tebal * .28, lebar * .022) if bulat is None else min(bulat, tebal * .49)
    c = bpy.data.curves.new(nama, "CURVE")
    c.dimensions, c.fill_mode = "2D", "BOTH"
    c.resolution_u, c.bevel_resolution = 40, 10
    c.extrude, c.bevel_depth, c.offset = tebal / 2 - q, q, -q
    P = lambda p: ((p[0] - cx) * s, (y1 - p[1]) * s, 0)
    for loop in bentuk.loops:
        segs = [g for g in loop if math.dist(g[0], g[-1]) > 1e-6 or len(g) == 4]
        if not segs:
            continue
        sp = c.splines.new("BEZIER")
        sp.bezier_points.add(len(segs) - 1)
        sp.use_cyclic_u = True
        for i, g in enumerate(segs):
            t, lalu = sp.bezier_points[i], segs[i - 1]
            t.handle_left_type = t.handle_right_type = "FREE"
            t.co = P(g[0])
            t.handle_right = P(g[1]) if len(g) == 4 else P(svgkit._ev(g, 1 / 3))
            t.handle_left = P(lalu[2]) if len(lalu) == 4 else P(svgkit._ev(lalu, 2 / 3))
    # Kurva 2D tidak bisa ditegakkan, jadi ubah dulu ke mesh, lalu ukur ulang supaya lebar dan alasnya tepat.
    o = _pasang(c, nama, (0, 0, 0), (0, 0, 0), None)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = bpy.data.meshes.new_from_object(ev)
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(c)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=lebar * 1e-5)
    v = np.array([q.co for q in bm.verts])
    lo, hi = v.min(0), v.max(0)
    f = lebar / (hi[0] - lo[0])
    M = Matrix.Diagonal((f, f, tebal / (hi[2] - lo[2]), 1)) @ Matrix.Translation(
        (-(lo[0] + hi[0]) / 2, -lo[1] if tegak else -(lo[1] + hi[1]) / 2, -(lo[2] + hi[2]) / 2 if tegak else -lo[2]))
    if tegak:
        M = Matrix.Rotation(math.pi / 2, 4, "X") @ M
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return _normal_rata(_pasang(_mesh(bm, nama), nama, pos, rot, bhn))


# ------------------------------------------------------------------ mengubah dan menyusun

def _turunan(o):
    return [o] + [x for c in o.children for x in _turunan(c)]


def haluskan(o, tingkat=2):
    """Subdivision surface untuk bentuk organik."""
    if "Normal" in o.modifiers:
        o.modifiers.remove(o.modifiers["Normal"])
    m = o.modifiers.new("Subdivision", "SUBSURF")
    m.levels = m.render_levels = tingkat
    return o


def kurangi(o, pemotong):
    """Lubangi o dengan benda lain (keduanya bukan tabung). Pemotong ikut terhapus. Panggil sebelum benda digrup."""
    m = o.modifiers.new("Boolean", "BOOLEAN")
    m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", pemotong
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    bpy.data.objects.remove(pemotong)
    me.set_sharp_from_angle(angle=math.radians(35))  # bibir lubang tegas, tepi membulat tetap halus
    return _normal_rata(o)


def grup(benda, pos=(0, 0, 0), rot=(0, 0, 0), skala=1.0, nama="group"):
    """Satukan benda supaya bisa dipindah, diputar, dan diskala bersama. Titik putarnya (0,0,0)."""
    e = bpy.data.objects.new(nama, None)
    bpy.context.scene.collection.objects.link(e)
    for b in benda:
        b.parent = e
    e.location, e.scale = pos, (skala,) * 3
    e.rotation_euler = [math.radians(a) for a in rot]
    return e


def salin(o, pos=None, rot=None, skala=None):
    """Salinan ringan (berbagi bentuk dan bahan), termasuk isi grup."""
    b = o.copy()
    bpy.context.scene.collection.objects.link(b)
    for c in o.children:
        salin(c).parent = b
    if pos is not None:
        b.location = pos
    if rot is not None:
        b.rotation_euler = [math.radians(a) for a in rot]
    if skala is not None:
        b.scale = (skala,) * 3
    return b


def _titik(benda, maks=500):
    """Titik permukaan dunia nyata (setelah semua modifier) untuk pembingkaian dan laporan."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in benda:
        if o.type not in ("MESH", "CURVE") or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        if n:
            a = np.empty(n * 3, dtype=np.float32)
            me.vertices.foreach_get("co", a)
            a = a.reshape(n, 3)[::max(1, n // maks)]
            M = np.array(ev.matrix_world)
            out.append(a @ M[:3, :3].T + M[:3, 3])
        ev.to_mesh_clear()
    return np.concatenate(out) if out else np.zeros((0, 3))


def batas(o):
    """(min, max) kotak pembatas benda atau grup dalam koordinat dunia."""
    p = _titik(_turunan(o), 10 ** 9)
    return tuple(map(float, p.min(0))), tuple(map(float, p.max(0)))


def atas(o):
    """Ketinggian puncak benda, untuk menaruh benda lain di atasnya."""
    return batas(o)[1][2]


class _Padat:
    """Permukaan satu benda dalam koordinat dunia, untuk mengukur seberapa dalam benda lain masuk ke dalamnya."""

    def __init__(self, o):
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        n = len(me.vertices)
        a = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("co", a)
        M = np.array(ev.matrix_world)
        self.v = a.reshape(n, 3) @ M[:3, :3].T + M[:3, 3]
        self.muka = [tuple(f.vertices) for f in me.polygons]
        e = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get("vertices", e)
        ev.to_mesh_clear()
        titik = [self.v]
        if n < 1500:  # balok panjang hanya punya titik di ujungnya, jadi rusuknya ikut diambil sampelnya
            e = e.reshape(-1, 2)
            titik += [self.v[e[:, 0]] * (1 - t) + self.v[e[:, 1]] * t for t in (.2, .4, .6, .8)]
        self.titik = np.concatenate(titik)
        self.min, self.max = self.v.min(0), self.v.max(0)
        self._pohon = None

    @property
    def pohon(self):
        self._pohon = self._pohon or BVHTree.FromPolygons([tuple(x) for x in self.v.tolist()], self.muka)
        return self._pohon

    def dekat(self, q, jarak, maks=600):
        """Apakah ada titik q yang berjarak kurang dari jarak ke permukaan benda ini."""
        q = q[((q > self.min - jarak) & (q < self.max + jarak)).all(1)]
        return any(self.pohon.find_nearest(x, jarak)[0] is not None for x in q[::max(1, len(q) // maks)].tolist())

    def dalam(self, q, maks=300):
        """Jarak terdalam dari titik-titik q yang berada di dalam benda ini."""
        q = q[((q > self.min) & (q < self.max)).all(1)]
        if not len(q):
            return 0.0
        arah, hasil = Vector((.5773, .5211, .6286)).normalized(), 0.0
        for x in q[::max(1, len(q) // maks)].tolist():
            jarak = self.pohon.find_nearest(x)[3]
            if jarak is None or jarak <= hasil:
                continue
            asal, potong = Vector(x), 0
            for _ in range(64):  # jumlah permukaan yang ditembus ganjil berarti titiknya di dalam
                kena = self.pohon.ray_cast(asal, arah)[0]
                if kena is None:
                    break
                potong, asal = potong + 1, kena + arah * 1e-4
            if potong % 2:
                hasil = jarak
        return hasil


def _padatkan(akar):
    """[(nama, bagian-bagiannya)] per benda atau grup."""
    bpy.context.view_layer.update()
    isi = [(o.name, [_Padat(x) for x in _turunan(o) if x.type in ("MESH", "CURVE") and not x.hide_render]) for o in akar]
    return [x for x in isi if x[1]]


def _lepas(isi, tembus, jarak, lantai):
    """Benda yang tidak tersambung ke lantai, langsung maupun lewat benda lain. Jaraknya diukur antar permukaan, bukan antar kotak
    pembatas, karena benda kecil sering berada di dalam kotak benda besar tanpa menyentuhnya. Tanpa lantai, acuannya benda terbesar."""
    pasang = {frozenset(x[:2]) for x in tembus}
    for i, (na, A) in enumerate(isi):
        for nb, B in isi[i + 1:]:
            if any((a.min - jarak < b.max).all() and (b.min - jarak < a.max).all() and (b.dekat(a.titik, jarak) or a.dekat(b.titik, jarak))
                   for a in A for b in B):
                pasang.add(frozenset((na, nb)))
    if lantai:
        sampai = {n for n, P in isi if min(q.min[2] for q in P) <= jarak}
    else:
        sampai = {max(isi, key=lambda x: float(np.prod(np.max([q.max for q in x[1]], 0) - np.min([q.min for q in x[1]], 0))))[0]} if isi else set()
    maju = True
    while maju:
        baru = {n for p in pasang if p & sampai for n in p} - sampai
        sampai |= baru
        maju = bool(baru)
    return {n for n, _ in isi} - sampai


def _tembus(isi, ambang):
    """Pasangan benda (per grup) yang saling masuk lebih dalam dari ambang: [(nama, nama, dalam)]."""
    out = []
    for i, (na, A) in enumerate(isi):
        for nb, B in isi[i + 1:]:
            d = 0.0
            for a in A:
                for b in B:
                    if (a.min < b.max).all() and (b.min < a.max).all():
                        d = max(d, a.dalam(b.titik), b.dalam(a.titik))
            if d > ambang:
                out.append((na, nb, d))
    return sorted(out, key=lambda x: -x[2])


# ------------------------------------------------------------------ adegan

def bingkai(p, az, el, tx, ty, isi, orto=False):
    """Posisi kamera supaya semua titik p memenuhi `isi` dari bingkai. Mengembalikan (pusat, jarak)."""
    p = np.asarray(p, dtype=float)
    a, e = math.radians(az), math.radians(el)
    arah = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])  # pusat ke kamera
    kanan = np.array([math.cos(a), math.sin(a), 0.0])
    naik = np.cross(arah, kanan)
    c = (p.min(0) + p.max(0)) / 2
    jari = float(np.linalg.norm(p - c, axis=1).max()) or 1.0
    d = jari / (min(tx, ty) * isi) + jari
    for _ in range(60):
        q = p - c
        dalam = np.full(len(p), d) if orto else np.maximum(d - q @ arah, d * .02)
        sx, sy = q @ kanan / (dalam * tx), q @ naik / (dalam * ty)
        mx, my = (sx.max() + sx.min()) / 2, (sy.max() + sy.min()) / 2
        c = c + kanan * mx * tx * d + naik * my * ty * d
        besar = max((sx.max() - sx.min()) / 2, (sy.max() - sy.min()) / 2) / isi
        d = max(d * besar ** .8, jari * .2)
    return c, d, arah, kanan, naik


class Adegan:
    """a = Adegan("lanskap", latar="#F6E7D8"); bangun benda; a.kamera(...); a.cahaya(...); a.simpan()
    transparan=True menghasilkan PNG tanpa latar."""

    def __init__(self, ukuran="lanskap", latar="#F6E7D8", transparan=False):
        _cache.clear()
        for kumpulan in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
            for x in list(kumpulan):
                kumpulan.remove(x)
        self.w, self.h = UKURAN[ukuran] if isinstance(ukuran, str) else ukuran
        self.latar, self.transparan = latar, transparan
        self._kam = dict(azimut=22, elevasi=18, lensa=70, isi=.78, geser=(0, 0), blur=0, fokus=None, orto=False)
        self._cah = dict(gaya="lembut", arah=-42, pajanan=0.0)
        self._pang = dict(warna=latar, aktif=not transparan, bhn=None)

    # -- pengaturan
    def kamera(self, azimut=22, elevasi=18, lensa=70, isi=.78, geser=(0, 0), blur=0, fokus=None, orto=False):
        """azimut 0 = tepat di depan, positif = kamera pindah ke kanan. elevasi 90 = dari atas.
        isi = porsi bingkai yang diisi benda. geser = pindahkan benda di bingkai, -1..1 (x kanan, y atas), untuk ruang teks.
        blur 0..1 = latar kabur, titik tajam di benda `fokus`. orto=True untuk gaya isometrik."""
        self._kam = dict(azimut=azimut, elevasi=elevasi, lensa=lensa, isi=isi, geser=geser, blur=blur, fokus=fokus, orto=orto)

    def cahaya(self, gaya="lembut", arah=-42, pajanan=0.0):
        """gaya: lembut | terang | dramatis | senja. arah = sudut lampu utama dari kamera (negatif = kiri).
        Kecerahan disetel otomatis; pajanan menambah atau mengurangi (+0.3 lebih terang)."""
        self._cah = dict(gaya=gaya, arah=arah, pajanan=pajanan)

    def panggung(self, warna=None, bhn=None, aktif=True):
        """Lantai yang melengkung menjadi latar tanpa garis sudut. aktif=False bila kamu membuat ruangan sendiri."""
        self._pang = dict(warna=warna or self.latar, aktif=aktif, bhn=bhn)

    # -- penyusunan
    def _benda(self):
        return [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE") and not o.hide_render and not o.get("latar")]

    def _bangun_panggung(self, R, c):
        az = math.radians(self._kam["azimut"])
        S, D, r = 26 * R, 3.2 * R, 2.2 * R
        prof = [(-S, 0.0), (D, 0.0)] + [(D + r * math.sin(t * math.pi / 32), r - r * math.cos(t * math.pi / 32)) for t in range(1, 17)] + [(D + r, S)]
        bm = bmesh.new()
        kiri, kanan = ([bm.verts.new((x, y, z)) for y, z in prof] for x in (-S, S))
        for i in range(len(prof) - 1):
            bm.faces.new((kiri[i], kanan[i], kanan[i + 1], kiri[i + 1]))
        o = _pasang(_mesh(bm, "backdrop", 80), "backdrop", (c[0], c[1], 0), (0, 0, 0), self._pang["bhn"] or bahan(self._pang["warna"], "doff", Roughness=.85))
        o.rotation_euler[2] = az  # dinding selalu tepat di seberang kamera
        o["latar"] = True

    def _lampu(self, nama, az, el, jarak, ukuran, daya, warna, c):
        d = bpy.data.lights.new(nama, "AREA")
        d.shape, d.size, d.energy, d.color = "DISK", ukuran, daya, _linear(warna)[:3]
        a, e = math.radians(az), math.radians(el)
        v = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        o = bpy.data.objects.new(nama, d)
        bpy.context.scene.collection.objects.link(o)
        o.location = Vector(c) + v * jarak
        o.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
        o.visible_camera = False  # tetap memantul di benda mengilap, tetapi tidak muncul di gambar

    def _bangun_cahaya(self, R, c):
        g = {"lembut": (1.0, .34, .55, .80, 2.6, "#FFF6EA", "#EEF4FF"), "terang": (1.0, .45, .35, .62, 2.8, "#FFFFFF", "#FFFFFF"),
             "dramatis": (1.0, .06, 1.0, .10, 1.3, "#FFF1DD", "#CFE0FF"), "senja": (1.0, .30, .70, .35, 1.6, "#FFD2A1", "#B9CCFF")}
        utama, isi, tepi, dunia, besar, w1, w2 = g[self._cah["gaya"]]
        az, P = self._kam["azimut"], 150.0 * R * R
        self._lampu("key", az + self._cah["arah"], 46, 4 * R, besar * R, P * utama, w1, c)
        self._lampu("fill", az - self._cah["arah"] * 1.2, 22, 5 * R, 4 * R, P * 1.5 * isi, w2, c)
        self._lampu("rim", az + 180 + self._cah["arah"] * .6, 50, 4 * R, 1.4 * R, P * tepi, w2, c)
        w = bpy.context.scene.world or bpy.data.worlds.new("World")
        bpy.context.scene.world = w
        w.use_nodes = True
        b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        b.inputs["Color"].default_value = _linear(campur(self.latar, "#FFFFFF", .5))
        b.inputs["Strength"].default_value = dunia

    def _bangun_kamera(self, p):
        k, sc = self._kam, bpy.context.scene
        d = bpy.data.cameras.new("camera")
        o = bpy.data.objects.new("camera", d)
        sc.collection.objects.link(o)
        sc.camera = o
        d.sensor_fit, d.lens = "HORIZONTAL", k["lensa"]
        tx = d.sensor_width / 2 / k["lensa"]
        ty = tx * self.h / self.w
        c, jarak, arah, kanan, naik = bingkai(p, k["azimut"], k["elevasi"], tx, ty, .94 if self.transparan else k["isi"], k["orto"])
        c = c - kanan * k["geser"][0] * tx * jarak - naik * k["geser"][1] * ty * jarak
        o.location = Vector(c + arah * jarak)
        o.rotation_euler = Matrix((kanan, naik, arah)).transposed().to_euler()
        d.clip_start, d.clip_end = jarak * .01, jarak * 200
        if k["orto"]:
            d.type, d.ortho_scale = "ORTHO", 2 * tx * jarak
        if k["blur"]:
            t = np.array(batas(k["fokus"])).mean(0) if k["fokus"] else np.array(c)
            d.dof.use_dof = True
            d.dof.focus_distance = float(np.dot(np.array(o.location) - t, arah))
            d.dof.aperture_fstop = max(.001, (d.lens / 1000) / (k["blur"] * jarak * .06))
        return jarak

    # -- laporan untuk Claude, yang tidak bisa melihat adegan 3D secara langsung
    def _laporan(self, R):
        akar = [o for o in bpy.context.scene.objects if o.parent is None and not o.get("latar")
                and o.type in ("MESH", "CURVE", "EMPTY")]
        info = [(o.name, *batas(o)) for o in akar if len(_titik(_turunan(o)))]
        self.peringatan = []  # [(benda, masalah)], ikut menentukan lolos tidaknya karya di media.periksa
        lantai = not self.transparan and self._pang["aktif"]
        isi = _padatkan(akar)
        tembus = _tembus(isi, .02 * R)
        lepas = _lepas(isi, tembus, .012 * R, lantai)
        print("Benda (x, y, z terendah -> tertinggi):")
        for nama, a, b in info:
            catatan = ""
            if lantai and a[2] < -.01 * R:
                catatan = "  << tenggelam di lantai %.2f" % -a[2]
            elif nama in lepas:
                catatan = "  << melayang, tidak menyentuh apa pun" if lantai else "  << terpisah, tidak menyentuh benda lain"
            if catatan:
                self.peringatan.append((nama, catatan.strip(" <")))
            print("  %-22s x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f%s" % (nama[:22], a[0], b[0], a[1], b[1], a[2], b[2], catatan))
        for m, n, d in tembus[:12]:
            print("  << %s dan %s saling menembus sedalam %.2f; perbaiki kecuali memang ditancapkan" % (m, n, d))
            self.peringatan.append(("%s | %s" % (m, n), "saling menembus sedalam %.2f" % d))

    def _tulis_laporan(self, gambar, path):
        with open(gambar, "rb") as f:
            kunci = hashlib.sha256(f.read()).hexdigest()[:16]
        d = os.path.join(os.path.dirname(os.path.dirname(path)), "pratinjau")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, os.path.basename(path) + "_laporan.json"), "w", encoding="utf-8") as f:
            json.dump({"berkas": kunci, "peringatan": self.peringatan}, f, ensure_ascii=False, indent=2)

    # -- render
    def _render(self, path, persen, sampel):
        sc = bpy.context.scene
        sc.render.resolution_percentage = persen
        sc.cycles.samples = sampel
        sc.render.filepath = path
        sys.stdout.flush()
        simpan, sunyi = os.dup(1), os.open(os.devnull, os.O_WRONLY)
        os.dup2(sunyi, 1)  # Blender mencetak ribuan baris kemajuan
        try:
            bpy.ops.render.render(write_still=True)
        finally:
            os.dup2(simpan, 1)
            os.close(simpan)
            os.close(sunyi)

    def _setel_pajanan(self):
        """Render mini, ukur bagian terang gambar, lalu setel pajanan supaya jatuh di tingkat yang sama di setiap karya."""
        vs = bpy.context.scene.view_settings
        vs.exposure = 0.0
        # Latar terang wajar lebih terang daripada benda; tanpa penyesuaian ini bendanya ikut meredup.
        r_, g_, b_ = (int(self.latar[i:i + 2], 16) / 255 for i in (1, 3, 5))
        sasaran = .86 if self.transparan else max(.86, min(.95, .2126 * r_ + .7152 * g_ + .0722 * b_ + .04))
        with tempfile.TemporaryDirectory() as t:
            for i in range(3):
                f = os.path.join(t, "u%d%s" % (i, ".png" if self.transparan else ".jpg"))
                self._render(f, max(1, min(100, round(16000 / max(self.w, self.h)))), 16)
                a = baca_gambar(f)
                lum = (a[..., :3] @ np.array([.2126, .7152, .0722], dtype=np.float32))[a[..., 3] > .9]
                v = float(np.percentile(lum, 90)) if lum.size else .8
                koreksi = math.log2((sasaran ** 2.2) / max(v, .02) ** 2.2)
                vs.exposure += max(-3, min(3, koreksi))
                if abs(koreksi) < .08:
                    break
        vs.exposure += self._cah["pajanan"]

    def _lembar_sudut(self, hasil, p, tujuan, sampel):
        """Satu gambar 3 x 2 supaya kesalahan yang tersembunyi dari kamera utama terlihat.
        Atas: hasil, depan, samping kanan. Bawah: belakang, atas, ukuran kecil di atas putih dan gelap."""
        T, sela, abu_ = 480, 8, np.array((.36, .37, .40), dtype=np.float32)
        sc = bpy.context.scene
        for o in sc.objects:
            if o.get("latar"):
                o.hide_render = True  # dinding panggung menutupi kamera belakang
        sc.render.film_transparent = True
        sc.render.resolution_x = sc.render.resolution_y = T
        im = sc.render.image_settings
        im.file_format, im.color_mode, im.color_depth = "PNG", "RGBA", "8"
        d = bpy.data.cameras.new("angle")
        cam = bpy.data.objects.new("angle", d)
        sc.collection.objects.link(cam)
        sc.camera, d.type = cam, "ORTHO"  # tanpa perspektif, celah dan tembusan lebih mudah dilihat
        ubin = []
        with tempfile.TemporaryDirectory() as t:
            for i, (az, el) in enumerate(((0, 0), (90, 0), (180, 0), (0, 89.9))):
                c, jarak, arah, kanan, naik = bingkai(p, az, el, .25, .25, .90, True)
                cam.location = Vector(c + arah * jarak)
                cam.rotation_euler = Matrix((kanan, naik, arah)).transposed().to_euler()
                d.clip_start, d.clip_end, d.ortho_scale = jarak * .001, jarak * 10, .5 * jarak
                f = os.path.join(t, "s%d.png" % i)
                self._render(f, 100, sampel)
                a = baca_gambar(f)
                ubin.append(a[..., :3] * a[..., 3:] + abu_ * (1 - a[..., 3:]))
        a = baca_gambar(hasil)

        def muat(sisi, alas):  # hasil jadi, diperkecil supaya pas di ubin
            k = max(a.shape[:2]) / sisi
            h, w = int(a.shape[0] / k), int(a.shape[1] / k)
            n = max(1, int(k))
            b = a[:a.shape[0] // n * n, :a.shape[1] // n * n].reshape(a.shape[0] // n, n, a.shape[1] // n, n, 4).mean((1, 3)) if n > 1 else a
            for sumbu, m in ((0, h), (1, w)):  # haluskan sisa pengecilan supaya garis miring tidak bergerigi
                q = np.linspace(0, b.shape[sumbu] - 1, m)
                i, j = np.floor(q).astype(int), np.ceil(q).astype(int)
                f = (q - i).reshape((-1, 1, 1) if sumbu == 0 else (1, -1, 1)).astype(np.float32)
                b = b.take(i, sumbu) * (1 - f) + b.take(j, sumbu) * f
            return b[..., :3] * b[..., 3:] + np.array(alas, dtype=np.float32) * (1 - b[..., 3:])

        def tengah(isi, w, h, alas):
            u = np.ones((h, w, 3), dtype=np.float32) * np.array(alas, dtype=np.float32)
            y, x = (h - isi.shape[0]) // 2, (w - isi.shape[1]) // 2
            u[y:y + isi.shape[0], x:x + isi.shape[1]] = isi
            return u

        putih, hitam = (1, 1, 1), (.12, .14, .20)
        kecil = np.concatenate([tengah(muat(160, w), T // 2, T, w) for w in (putih, hitam)], axis=1)
        ubin = [tengah(muat(T, putih), T, T, putih), ubin[0], ubin[1], ubin[2], ubin[3], kecil]
        lembar = np.zeros((2 * T + sela, 3 * T + 2 * sela, 3), dtype=np.float32)
        for i, u in enumerate(ubin):
            y, x = i // 3 * (T + sela), i % 3 * (T + sela)
            lembar[y:y + T, x:x + T] = u
        os.makedirs(os.path.dirname(tujuan), exist_ok=True)
        tulis_png(lembar, tujuan)

    def simpan(self, path=None, sudut=True):
        """Render ke karya/<id>. Mode draf (kecil, cepat) atau final diatur oleh 'ms gambar ... --final'."""
        path = path or os.environ["MSTOCK_KELUAR"]
        final = os.environ.get("MSTOCK_MODE") == "final"
        sc = bpy.context.scene
        p = _titik(self._benda(), 2000)
        if not len(p):
            raise RuntimeError("Adegan kosong: belum ada benda yang dibuat")
        c = (p.min(0) + p.max(0)) / 2
        R = float(np.linalg.norm(p - c, axis=1).max())
        if self._pang["aktif"]:
            self._bangun_panggung(R, c)
        self._bangun_cahaya(R, c)
        self._bangun_kamera(p)
        self._laporan(R)

        sc.render.engine = "CYCLES"
        gpu = pakai_gpu(sc)
        sc.cycles.use_denoising = True
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = (.012 if gpu else .04) if final else .05
        sc.render.use_persistent_data = True  # render ukur pajanan dan render utama berbagi data adegan
        sc.render.resolution_x, sc.render.resolution_y = self.w, self.h
        sc.render.film_transparent = self.transparan
        for v in ("Khronos PBR Neutral", "Standard"):  # menjaga warna tetap cerah sesuai palet
            try:
                sc.view_settings.view_transform = v
                break
            except TypeError:
                pass
        for s in ("date", "time", "render_time", "frame", "memory", "hostname", "camera", "scene", "filename", "lens", "marker"):
            if hasattr(sc.render, "use_stamp_" + s):
                setattr(sc.render, "use_stamp_" + s, False)  # jangan titipkan nama file atau komputer di metadata gambar
        im = sc.render.image_settings
        if self.transparan:
            im.file_format, im.color_mode, im.color_depth = "PNG", "RGBA", "8"
        else:
            im.file_format, im.color_mode, im.quality = "JPEG", "RGB", 96

        mulai = time.time()
        try:
            self._setel_pajanan()
        except RuntimeError as e:
            if not gpu:
                raise
            print("GPU gagal saat render ukur (%s). Memakai CPU." % str(e).strip())
            sc.cycles.device, gpu = "CPU", None
            self._setel_pajanan()
        out = path + (".png" if self.transparan else ".jpg")
        mp = self.w * self.h / 1e6
        if final:
            # CPU jauh lebih lambat, jadi ukurannya diturunkan. Tetap render asli, bukan hasil pembesaran.
            persen, sampel = (100, 384) if gpu else (math.ceil(100 * math.sqrt(min(1, 4.5 / mp))), 64)
        else:
            persen, sampel = min(100, math.ceil((150000 if gpu else 100000) / max(self.w, self.h))), 64 if gpu else 36
        try:
            self._render(out, persen, sampel)
        except RuntimeError as e:
            if not gpu:
                raise
            print("Render GPU gagal (%s). Mengulang dengan CPU pada ukuran lebih kecil." % str(e).strip())
            sc.cycles.device, gpu = "CPU", None
            self._render(out, min(persen, math.ceil(100 * math.sqrt(min(1, 4.5 / mp)))), min(sampel, 64))
        if final:
            blend = os.path.join(os.path.dirname(os.path.dirname(path)), "gambar", os.path.basename(path) + ".blend")
            if os.path.isdir(os.path.dirname(blend)):
                bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True, copy=True)
        lama = time.time() - mulai
        if sudut:
            self._tulis_laporan(out, path)
            tujuan = os.path.join(os.path.dirname(os.path.dirname(path)), "pratinjau", os.path.basename(path) + "_sudut.png")
            self._lembar_sudut(out, p, tujuan, 24 if gpu else 12)
        self.perangkat, self.lama = gpu, lama
        print("%s | %s | %s | pajanan %+.1f | %.0f detik" % (
            out, "final" if final else "draf", gpu or "CPU", sc.view_settings.exposure, lama))


def pakai_gpu(sc):
    """Aktifkan GPU terbaik yang ada. Mengembalikan namanya, atau None bila hanya CPU."""
    sc.cycles.device = "CPU"
    if os.environ.get("MSTOCK_CPU"):
        return None
    try:
        pref = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return None
    for jenis in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            ada = [d for d in pref.get_devices_for_type(jenis) if d.type == jenis]
            if not ada:
                continue
            pref.compute_device_type = jenis
            for d in pref.devices:
                d.use = d.type == jenis
            sc.cycles.device = "GPU"
            return "%s %s" % (jenis, ada[0].name)
        except Exception as e:  # driver bermasalah tidak boleh menghentikan produksi
            print("GPU %s dilewati: %s" % (jenis, e))
    return None


# ------------------------------------------------------------------ baca dan tulis gambar

def baca_gambar(path):
    """Array tinggi x lebar x 4 (RGBA 0..1), baris pertama = atas."""
    im = bpy.data.images.load(os.path.abspath(path), check_existing=False)
    try:
        w, h = im.size
        n = im.channels
        a = np.empty(w * h * n, dtype=np.float32)
        im.pixels.foreach_get(a)
    finally:
        bpy.data.images.remove(im)
    a = a.reshape(h, w, n)[::-1]
    if n == 4:
        return a
    out = np.ones((h, w, 4), dtype=np.float32)
    out[..., :3] = a[..., :3] if n >= 3 else a[..., :1]
    return out


def tulis_png(a, path):
    h, w = a.shape[:2]
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), dtype=a.dtype)], axis=2)
    im = bpy.data.images.new("keluaran", w, h, alpha=True)
    try:
        im.pixels.foreach_set(np.ascontiguousarray(a[::-1], dtype=np.float32).ravel())
        im.filepath_raw, im.file_format = os.path.abspath(path), "PNG"
        im.save()
    finally:
        bpy.data.images.remove(im)
