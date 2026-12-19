"""Accions automàtiques als menús del servidor per al Clicker (/shop en minar i /encantamientos en pegar)."""
import ctypes
import random
import time
from ctypes import wintypes

from PIL import ImageChops

import pesca
from pesca import user32
from registre import log

TIPUS_LLIBRE = ("pico", "espada", "pala", "hacha", "arco", "azada", "cana", "armadura")
NIVELLS_LLIBRE = (30, 60, 90)

# posicions en punts de GUI respecte del centre de la finestra (cx, cy)
SHOP_RECURSOS = (5, -75)
SHOP_BLOQUES = (-50, -70)
SHOP_TIERRA = (55, -30)
SHOP_EMBUT = (19, 1)
SHOP_VOLVER = (-1, 4)

ENC_TIPUS = {
    "pico": (-65, -65),
    "espada": (-18, -65),
    "pala": (27, -65),
    "hacha": (64, -65),
    "arco": (-65, -34),
    "azada": (-27, -34),
    "cana": (9, -34),
    "armadura": (54, -34),
}
ENC_NIVELL = {30: (-50, -41), 60: (0, -41), 90: (52, -41)}
ENC_COMPRAR = (-2, -16)
ENC_CONFIRMAR = (-45, -36)

# plantilla 5x7 dels dígits 0-9 de la font de Minecraft (llegida del joc real)
DIGITS = {
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "2": (".###.", "#...#", "....#", "..##.", ".#...", "#...#", "#####"),
    "3": (".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."),
    "4": ("...##", "..#.#", ".#..#", "#...#", "#####", "....#", "....#"),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": ("..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "#...#", "....#", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."),
}


def _es_verd_xp(rgb):
    r, g, b = rgb
    return g >= 200 and 80 <= r <= 175 and b <= 75


def _coincideix_digit(bloc):
    millor, dist_min = None, 99
    for d, pat in DIGITS.items():
        dist = sum(bloc[y][x] != pat[y][x] for y in range(7) for x in range(5))
        if dist < dist_min:
            millor, dist_min = d, dist
    return millor if dist_min <= 2 else None


def nivell_xp(img, escala):
    """Llegeix el número verd de nivell sobre la barra d'experiència, o None si no es veu."""
    w, h = img.size
    e = max(1, int(escala))
    mig = e // 2
    cx = w // 2
    if cx - 24 * e < 0 or cx + 25 * e >= w or h - 35 * e < 0:
        return None
    files = []
    for gy in range(-35, -28):
        y = h + gy * e + mig
        fila = "".join("#" if _es_verd_xp(img.getpixel((cx + gx * e + mig, y))) else "." for gx in range(-24, 25))
        files.append(fila)
    cols = len(files[0])
    # separa els blocs de columnes seguides que tenen píxels verds
    blocs, inici = [], None
    for x in range(cols):
        te = any(files[y][x] == "#" for y in range(7))
        if te and inici is None:
            inici = x
        elif not te and inici is not None:
            blocs.append((inici, x))
            inici = None
    if inici is not None:
        blocs.append((inici, cols))
    if not blocs:
        return None
    digits = []
    for x0, x1 in blocs:
        if not 2 <= x1 - x0 <= 6:
            return None
        # ajusta a 5 columnes (l'1 o dígits estrets s'alineen dins 5x7; si fa 6, retalla a 5)
        ample = x1 - x0
        pat = []
        for y in range(7):
            tros = files[y][x0:x1]
            if ample < 5:
                esq = (5 - ample) // 2
                tros = "." * esq + tros + "." * (5 - ample - esq)
            elif ample > 5:
                tros = tros[:5]
            pat.append(tros)
        # per dígits estrets (com '1' de 3 o 5 px), prova també totes les alineacions dins 5 columnes
        d = _coincideix_digit(pat)
        if d is None and ample < 5:
            for offset in range(5 - ample + 1):
                alt = ["." * offset + files[y][x0:x1] + "." * (5 - ample - offset) for y in range(7)]
                d = _coincideix_digit(alt)
                if d is not None:
                    break
        if d is None:
            return None
        digits.append(d)
    return int("".join(digits))


def enviar_ordre(hwnd, ordre):
    """Obre el xat amb T, escriu l'ordre i prem Enter."""
    pesca.tecla(0x54, 0x14, random.uniform(0.05, 0.09))  # T
    time.sleep(random.uniform(0.32, 0.45))
    for c in ordre:
        user32.SendMessageW(hwnd, 0x0102, ord(c), 0)  # WM_CHAR
        time.sleep(random.uniform(0.02, 0.04))
    time.sleep(random.uniform(0.12, 0.22))
    pesca.tecla(0x0D, 0x1C, random.uniform(0.04, 0.07))  # Enter


