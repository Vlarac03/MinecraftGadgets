"""Logo de Minecraft Gadgets: canya de pescar (amb el suro) i pic creuats, en píxels, centrats.

Regenera icona.ico i docs/logo.png:  python logo.py
"""
import math

from PIL import Image, ImageDraw

N = 32                       # el dibuix es fa en una graella de 32x32 píxels i s'amplia
CONTORN = (22, 22, 26, 255)
FUSTA = [(160, 116, 66, 255), (112, 76, 38, 255)]            # clar, fosc
DIAMANT = [(110, 236, 222, 255), (52, 170, 170, 255)]
FIL = (225, 225, 225, 255)
ROIG, BLANC = (232, 58, 70, 255), (246, 246, 246, 255)

dib = {}                     # (x, y) -> color


def punt(x, y, color):
    dib[(round(x), round(y))] = color


def recta(a, b, colors, gruix=2):
    """Línia diagonal amb una cara clara i una de fosca."""
    (x0, y0), (x1, y1) = a, b
    n = max(abs(x1 - x0), abs(y1 - y0))
    for i in range(n + 1):
        x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
        punt(x, y, colors[0])
        if gruix > 1:
            punt(x + 1, y, colors[1])


# pic: mànec de baix a l'esquerra cap a dalt a la dreta, i el cap perpendicular al final
recta((6, 26), (21, 11), FUSTA)
fx, fy = 21.5, 10.5          # on acaba el mànec
for k in range(-30, 31):
    t = k / 4.0
    bx = fx + t * 0.7071 + (-t * t / 20) * 0.7071      # cap en arc: el mig surt cap enfora,
    by = fy + t * 0.7071 - (-t * t / 20) * 0.7071      # les puntes tornen cap al mànec
    for gruix in (-1.4, -0.7, 0, 0.7, 1.4):
        punt(bx + gruix * 0.7071, by - gruix * 0.7071, DIAMANT[0] if gruix < 0.7 else DIAMANT[1])
# canya: de baix a la dreta cap a dalt a l'esquerra, amb el fil i el suro penjant
recta((25, 26), (9, 10), FUSTA)
for y in range(10, 20):
    punt(8, y, FIL)
for dx in (-1, 0, 1):
    for dy, color in ((0, ROIG), (1, ROIG), (2, BLANC), (3, BLANC)):
        punt(8 + dx, 20 + dy, color)

# contorn fosc d'1 píxel i centrat exacte a la graella
for (x, y) in list(dib):
    for ex in (-1, 0, 1):
        for ey in (-1, 0, 1):
            dib.setdefault((x + ex, y + ey), CONTORN)
xs, ys = [p[0] for p in dib], [p[1] for p in dib]
mx, my = (N - 1 - (min(xs) + max(xs))) // 2, (N - 1 - (min(ys) + max(ys))) // 2
px = Image.new("RGBA", (N, N), (0, 0, 0, 0))
for (x, y), color in dib.items():
    px.putpixel((x + mx, y + my), color)

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
fons = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(fons)
for y in range(S):            # fons fosc com l'app, una mica més clar a dalt
    v = int(52 - 26 * y / S)
    d.line([(0, y), (S, y)], fill=(v, v, v + 4, 255))
masc = Image.new("L", (S, S), 0)
ImageDraw.Draw(masc).rounded_rectangle((24, 24, S - 24, S - 24), radius=220, fill=255)
img.paste(fons, (0, 0), masc)
bbox = px.getbbox()
cel = 28                      # 28 px per píxel del dibuix
amplada, alcada = (bbox[2] - bbox[0]) * cel, (bbox[3] - bbox[1]) * cel
gran = px.crop(bbox).resize((amplada, alcada), Image.NEAREST)
img.alpha_composite(gran, ((S - amplada) // 2, (S - alcada) // 2))   # centrat de debò (mides del dibuix)
img.resize((512, 512), Image.LANCZOS).save("docs/logo.png")
img.resize((256, 256), Image.LANCZOS).save("icona.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
