from PIL import Image, ImageDraw, ImageFilter
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
# fons: quadrat arrodonit amb degradat de cel (dalt) a aigua fosca (baix)
fons = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(fons)
for y in range(S):
    t = y / S
    if t < 0.56:
        c = (int(40 + 40 * t), int(110 + 90 * t), int(190 + 40 * t))
    else:
        u = (t - 0.56) / 0.44
        c = (int(18 - 8 * u), int(84 - 40 * u), int(150 - 60 * u))
    d.line([(0, y), (S, y)], fill=c + (255,))
masc = Image.new("L", (S, S), 0)
ImageDraw.Draw(masc).rounded_rectangle((24, 24, S - 24, S - 24), radius=220, fill=255)
img.paste(fons, (0, 0), masc)
d = ImageDraw.Draw(img)
aigua = int(S * 0.56)
# ones a la superfície
for i, (rx, w) in enumerate(((330, 22), (230, 18), (140, 16))):
    d.ellipse((S/2 - rx, aigua + 40 - rx*0.18, S/2 + rx, aigua + 40 + rx*0.18),
              outline=(170, 220, 255, 150 - i * 25), width=w)
# fil de pescar, corbat, des de dalt a la dreta fins al suro
cx, cy, r = S / 2, aigua - 70, 190
punta = cy - r - 110
fil = [(S * 0.93 - (S * 0.93 - S / 2) * t, 70 + (punta - 70) * t * t) for t in [i / 60 for i in range(61)]]
d.line(fil, fill=(25, 30, 40, 255), width=14, joint="curve")
# suro: tija, meitat vermella, franja blanca, meitat blanca
d.rounded_rectangle((cx - 16, cy - r - 120, cx + 16, cy - r + 20), radius=14, fill=(40, 40, 48, 255))
d.pieslice((cx - r, cy - r, cx + r, cy + r), 180, 360, fill=(230, 57, 70, 255))
d.pieslice((cx - r, cy - r, cx + r, cy + r), 0, 180, fill=(245, 245, 245, 255))
d.rectangle((cx - r, cy - 14, cx + r, cy + 14), fill=(255, 255, 255, 255))
# brillantor
d.ellipse((cx - r * 0.6, cy - r * 0.74, cx - r * 0.28, cy - r * 0.46), fill=(255, 150, 158, 255))
# la part de sota l'aigua, tenyida de blau
sota = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(sota).rectangle((0, aigua + 40, S, S), fill=(20, 80, 160, 120))
m2 = Image.new("L", (S, S), 0)
ImageDraw.Draw(m2).pieslice((cx - r, cy - r, cx + r, cy + r), 0, 180, fill=255)
img.paste(Image.alpha_composite(img, sota), (0, 0), Image.composite(m2, Image.new("L", (S, S), 0), m2).point(lambda v: v))
img.resize((512, 512), Image.LANCZOS).save("docs/logo.png")
img.resize((256, 256), Image.LANCZOS).save("icona.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