def _amb_dpi(fn):
    user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    abans = user32.SetThreadDpiAwarenessContext(-4)
    try:
        return fn()
    finally:
        user32.SetThreadDpiAwarenessContext(abans)


def _mida_client(hwnd):
    def llegeix():
        r = wintypes.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(r))
        pt = wintypes.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        return pt.x, pt.y, r.right, r.bottom

    return _amb_dpi(llegeix)


def moure_gui(hwnd, dx, dy, escala):
    """Mou el cursor al punt (dx, dy) en unitats GUI des del centre de la finestra."""
    ox, oy, w, h = _mida_client(hwnd)
    e = escala or pesca.ESCALA
    sx = ox + w // 2 + round(dx * e)
    sy = oy + h // 2 + round(dy * e)
    _amb_dpi(lambda: user32.SetCursorPos(sx, sy))


def clicar_ara():
    """Fa un clic esquerre allà on és el cursor ara mateix."""
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(random.uniform(0.05, 0.08))
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP


def clicar_gui(hwnd, dx, dy, escala):
    """Mou el cursor al punt (dx, dy) en unitats GUI des del centre i fa un clic esquerre."""
    moure_gui(hwnd, dx, dy, escala)
    time.sleep(0.12)
    clicar_ara()


def tancar_menu(hwnd):
    """Si queda algun menú obert (cursor visible), prem Esc i espera que es tanqui."""
    for _ in range(3):
        if not pesca.cursor_visible():
            return True
        pesca.tecla(0x1B, 0x01, 0.05)  # Esc
        fi = time.time() + 0.5
        while time.time() < fi:
            if not pesca.cursor_visible():
                return True
            time.sleep(0.05)
    return not pesca.cursor_visible()


def zona_menu(img, escala):
    """Retalla la zona central del menú i la redueix per comparar pantalles de pressa."""
    w, h = img.size
    e = max(1, int(escala))
    cx, cy = w // 2, h // 2
    caixa = (max(0, cx - 88 * e), max(0, cy - 110 * e), min(w, cx + 88 * e), min(h, cy + 40 * e))
    return img.crop(caixa).resize((64, 48)).convert("RGB")


def _dif_zones(a, b):
    dif = ImageChops.difference(a, b)
    n = a.size[0] * a.size[1] * 3
    return sum(sum(px) for px in dif.getdata()) / n


def espera_canvi(hwnd, abans_zona, escala, timeout=4.0, llindar=18.0, capturar=None):
    """Espera que la zona del menú canviï respecte d'abans_zona; torna la nova zona o None."""
    cap = capturar or pesca.capturar
    fi = time.time() + timeout
    while time.time() < fi:
        try:
            nova = zona_menu(cap(hwnd), escala)
        except OSError:
            time.sleep(0.08)
            continue
        if _dif_zones(abans_zona, nova) >= llindar:
            return nova
        time.sleep(0.08)
    return None


def amb_joc_al_davant(hwnd, accio, tancar=None):
    """Porta el joc al davant (sense clicar per no trencar res), executa accio() i torna on eres."""
    tanca = tancar or tancar_menu
    abans = user32.GetForegroundWindow()
    cursor = pesca._Punt()
    user32.GetCursorPos(ctypes.byref(cursor))
    if abans != hwnd:
        user32.mouse_event(0x0001, 0, 0, 0, 0)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.25)
    try:
        return accio()
    finally:
        tanca(hwnd)
        time.sleep(0.1)
        if abans and abans != hwnd:
            pesca.al_fons(hwnd)
            user32.SetForegroundWindow(abans)
            time.sleep(0.1)
            user32.SetCursorPos(cursor.x, cursor.y)


def _clicar_i_esperar(hwnd, dx, dy, e, cap, esp, clicar, dormir):
    """Mou sobre el botó (ja amb tooltip visible), captura, clica i espera el canvi de menú."""
    if clicar is None:
        moure_gui(hwnd, dx, dy, e)
        dormir(random.uniform(0.12, 0.22))
        abans = zona_menu(cap(hwnd), e)
        clicar_ara()
    else:
        abans = zona_menu(cap(hwnd), e)
        clicar(hwnd, dx, dy, e)
    nova = esp(abans, 4.0, 18.0)
    if nova is not None:
        dormir(random.uniform(0.24, 0.42))
    return nova


