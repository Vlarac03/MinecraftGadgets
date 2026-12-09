"""Logo de Minecraft Gadgets: engranatge de píxels verd amb el suro al mig i el cursor del clicker."""
import math

from PIL import Image, ImageDraw

N = 32                       # el dibuix es fa en una graella de 32x32 píxels i s'amplia
px = Image.new("RGBA", (N, N), (0, 0, 0, 0))
cx = cy = 14.5
for y in range(N):
    for x in range(N):
        dx, dy = x + 0.5 - cx, y + 0.5 - cy
        d = math.hypot(dx, dy)
        a = math.degrees(math.atan2(dy, dx)) % 45
        dent = min(a, 45 - a) < 10 and d <= 13.6
        if 4.6 < d <= 10.4 or (dent and d > 9):
            llum = (-dx - dy) / 20   # llum de dalt a l'esquerra
            g = max(0.0, min(1.0, 0.55 + llum))
            px.putpixel((x, y), (int(35 + 60 * g), int(134 + 97 * g), int(54 + 81 * g), 255))
        elif d <= 4.6:              # el suro: meitat vermella, meitat blanca
            px.putpixel((x, y), (230, 57, 70, 255) if dy < 0 else (245, 245, 245, 255))

# cursor del clicker (1 = vora negra, 2 = blanc)
CURSOR = [
    "1",
    "11",
    "121",
    "1221",
    "12221",
    "122221",
    "1222221",
    "12222221",
    "122222221",
    "1222222221",
    "12222211111",
    "1221221",
    "121 1221",
    "11  1221",
    "1    1221",
    "     1221",
    "      11",
]
ox, oy = 18, 13
for j, fila in enumerate(CURSOR):
    for i, c in enumerate(fila):
        if c != " ":
            px.putpixel((ox + i, oy + j), (20, 20, 24, 255) if c == "1" else (255, 255, 255, 255))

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
dib = px.resize((864, 864), Image.NEAREST)
img.alpha_composite(dib, (80, 80))
img.resize((512, 512), Image.LANCZOS).save("docs/logo.png")
img.resize((256, 256), Image.LANCZOS).save("icona.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
