# Contoh teknik dari uji skill. Pelajari cara menyusunnya, tetapi jangan tiru konsep, susunan, atau paletnya:
# karya yang mirip satu sama lain adalah penyebab blokir terbesar di Adobe Stock.
from blkit import *

PASIR, LANGIT, KORAL, TEAL, KUNING, KRIM, KAYU = "#EBCFA3", "#CDE9EC", "#E8674F", "#1F7F88", "#F6BD4E", "#FFF5E6", "#C08A58"
a = Adegan("lanskap", latar=LANGIT)
kayu, kain1, kain2 = bahan(KAYU, "doff", Roughness=.45), bahan(KORAL, "kain"), bahan(KRIM, "kain")

# pulau pasir
pasir = ekstrusi(svgkit.gumpal((-100, 5), (-62, -48), (10, -58), (74, -44), (104, 6), (66, 50), (-8, 46), (-70, 48)), 5.3, .30, (0, 0, 0), bahan(PASIR, "tanahliat"), bulat=.13, tegak=False, nama="sand")
z = .30

# kursi pantai: rangka miring dan kain melengkung
k = []
for x in (-.62, .62):
    k.append(tabung([(x, -.75, 0), (x, .85, 1.55)], .045, kayu, lurus=True, nama="frame back"))
    k.append(tabung([(x * .93, .80, 0), (x * .93, -.80, .80)], .045, kayu, lurus=True, nama="frame seat"))
for y, zz in ((-.80, .80), (.85, 1.55), (.80, .03), (-.72, .03)):
    k.append(tabung([(-.66, y, zz), (.66, y, zz)], .042, kayu, lurus=True, nama="bar"))
jalur = 7
kv = svgkit.kurva((-.80, .82), (-.55, .56), (-.22, .40), (.10, .46), (.42, .86), (.66, 1.24), (.85, 1.57))
P = [kv.titik(t / 40)[0] for t in range(41)]
for i in range(jalur):
    x0, x1 = -.55 + 1.10 * i / jalur, -.55 + 1.10 * (i + 1) / jalur
    k.append(lembar([[(x, y, zz) for y, zz in P] for x in (x0, x1)], .03, kain1 if i % 2 == 0 else kain2, nama="fabric"))
kursi = grup(k, (-.35, .15, z), (0, 0, -24), 1.05, "beach chair")

# koper
badan = bahan(TEAL, "plastik")
s = [kotak((.95, .42, 1.15), (0, 0, .09), badan, .13, nama="case")]
for i in range(5):
    s.append(kotak((.05, .46, .92), (-.30 + i * .15, 0, .20), bahan(gelap(TEAL, .12), "plastik"), .022, nama="rib"))
s += [tabung([(-.17, 0, 1.22), (-.17, 0, 1.62), (.17, 0, 1.62), (.17, 0, 1.22)], .026, bahan("#C9D2D6", "logam"), lurus=True, nama="handle"),
      kotak((.44, .09, .075), (0, 0, 1.585), bahan("#2B3440", "karet"), .035, nama="grip")]
for x in (-.34, .34):
    s.append(silinder(.075, .07, (x - .035, 0, .075), bahan("#2B3440", "karet"), .02, rot=(0, 90, 0), nama="wheel"))
koper = grup(s, (1.12, .30, z), (0, 0, 16), 1.0, "suitcase")

# jam weker
j = [silinder(.30, .16, (0, .08, .36), bahan(KUNING, "plastik"), .035, rot=(90, 0, 0), nama="clock body"),
     silinder(.245, .02, (0, -.075, .36), bahan(KRIM, "doff"), .004, rot=(90, 0, 0), nama="clock face")]
for h in range(12):
    t = math.radians(h * 30)
    j.append(bola(.013, (.205 * math.sin(t), -.10, .36 + .205 * math.cos(t) - .013), bahan("#2B3440"), nama="tick"))
j += [tabung([(0, -.105, .36), (0, -.105, .52)], .012, bahan("#2B3440"), lurus=True, nama="hand"), tabung([(0, -.105, .36), (.10, -.105, .40)], .014, bahan("#2B3440"), lurus=True, nama="hand"),
      bola(.026, (0, -.115, .334), bahan(KORAL, "plastik"), nama="pin")]
for sgn in (-1, 1):
    j.append(putaran([(.115, 0), (.10, .05), (.05, .09), (0, .10)], (sgn * .17, 0, .60), bahan("#D9C27A", "logam"), .02, rot=(0, sgn * 32, 0), nama="bell"))
    j.append(tabung([(sgn * .14, 0, .12), (sgn * .22, 0, .015)], .024, bahan("#D9C27A", "logam"), lurus=True, nama="foot"))
jam = grup(j, (.42, -.95, z), (0, 0, 14), 1.15, "alarm clock")

# payung
p = [tabung([(0, 0, 0), (0, 0, 2.75)], .04, kayu, lurus=True, nama="pole")]
N = 10
for i in range(N):
    p.append(lembar([[(1.45 * q / 14 * math.cos(2 * math.pi * (i + f / 10) / N), 1.45 * q / 14 * math.sin(2 * math.pi * (i + f / 10) / N),
                       2.72 - .62 * (q / 14) ** 1.9 - .035 * math.sin(math.pi * f / 10) * q / 14) for f in range(11)] for q in range(15)],
                    .025, bahan(KUNING, "kain") if i % 2 else kain2, nama="canopy"))
p.append(bola(.07, (0, 0, 2.70), bahan(KORAL, "plastik"), nama="tip"))
payung = grup(p, (-1.05, .85, z - .1), (6, -12, 0), 1.0, "umbrella")

# bintang laut
bl = haluskan(ekstrusi(svgkit.bintang(0, 0, 100, 42, bulat=16), .46, .12, (-1.35, -.85, z), bahan(KORAL, "tanahliat"), tegak=False, rot=(0, 0, 20), nama="starfish"), 1)

a.kamera(azimut=20, elevasi=17, lensa=70, isi=.74, geser=(.12, 0))
a.cahaya("lembut", arah=-46)
a.simpan()