def _clicar_punt(hwnd, dx, dy, e, clicar, dormir):
    if clicar is None:
        moure_gui(hwnd, dx, dy, e)
        dormir(random.uniform(0.12, 0.22))
        clicar_ara()
    else:
        clicar(hwnd, dx, dy, e)


def vendre_shop(hwnd, escala=None, *, capturar=None, enviar=None, clicar=None, tancar=None, espera=None,
                al_davant=None, dormir=time.sleep):
    """Executa /shop -> Recursos -> Embut -> Volver -> Bloques -> Tierra y piedra -> Embut -> Esc."""
    e = escala or pesca.ESCALA
    cap = capturar or pesca.capturar
    env = enviar or enviar_ordre
    tanca = tancar or tancar_menu
    esp = espera or (lambda z, tout=4.0, ll=18.0: espera_canvi(hwnd, z, e, timeout=tout, llindar=ll, capturar=cap))
    davant = al_davant or (lambda h, fn: amb_joc_al_davant(h, fn, tancar=tanca))

    def flux():
        z0 = zona_menu(cap(hwnd), e)
        env(hwnd, "/shop")
        if esp(z0, 5.0, 20.0) is None:
            log.info("Shop: no s'ha obert /shop")
            return False
        dormir(random.uniform(0.28, 0.45))
        if _clicar_i_esperar(hwnd, *SHOP_RECURSOS, e, cap, esp, clicar, dormir) is None:
            log.info("Shop: no s'ha obert Recursos")
            return False
        _clicar_punt(hwnd, *SHOP_EMBUT, e, clicar, dormir)
        dormir(random.uniform(0.48, 0.72))
        if _clicar_i_esperar(hwnd, *SHOP_VOLVER, e, cap, esp, clicar, dormir) is None:
            log.info("Shop: no ha tornat a Categorías")
            return False
        if _clicar_i_esperar(hwnd, *SHOP_BLOQUES, e, cap, esp, clicar, dormir) is None:
            log.info("Shop: no s'ha obert Bloques")
            return False
        if _clicar_i_esperar(hwnd, *SHOP_TIERRA, e, cap, esp, clicar, dormir) is None:
            log.info("Shop: no s'ha obert Tierra y piedra")
            return False
        _clicar_punt(hwnd, *SHOP_EMBUT, e, clicar, dormir)
        dormir(random.uniform(0.48, 0.72))
        tanca(hwnd)
        log.info("Shop: venda completada")
        return True

    return bool(davant(hwnd, flux))


def comprar_llibre(hwnd, tipus, nivell, escala=None, *, capturar=None, enviar=None, clicar=None, tancar=None,
                   espera=None, al_davant=None, cursor_vis=None, dormir=time.sleep):
    """Executa /encantamientos -> tipus -> raresa (30/60/90) -> Comprar -> Confirmar."""
    if tipus not in ENC_TIPUS or nivell not in ENC_NIVELL:
        return False
    e = escala or pesca.ESCALA
    cap = capturar or pesca.capturar
    env = enviar or enviar_ordre
    tanca = tancar or tancar_menu
    cvis = cursor_vis or pesca.cursor_visible
    esp = espera or (lambda z, tout=4.0, ll=18.0: espera_canvi(hwnd, z, e, timeout=tout, llindar=ll, capturar=cap))
    davant = al_davant or (lambda h, fn: amb_joc_al_davant(h, fn, tancar=tanca))

    def flux():
        z0 = zona_menu(cap(hwnd), e)
        env(hwnd, "/encantamientos")
        if esp(z0, 5.0, 20.0) is None:
            log.info("Encantamientos: no s'ha obert el menú")
            return False
        dormir(random.uniform(0.28, 0.45))
        if _clicar_i_esperar(hwnd, *ENC_TIPUS[tipus], e, cap, esp, clicar, dormir) is None:
            log.info("Encantamientos: no s'ha obert %s", tipus)
            return False
        if _clicar_i_esperar(hwnd, *ENC_NIVELL[nivell], e, cap, esp, clicar, dormir) is None:
            log.info("Encantamientos: raresa %s bloquejada o no respon", nivell)
            return False
        if _clicar_i_esperar(hwnd, *ENC_COMPRAR, e, cap, esp, clicar, dormir) is None:
            log.info("Encantamientos: no s'ha obert Confirmar")
            return False
        _clicar_punt(hwnd, *ENC_CONFIRMAR, e, clicar, dormir)
        fi = time.time() + 2.5
        while time.time() < fi:
            if not cvis():
                break
            dormir(0.08)
        tanca(hwnd)
        log.info("Encantamientos: llibre comprat (%s, %d)", tipus, nivell)
        return True

    return bool(davant(hwnd, flux))
