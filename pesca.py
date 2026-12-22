"""Pesca AFK per a Minecraft (Java), en segon pla.

Captura la finestra del Minecraft encara que estigui tapada per una altra i li
envia els clics directament, sense moure el ratolí.

Com detecta el peix: després de llançar, busca el vermell nou que ha aparegut
(el suro) i el segueix. Quan pica, el suro s'enfonsa sota l'aigua i el vermell
desapareix almenys 0,3 s seguits (el balanceig del suro el tapa menys estona). Llavors espera un temps de reacció humà aleatori i
recull.

Ús:
  python -m pip install pillow
  1. Al Minecraft prem F3+P (que no es posi en pausa quan no és al davant).
  2. Canya a la mà, mirant l'aigua des d'a prop (el suro ha de ser ben visible).
     No moguis la càmera mentre pesca.
  3. python pesca.py          -> pesca
     python pesca.py prova    -> llança un cop, desa abans.png i despres.png
                                 i diu si ha vist el suro
  No minimitzis el Minecraft (minimitzat no dibuixa res): tapa'l amb una
  altra finestra. Atura'l amb Ctrl+C a la consola.

Cada 30 s - 1 min fa un cercle petit amb la càmera, cada 5-10 min un pas a
l'esquerra (A) i un a la dreta (D), i cada 7-10 min obre el xat (T) i escriu
/pesca sellall. El joc no accepta tecles ni càmera en segon
pla, així que el porta al davant ~1 s i torna a la finestra on eres: el que
escriguis just en aquell moment va al Minecraft.
"""
import ctypes
import glob
import math
import os
import random
import statistics
import subprocess
import sys
import threading
import time
import winsound
from ctypes import wintypes

from PIL import Image, ImageChops, ImageFilter

from registre import log
from textos import t

RADI = 60            # px al voltant del suro on el busquem a cada foto
CAIGUDA = 0.1        # suro enfonsat del tot: menys del 10 % del vermell normal
# segons seguits amb el suro enfonsat per dir que pica. Gravació del 10/12/2026 pescant a mà: la picada
# el deixa a sota 0,38-0,65 s i després surt (s'ha acabat); el balanceig, menys de 0,3 s. Amb 0,4 s
# + captura + lag el clic arribava tard
ENFONSAT_MIN = 0.3
ESPERA_MAX = 45      # s sense picar -> recull i torna a llançar
CAMERA = (30, 60)    # s entre cercles de càmera
PAS = (300, 600)     # s entre passos A/D
VENDA = (420, 600)   # s entre cada /pesca sellall
ORDRE = "/pesca sellall"
# propera venda: es manté en aturar i tornar a engegar la pesca; només es reinicia en reobrir el programa
_venda = {"prox": None}
INACTIU = 3          # s sense tocar ratolí ni teclat abans de prendre'ls (0: no espera)
ACTIU = {"CAMERA": True, "PAS": True, "VENDA": True}  # quines accions anti-AFK es fan
PROTEGIR = False      # parar abans que la canya es trenqui (barra de durabilitat vermella)
ESCALA = 2            # «Escala de la interfície» del joc
MOGUT = 0             # si t'han mogut, parar i passar a aquesta casella (1-9); 0 = no ho vigila
# què fa quan passa cada cosa, tot per separat: parar, so i notificació a l'escriptori (i girar-se si et peguen)
AVISOS = {
    "pegat": {"parar": False, "girar": False, "so": False, "avis": False},   # els cors baixen
    "jugador": {"parar": False, "so": False, "avis": False},                 # apareix un nom de jugador a la vista
    "mogut": {"parar": False, "so": False, "avis": False},                   # t'han mogut (casella: MOGUT)
    "eina": {"parar": False, "so": False, "avis": False},                    # l'eina o la canya es trenca o no es veu
    "menjar": {"parar": False, "so": False, "avis": False},                  # s'ha acabat el menjar o no es veu la gana
    "parat": {"so": False, "avis": False},                                   # la pesca o el clicker ja han parat sols
}
PEGAT = AVISOS["pegat"]
JUGADOR = AVISOS["jugador"]
MENJAR = False        # menjar sol quan queden GANA_MIN cuixetes o menys
MENJAR_CASELLA = 9    # casella de la barra d'objectes on és el menjar (1-9)
GANA_MIN = 4
MIRA_GANA = 60        # s entre mirades a la barra de gana (de 4 cuixetes a 0 hi ha molts minuts)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.SetProcessDPIAware()
user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]


def amb_dpi(fn):
    """Executa fn() amb consciència DPI per monitor (-4) i restaura el context anterior."""
    abans = user32.SetThreadDpiAwarenessContext(-4)
    try:
        return fn()
    finally:
        user32.SetThreadDpiAwarenessContext(abans)


def reaccio():
    """Temps de reacció humà en segons, comptat des que el suro s'enfonsa:
    mitjana 250 ms, entre 160 i 340 ms (més tard, la picada ja s'acaba)."""
    ms = random.gauss(250, 45)
    return min(max(ms, 160), 340) / 1000


def es_vermell(p):
    # relatiu i no absolut: el suro de nit o a l'ombra és vermell fosc.
    # r > 2,6·g: a l'alba el terra i la vora del món fan r ~ 2·g, el suro r >= 2,5·g
    r, g, b = p[:3]
    return r > 60 and r > 2.6 * g and r > 1.8 * b


def punts_vermells(img, caixa, pas=1, fons=None):
    """Píxels vermells dins la caixa; amb fons, només els que no ho eren al fons."""
    x0, y0, x1, y1 = caixa
    px = img.load()
    pf = fons.load() if fons else None
    return [(x, y) for x in range(max(x0, 0), min(x1, img.width), pas)
            for y in range(max(y0, 0), min(y1, img.height), pas)
            if es_vermell(px[x, y]) and not (pf and es_vermell(pf[x, y]))]


def buscar_suro(abans, despres):
    """(x, y) del vermell que ha aparegut en llançar (el suro), o None.

    Comparar amb la imatge d'abans ignora el vermell fix: cors, llibres, xat...
    """
    w, h = despres.size
    # només a prop de la creu (el suro hi cau al davant, una mica per sobre);
    # lluny hi ha torxes, xat, cors i la vora del món, que es mou
    zona = (int(w * 0.3), int(h * 0.2), int(w * 0.7), int(h * 0.65))
    punts = punts_vermells(despres, zona, 2, abans)
    if len(punts) < 2:
        return None
    # la mediana ignora algun píxel vermell solt lluny del suro
    return statistics.median(p[0] for p in punts), statistics.median(p[1] for p in punts)


def mesura(img, lloc, fons):
    """(píxels vermells nous respecte al fons, posició mitjana) al voltant del suro.

    El fons és la foto d'abans de llançar: així el vermell que ja hi era (terra
    amb llum d'alba, flors...) no compta, i quan el suro s'enfonsa queda a 0.
    """
    x, y = int(lloc[0]), int(lloc[1])
    punts = punts_vermells(img, (x - RADI, y - RADI, x + RADI, y + RADI), fons=fons)
    if not punts:
        return 0, lloc
    return len(punts), (statistics.mean(p[0] for p in punts), statistics.mean(p[1] for p in punts))


def finestra_minecraft():
    trobades = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def mirar(hwnd, _):
        titol = ctypes.create_unicode_buffer(256)
        classe = ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(hwnd, titol, 256)
        user32.GetClassNameW(hwnd, classe, 64)
        # SDL_app (26.x) o GLFW30 (versions antigues): així no agafa el launcher,
        # un navegador ni la finestra auxiliar amagada del joc
        if (classe.value in ("SDL_app", "GLFW30") and titol.value.startswith("Minecraft")
                and user32.IsWindowVisible(hwnd)):
            trobades.append((hwnd, titol.value))
        return True

    user32.EnumWindows(mirar, 0)
    if not trobades:
        sys.exit(t("sense_joc"))
    return trobades[0]


def miniatura(img):
    """La vista en petit i en grisos (48x27), per comparar fotos de seguida."""
    return img.convert("L").resize((48, 27), Image.BOX)


# cel·les de la miniatura que es comparen: la part de dalt sense el centre (suro, bloc que piques)
# ni la de baix (mà, barra d'objectes, xat). ZONA_DALT és la franja sota la barra del servidor, fora del bloc que es pica.
ZONA_VISTA = [(x, y) for y in range(17) for x in range(48) if not (14 <= x < 34 and y >= 5)]
ZONA_DALT = [(x, y) for y in range(2, 8) for x in range(48)]
LLINDAR_MOGUT = 0.35 # fracció de la vista que ha de canviar per dir que t'han mogut


def _canvi_zona(pa, pb, zona):
    # la mediana ignora canvis globals de llum (pluja, vespre) sense deixar-se arrossegar per un bloc que canvia de color
    difs = [pa[p] - pb[p] for p in zona]
    med = statistics.median(difs)
    return sum(abs(d - med) > 20 for d in difs) / len(difs)


def canvi(a, b):
    """Fracció de la vista que ha canviat entre dues miniatures (0-1); exigeix canvi tant global com a dalt."""
    pa, pb = a.load(), b.load()
    return min(_canvi_zona(pa, pb, ZONA_VISTA), _canvi_zona(pa, pb, ZONA_DALT))


class Vigia:
    """Diu si t'han mogut (teletransport, empenta): la vista d'ara és molt diferent de totes les de fa 2-5 s.
    Per parar, a més, ha de ser quieta (com fa 0,5 s): la pluja no para mai de canviar, i un llamp és
    una sola foto diferent."""

    def __init__(self):
        self.fotos = []
        self.ultim = 0           # canvi respecte a fa 2 s de l'última foto mirada
        self._ratxa_vert = 0

    def reinicia(self):
        """Després d'un cercle de càmera, un pas o un menú: la vista d'abans ja no val."""
        self.fotos = []
        self._ratxa_vert = 0

    def foto(self, hwnd):
        """Miniatura de la finestra ara, o None si no es pot mirar (minimitzada o menú obert)."""
        if not hwnd or user32.IsIconic(hwnd) or (user32.GetForegroundWindow() == hwnd and cursor_visible()):
            return None
        try:
            return miniatura(capturar(hwnd))
        except OSError:
            return None

    def mogut_entre(self, abans, hwnd):
        """Cert si la vista ha canviat respecte a la miniatura d'abans d'una acció; sempre reinicia la referència."""
        self.reinicia()
        if abans is None:
            return False
        despres = self.foto(hwnd)
        if despres is None:
            return False
        return canvi(abans, despres) > LLINDAR_MOGUT

    def canviat(self, img):
        """(canvi mínim respecte a les fotos de fa 2-5 s, canvi respecte a fa 0,5 s); 0 si no en té."""
        ara, m = time.time(), miniatura(img)
        vell = [f for f in self.fotos if ara - f[0] >= 2]
        curt = [f for f in self.fotos if ara - f[0] >= 0.5]
        # una foto cada 0,2 s n'hi ha prou: la pesca en fa moltes més i comparar-les totes la faria lenta
        if not self.fotos or ara - self.fotos[-1][0] >= 0.2:
            self.fotos = [f for f in self.fotos if ara - f[0] < 5] + [(ara, m)]
        self.ultim = min((canvi(f[1], m) for f in vell), default=0)
        return self.ultim, (canvi(curt[-1][1], m) if curt else 0)

    def mogut(self, img, hwnd):
        if user32.GetForegroundWindow() == hwnd and cursor_visible():
            self.reinicia()          # menú o inventari obert: el joc enfosqueix la vista
            self.ultim = 0
            return False
        llarg, curt = self.canviat(img)
        return llarg > LLINDAR_MOGUT and curt < 0.1

    def mogut_vertical(self, img, hwnd):
        """Com mogut(), però adaptat al moviment vertical: guarda fins a 12 s de fotos (~20 angles del recorregut)
        i exigeix 4 mirades seguides diferents de totes les de fa >= 2 s (sense contaminar la referència)."""
        if user32.GetForegroundWindow() == hwnd and cursor_visible():
            self.reinicia()
            self.ultim = 0
            return False
        ara, m = time.time(), miniatura(img)
        vell = [f for f in self.fotos if ara - f[0] >= 2.0]
        if len(vell) >= 8:
            self.ultim = min(canvi(f[1], m) for f in vell)
            if self.ultim > LLINDAR_MOGUT:
                self._ratxa_vert += 1
                return self._ratxa_vert >= 4
            self._ratxa_vert = 0
        else:
            self.ultim = 0
            self._ratxa_vert = 0
        if not self.fotos or ara - self.fotos[-1][0] >= 0.2:
            self.fotos = [f for f in self.fotos if ara - f[0] < 12.0] + [(ara, m)]
        return False


def treu_eina(hwnd, casella):
    """Passa a la casella (1-9) de la barra d'objectes: la canya o l'eina ja no és a la mà.
    El joc no accepta tecles en segon pla: el porta al davant un moment, sense clicar (podries pegar algú)."""
    log.info("M'han mogut: passo a la casella %d", casella)
    al_davant(hwnd, lambda: tecla(0x30 + casella, casella + 1, random.uniform(0.05, 0.1)), clica=False)


def capturar(hwnd):
    """Imatge de la finestra encara que estigui tapada (no si està minimitzada)."""
    if user32.IsIconic(hwnd):
        # minimitzat no dibuixa res: el restaurem sense posar-lo al davant (la pesca ho avisa abans de llançar)
        log.info("Joc minimitzat: restaurat darrere de les altres finestres")
        user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
        time.sleep(1)
    # amb dues pantalles de zoom diferent, un procés «system DPI» veu la finestra retallada: aquest fil la
    # veu sencera (-4 = DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    return amb_dpi(lambda: _capturar(hwnd))


def _capturar(hwnd):
    r = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    w, h = r.right, r.bottom
    dc = user32.GetDC(hwnd)
    mem = gdi32.CreateCompatibleDC(dc)
    bmp = gdi32.CreateCompatibleBitmap(dc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 3)  # 3 = només l'interior + contingut de la GPU
    info = (ctypes.c_uint32 * 10)(40, w, -h, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)  # BITMAPINFOHEADER
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, info, 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, dc)
    return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)


def clic(hwnd):
    """Clic dret enviat a la finestra, sense tocar el ratolí de veritat.
    Amb el joc al davant, el joc (SDL) no fa cas dels missatges: llavors fa un clic de veritat."""
    real = user32.GetForegroundWindow() == hwnd
    if real:
        user32.mouse_event(0x0008, 0, 0, 0, 0)     # MOUSEEVENTF_RIGHTDOWN
    else:
        user32.SendMessageW(hwnd, 0x0204, 0x0002, 0)   # WM_RBUTTONDOWN
    time.sleep(random.uniform(0.04, 0.11))         # un clic humà no és instantani
    if real:
        user32.mouse_event(0x0010, 0, 0, 0, 0)     # MOUSEEVENTF_RIGHTUP
    else:
        user32.SendMessageW(hwnd, 0x0205, 0, 0)    # WM_RBUTTONUP


class _Punt(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _UltimaEntrada(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


class CursorInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("hCursor", ctypes.c_void_p),
                ("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_visible():
    """Amb el joc al davant, el cursor només es veu si hi ha un menú, l'inventari o el xat obert."""
    info = CursorInfo(cbSize=ctypes.sizeof(CursorInfo))
    return bool(user32.GetCursorInfo(ctypes.byref(info)) and info.flags & 1)


def inactiu():
    """Segons des que l'usuari ha tocat el ratolí o el teclat per última vegada."""
    e = _UltimaEntrada(ctypes.sizeof(_UltimaEntrada))
    user32.GetLastInputInfo(ctypes.byref(e))
    return ((ctypes.windll.kernel32.GetTickCount() - e.dwTime) & 0xFFFFFFFF) / 1000


def al_fons(hwnd):
    """Envia la finestra al fons de l'ordre Z perquè totes les finestres que hi havia al davant hi quedin."""
    user32.SetWindowPos(hwnd, ctypes.c_void_p(1), 0, 0, 0, 0, 0x0013)  # HWND_BOTTOM, NOSIZE|NOMOVE|NOACTIVATE


def al_davant(hwnd, accio, clica=True, torna=True):
    """Porta el joc al davant, fa l'acció amb ratolí/teclat reals i torna on eres (si torna)."""
    abans = user32.GetForegroundWindow()
    cursor = _Punt()
    user32.GetCursorPos(ctypes.byref(cursor))
    user32.mouse_event(0x0001, 0, 0, 0, 0)  # entrada nostra: Windows ens deixa canviar de finestra
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    if clica:
        # clic esquerre perquè el joc agafi el ratolí (mirant l'aigua no trenca res)
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(random.uniform(0.04, 0.1))
        user32.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.2)
    accio()
    time.sleep(0.2)
    if torna and abans and abans != hwnd:
        al_fons(hwnd)
        user32.SetForegroundWindow(abans)
        time.sleep(0.1)
        user32.SetCursorPos(cursor.x, cursor.y)  # el joc el deixa al mig de la seva finestra


def cercle():
    """Cercle petit amb la càmera que acaba exactament on havia començat."""
    radi, passos = random.uniform(25, 50), random.randint(20, 30)
    sentit = random.choice((1, -1))
    ant = (0, 0)
    for i in range(1, passos + 1):
        a = sentit * 2 * math.pi * i / passos
        # punts del cercle passant per l'origen; arrodonits, la suma de moviments és 0
        p = (round(radi * math.cos(a) - radi), round(radi * math.sin(a)))
        user32.mouse_event(0x0001, p[0] - ant[0], p[1] - ant[1], 0, 0)
        ant = p
        time.sleep(random.uniform(0.02, 0.04))


def tecla(vk, scan, segons):
    user32.keybd_event(vk, scan, 0, 0)
    time.sleep(segons)
    user32.keybd_event(vk, scan, 0x0002, 0)  # KEYEVENTF_KEYUP


def pas():
    """Un pas a l'esquerra i el mateix a la dreta, per tornar al lloc."""
    t = random.uniform(0.12, 0.22)
    tecla(0x41, 0x1E, t)  # A
    time.sleep(random.uniform(0.15, 0.35))
    tecla(0x44, 0x20, t)  # D


def vendre(hwnd):
    """Obre el xat amb T, escriu l'ordre com una persona i prem Enter."""
    tecla(0x54, 0x14, random.uniform(0.05, 0.1))  # T
    time.sleep(random.uniform(0.4, 0.7))
    for c in ORDRE:
        user32.SendMessageW(hwnd, 0x0102, ord(c), 0)  # WM_CHAR
        time.sleep(random.uniform(0.05, 0.15))
    time.sleep(random.uniform(0.2, 0.4))
    tecla(0x0D, 0x1C, random.uniform(0.04, 0.08))  # Enter


def llancar(hwnd):
    """Llança i torna on és el suro, o None si no l'ha vist aparèixer."""
    abans = capturar(hwnd)
    clic(hwnd)
    time.sleep(random.uniform(2.0, 2.6))  # que el suro caigui i s'aturi (a 1-1,3 s encara es mou i falla)
    # el suro es balanceja i el vermell s'amaga una estona: una sola foto el pot perdre
    fi = time.time() + 1.2
    while True:
        despres = capturar(hwnd)
        lloc = buscar_suro(abans, despres)
        if lloc or time.time() >= fi:
            return lloc, abans, despres
        time.sleep(0.08)


def prova(hwnd):
    lloc, abans, despres = llancar(hwnd)
    abans.save("abans.png")
    despres.save("despres.png")
    if lloc is None:
        print("NO he vist el suro. Mira abans.png i despres.png: si la canya no s'ha "
              "llançat, el joc no accepta clics en segon pla.")
    else:
        n, centre = mesura(despres, lloc, abans)
        print(f"Suro vist a {centre[0]:.0f},{centre[1]:.0f}: {n} px vermells.")
    clic(hwnd)  # recull


def barra_objectes(img, escala):
    """(esquerra, dalt) en píxels de la barra d'objectes, amb els mateixos arrodoniments que el joc:
    la GUI fa ceil(mida/escala) punts i va centrada amb divisió entera."""
    w, h = img.size
    return (-(-w // escala) // 2 - 91) * escala, (-(-h // escala) - 22) * escala


def casella_triada(img, escala):
    """Casella (1-9) que el joc té seleccionada a la barra d'objectes, o 0 si no la troba
    (per exemple, amb un menú obert). El marc de selecció és clar per l'esquerra, la dreta i dalt."""
    x0, y0 = barra_objectes(img, escala)
    mig = escala // 2
    for i in range(9):
        x = x0 + 20 * escala * i
        punts = ((x + mig, y0 + 11 * escala), (x + 19 * escala + mig, y0 + 11 * escala),
                 (x + 11 * escala, y0 + mig))
        if all(min(img.getpixel(p)) >= 180 for p in punts):
            return i + 1
    return 0


def eina_trencant(img, casella, escala):
    """Cert si la barra de durabilitat de la casella de la barra d'objectes (1-9) és vermella.
    Casella 0 = la que el joc té a la mà (casella_triada); None si no se sap quina és.

    La barra té 13x2 punts de GUI, sota l'objecte, i el color va del verd (nou) al vermell (a punt de
    trencar-se). Mira el primer píxel: vermell (tirant a roig, no taronja) vol dir ~10 % o menys.
    """
    casella = casella or casella_triada(img, escala)
    if not casella:
        return None
    x0, y0 = barra_objectes(img, escala)
    x = x0 + (3 + 20 * (casella - 1) + 2) * escala + escala // 2
    r, g, b = img.getpixel((x, y0 + 16 * escala + escala // 2))
    return r >= 40 and g < 0.2 * r and b < 0.3 * r   # sense barra o verda/groga/taronja: no


def mira_eina(hwnd, fixa, escala):
    """(estat, casella, motiu) de l'eina a la finestra del joc. estat: True si la barra és vermella,
    False si va bé i None si no es pot veure (llavors motiu diu què ha de fer l'usuari)."""
    try:
        if user32.IsIconic(hwnd):
            return None, 0, t("minimitzat")
        img = capturar(hwnd)
        # sense marc de selecció no es veu la barra d'objectes, encara que la casella sigui fixa
        casella = casella_triada(img, escala)
        if not casella:
            return None, 0, t("fes_aixo", e=escala)
        return eina_trencant(img, fixa or casella, escala), fixa or casella, ""
    except (OSError, IndexError):
        return None, 0, t("no_capturo")


# cuixeta de la barra de gana (9x9 punts de GUI): la vora negra, igual plena que buida
VORA_CUIXETA = ((2, 0), (3, 0), (1, 1), (4, 1), (0, 2), (5, 2), (0, 3), (6, 3), (1, 4), (6, 4), (2, 5), (6, 5))


def cuixetes(img, escala):
    """Cuixetes plenes (0-10) de la barra de gana, o None si no la veu (menú obert, HUD amagada, en una
    muntura, mode creatiu o escala mal posada).

    La barra és a sobre de la barra d'objectes, a la dreta: 10 icones de 9x9 punts cada 8 punts, i es buida
    per l'esquerra. Amb gana, cada icona pot tremolar un punt amunt o avall. La de més a la dreta la pot tapar
    el requadre fosc del servidor: per això compta fins a la plena de més a l'esquerra.
    """
    x0, y0 = barra_objectes(img, escala)
    mig = escala // 2

    def px(gx, gy):
        return img.getpixel((gx * escala + mig, gy * escala + mig))

    vistes, plenes = 0, 0
    for i in range(10):                  # i = 0: la de més a la dreta (la darrera que es buida)
        gx = x0 // escala + 182 - i * 8 - 9
        for dy in (0, -1, 1):
            gy = y0 // escala - 17 + dy
            if all(sum(px(gx + x, gy + y)) < 30 for x, y in VORA_CUIXETA) and sum(px(gx + 3, gy + 3)) > 60:
                vistes += 1
                if sum(px(gx + 3, gy + 3)) >= 250:   # carn clara (plena: 184,132,88; amb el requadre, més fosca)
                    plenes = i + 1
                break
    return plenes if vistes >= 8 else None


def gana(hwnd):
    """(cuixetes, casella a la mà) a la finestra del joc; cuixetes None si no veu la barra de gana."""
    for _ in range(3):
        img = capturar(hwnd)
        n = cuixetes(img, ESCALA)
        if n is not None:
            return n, casella_triada(img, ESCALA)
        time.sleep(0.2)
    return None, 0


def menja(hwnd, casella):
    """Passa a la casella del menjar, el menja (botó dret premut ~2 s amb el joc al davant) i torna a la
    casella d'abans (la canya o l'eina)."""
    _, torna = gana(hwnd)

    def accio():
        if torna != casella:
            tecla(0x30 + casella, casella + 1, random.uniform(0.05, 0.1))
            time.sleep(random.uniform(0.25, 0.4))
        user32.mouse_event(0x0008, 0, 0, 0, 0)     # MOUSEEVENTF_RIGHTDOWN
        time.sleep(random.uniform(1.9, 2.2))       # menjar dura 1,6 s (32 tics) + lag
        user32.mouse_event(0x0010, 0, 0, 0, 0)     # MOUSEEVENTF_RIGHTUP
        time.sleep(random.uniform(0.2, 0.35))
        if torna and torna != casella:
            tecla(0x30 + torna, torna + 1, random.uniform(0.05, 0.1))

    log.info("Menja: casella %d, torna a la %s", casella, torna or "?")
    if user32.GetForegroundWindow() == hwnd:
        accio()
    else:
        al_davant(hwnd, accio)       # amb un clic esquerre perquè el joc agafi el ratolí


class Gana:
    """Menja sol quan queden GANA_MIN cuixetes o menys (MENJAR). La fan servir la pesca i el clicker:
    toca() diu si s'ha de mirar ara, i fes() mira la gana i menja si cal."""

    def __init__(self):
        self.prox = 0.0
        self.cec = 0         # mirades seguides sense veure la barra
        self.avis = ""       # el problema d'ara, per a la finestra ("" si tot va bé)

    def toca(self):
        return MENJAR and time.time() >= self.prox

    def fes(self, hwnd):
        """Torna un missatge per a la finestra quan ha menjat o hi ha un problema; "" si no ha calgut."""
        self.prox = time.time() + MIRA_GANA
        n, _ = gana(hwnd)
        if n is None:
            self.cec += 1
            if self.cec == 3:        # ~3 min sense veure-la (un menú obert una estona no compta)
                log.info("Gana: no veig la barra")
                self.avis = t("gana_no_la_veig")
                avis("menjar", self.avis)
                return self.avis
            return ""
        self.cec = 0
        if n > GANA_MIN:
            if self.avis == t("gana_no_la_veig"):
                self.avis = ""
            return ""
        log.info("Gana: %d cuixetes, a menjar", n)
        menja(hwnd, MENJAR_CASELLA)
        time.sleep(0.5)
        despres, _ = gana(hwnd)
        log.info("Gana després de menjar: %s cuixetes", despres)
        if despres is not None and despres <= n:
            self.prox = time.time() + 60   # sense menjar: no cal provar-ho cada 15 s
            self.avis = t("menjar_acabat", n=MENJAR_CASELLA)
            avis("menjar", self.avis)
            return self.avis
        self.prox = time.time() + 3        # si encara en queden poques, en menja una altra
        self.avis = ""
        return t("menjat", a=n, d="?" if despres is None else despres)


def buscar_registre():
    """El latest.log escrit més recentment (CurseForge, Prism Launcher o el launcher oficial)."""
    casa = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA", "")
    candidats = glob.glob(os.path.join(casa, "curseforge", "minecraft", "Instances", "*", "logs", "latest.log"))
    if appdata:
        candidats += glob.glob(os.path.join(appdata, "PrismLauncher", "instances", "*", "minecraft", "logs", "latest.log"))
        candidats += glob.glob(os.path.join(appdata, "PrismLauncher", "instances", "*", ".minecraft", "logs", "latest.log"))
        candidats.append(os.path.join(appdata, ".minecraft", "logs", "latest.log"))
    candidats = [c for c in candidats if os.path.isfile(c)]
    return max(candidats, key=os.path.getmtime) if candidats else None


PATRONS_SERVIDOR = (
    "Reloading ResourceManager:",
    "Connecting to ",
    "Disconnecting",
    "Lost connection",
    "Stopping worker threads",
)

# Missatges de sistema del proxy/servidor (comprovats només a l'inici del missatge per evitar xat de jugadors)
PATRONS_XAT_SERVIDOR = (
    "You were kicked from ",
    "(!) El mundo donde estabas está siendo reiniciado",
    "(!) ¡El servidor será reiniciado en 5 segundos!",
)


class VigiaLog:
    """Detecta reinicis, canvis de servidor o desconnexions mirant les línies noves del latest.log."""

    def __init__(self, cami=None):
        self._lock = threading.Lock()
        self.cami = cami if cami is not None else buscar_registre()
        if not self.cami:
            log.warning("VigiaLog: no trobo latest.log")
        try:
            self.pos = os.path.getsize(self.cami) if self.cami else 0
        except OSError:
            self.pos = 0

    def canvi_servidor(self):
        """Retorna la línia que indica un reinici/canvi/desconnexió, o '' si no n'hi ha cap."""
        if not self.cami:
            return ""
        with self._lock:
            try:
                mida = os.path.getsize(self.cami)
                if mida < self.pos:
                    self.pos = 0
                if mida == self.pos:
                    return ""
                with open(self.cami, "rb") as f:
                    f.seek(self.pos)
                    dades = f.read().decode("utf-8", errors="replace")
                    self.pos = f.tell()
            except OSError:
                return ""
        for linia in dades.splitlines():
            if "[CHAT]" in linia:
                if "[CHAT] " in linia:
                    msg = linia.split("[CHAT] ", 1)[1].lstrip()
                    if any(msg.startswith(p) for p in PATRONS_XAT_SERVIDOR):
                        return linia.strip()
                continue
            if any(p in linia for p in PATRONS_SERVIDOR):
                return linia.strip()
        return ""


# cor de la barra de vida (9x9 punts de GUI): la vora negra, igual ple que buit
VORA_COR = ((2, 0), (3, 0), (5, 0), (6, 0), (1, 1), (4, 1), (7, 1), (0, 2), (8, 2), (0, 3), (8, 3), (0, 4), (8, 4),
            (1, 5), (7, 5), (2, 6), (6, 6), (3, 7), (5, 7), (4, 8))


def cors(img, escala):
    """Mitjos cors de vida (0-20), o None si no veu els 10 cors (menú obert, HUD amagada, mode creatiu,
    escala mal posada, o els cors fent pampallugues just després d'un cop).

    La barra és a sobre de la barra d'objectes, a l'esquerra: 10 cors de 9x9 punts cada 8 punts, que es
    buiden per la dreta. Amb poca vida o regeneració, cada cor pot saltar fins a 2 punts amunt o avall.
    Cada meitat del cor és vermella (plena) o fosca (buida); enverinat o amb wither, tampoc no és vermella.
    """
    x0, y0 = barra_objectes(img, escala)
    mig = escala // 2

    def px(gx, gy):
        return img.getpixel((gx * escala + mig, gy * escala + mig))

    def vermell(gx, gy):
        r, g, b = px(gx, gy)
        return r >= 150 and g < 60 and b < 60

    mitjos = 0
    for i in range(10):
        gx = x0 // escala + i * 8
        for dy in (0, -1, 1, -2, 2):
            gy = y0 // escala - 17 + dy
            if all(sum(px(gx + x, gy + y)) < 30 for x, y in VORA_COR):
                mitjos += vermell(gx + 2, gy + 4) + vermell(gx + 6, gy + 4)
                break
        else:
            return None      # un cor que no es veu comptaria com a buit: semblaria un cop
    return mitjos


class Cops:
    """Diu si t'han pegat: hi ha menys cors que a l'última mirada. La fan servir la pesca i el clicker.
    Qualsevol mal compta (també caure, cremar-se o la fam)."""

    def __init__(self):
        self.abans = None

    def pegat(self, img, hwnd):
        if user32.GetForegroundWindow() == hwnd and cursor_visible():
            return False     # menú o inventari obert: el joc enfosqueix els cors
        n = cors(img, ESCALA)
        if n is None:
            return False     # no els veu ara: ho mirarà a la propera
        pegat = self.abans is not None and n < self.abans
        if pegat:
            log.info("Cors: %d -> %d mitjos", self.abans, n)
        self.abans = n
        return pegat


def mitja_volta():
    """Píxels de ratolí per girar 180°, amb la sensibilitat del joc (options.txt) i la fórmula del joc."""
    sens = 0.5               # la del joc per defecte («100 %»)
    try:
        carpeta = os.path.dirname(os.path.dirname(buscar_registre()))
        with open(os.path.join(carpeta, "options.txt"), encoding="utf-8") as f:
            for linia in f:
                if linia.startswith("mouseSensitivity:"):
                    sens = float(linia.split(":")[1])
    except (OSError, TypeError, ValueError):
        pass
    return round(180 / ((sens * 0.6 + 0.2) ** 3 * 8 * 0.15))


def notifica(text):
    """Notificació d'escriptori de Windows (la de PowerShell: no cal res instal·lat). No espera."""
    ps = ("$n='Windows.UI.Notifications';"
          "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
          "$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
          "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
          "$t=$x.GetElementsByTagName('text');$t.Item(0).InnerText='Minecraft Gadgets';$t.Item(1).InnerText=$env:MG_TEXT;"
          "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
          "'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe')"
          ".Show([Windows.UI.Notifications.ToastNotification]::new($x))")
    try:   # el text va per l'entorn: així no pot trencar l'ordre
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                         env={**os.environ, "MG_TEXT": text}, creationflags=0x08000000)   # sense finestra
    except OSError:
        log.exception("No puc mostrar la notificació")


def avis(cosa, text):
    """So i notificació de la cosa que ha passat (una clau d'AVISOS), si estan activats."""
    if AVISOS[cosa]["so"]:
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
    if AVISOS[cosa]["avis"]:
        notifica(text)


def cop(hwnd):
    """Fa el que s'ha triat a «Si em peguen» (parar ho fa qui crida, abans). Torna el missatge per a la finestra."""
    text = t("pegat") + (t("i_aturat") if PEGAT["parar"] else "") + (t("pegat_girat") if PEGAT["girar"] else "")
    log.info("M'han pegat: %s", ", ".join(k for k, v in PEGAT.items() if v))
    avis("pegat", text)
    if PEGAT["girar"]:
        gira(hwnd)
    return text


def jugador():
    """Avisa que ha aparegut un jugador (parar ho fa qui crida). Torna el missatge per a la finestra."""
    text = t("jugador") + (t("i_aturat") if JUGADOR["parar"] else "")
    avis("jugador", text)
    return text


def candidats(img):
    """(màscara de píxels de lletra grisa o blanca, lluminositat): neutres, clars i amb un veí fosc al costat."""
    r, g, b = img.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mn = ImageChops.darker(ImageChops.darker(r, g), b)
    neutre = ImageChops.subtract(mx, mn).point(lambda v: 255 if v <= 12 else 0)
    clar = mn.point(lambda v: 255 if v >= 100 else 0)
    lum = img.convert("L")
    vora = Image.new("L", img.size)
    for dx in (-1, 1):
        vei = ImageChops.offset(lum, dx, 0)
        vora = ImageChops.lighter(vora, ImageChops.subtract(lum, vei).point(lambda v: 255 if v >= 40 else 0))
    return ImageChops.multiply(ImageChops.multiply(neutre, clar), vora), lum


def blocs(mask, pas=4):
    """Grups de píxels de la màscara, com a caixes (x0, y0, x1, y1). Es busquen en petit (pas) per anar de pressa."""
    w, h = mask.size
    petit = mask.filter(ImageFilter.MaxFilter(3)).resize((w // pas, h // pas), Image.BOX).point(lambda v: 255 if v else 0)
    pw, ph = petit.size
    px = petit.load()
    vist, caixes = set(), []
    for y in range(ph):
        for x in range(pw):
            if px[x, y] and (x, y) not in vist:
                pila = [(x, y)]
                vist.add((x, y))
                x0 = x1 = x
                y0 = y1 = y
                while pila:
                    cx, cy = pila.pop()
                    x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                    # les lletres d'un nom estan separades per un espai: s'hi salta 2 caselles en horitzontal
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1), (cx + 2, cy), (cx - 2, cy)):
                        if 0 <= nx < pw and 0 <= ny < ph and px[nx, ny] and (nx, ny) not in vist:
                            vist.add((nx, ny))
                            pila.append((nx, ny))
                caixes.append((x0 * pas, y0 * pas, (x1 + 1) * pas, (y1 + 1) * pas))
    return caixes


def vora_requadre(lum, x0, x1, files, fora):
    """Cert si alguna de les files és la vora del requadre fosc d'un nom: ~0,75 de la fila de fora (fora: -1 o 1)."""
    for y in files:
        bons = tots = 0
        for x in range(x0, x1):
            f, d = lum.getpixel((x, y + fora)), lum.getpixel((x, y))
            if f >= 24:                  # massa fosc: no es pot saber
                tots += 1
                bons += 0.66 <= d / f <= 0.84
        if tots >= 8 and bons >= 0.55 * tots:
            return True
    return False


def noms_jugadors(img, escala=None):
    """Caixes (x0, y0, x1, y1) dels noms amb lletra blanca o grisa que flotin a la vista: el nom d'un jugador (també a
    través de les parets). El joc el dibuixa sobre un requadre que enfosqueix el que hi ha darrere un 25 %; els mobs
    de diosesmc porten el nom de color («70 Blaze», groc) i no compten.

    No mira la interfície (barres de dalt, xat, barra d'objectes): també hi ha textos amb requadre.
    Límit conegut: els jugadors amb nom de color, ajupits o sense nom visible no es detecten.
    """
    e = escala or ESCALA
    w, h = img.size
    img = img.copy()
    img.paste((0, 0, 0), (0, 0, w, min(h, 55 * e)))                       # barres i textos del servidor de dalt
    img.paste((0, 0, 0), (0, max(0, h - 70 * e), w, h))                    # barra d'objectes, cors, experiència
    img.paste((0, 0, 0), (0, max(0, h - 230 * e), min(w, 330 * e), h))   # xat
    mask, lum = candidats(img)
    trobats = []
    for x0, y0, x1, y1 in blocs(mask):
        bb = mask.crop((x0, y0, x1, y1)).getbbox()
        if not bb:
            continue
        x0, y0, x1, y1 = x0 + bb[0], y0 + bb[1], x0 + bb[2], y0 + bb[3]
        alt = y1 - y0
        if alt < 5 or alt > 0.08 * h or x1 - x0 < max(2 * alt, 16) or y0 < 8 or y1 > h - 8:
            continue
        marge = max(2, alt // 3)
        if (vora_requadre(lum, x0, x1, range(y0 + 1, max(y0 - 1 - marge, 1), -1), -1)
                and vora_requadre(lum, x0, x1, range(y1 - 2, min(y1 + marge, h - 2)), 1)):
            trobats.append((x0, y0, x1, y1))
    return trobats


def a_prop(a, b, marge=20):
    """Cert si les dues caixes es toquen (amb un marge en píxels)."""
    return a[0] - marge < b[2] and b[0] - marge < a[2] and a[1] - marge < b[3] and b[1] - marge < a[3]


class Guaita:
    """Un fil que cada segon mira si apareix un nom de jugador nou a la vista (noms_jugadors). Els que ja hi eren en
    començar (hologrames i cartells del servidor, o algú que ja hi era) no compten, i el nom nou s'ha de veure dues
    vegades seguides. En veure'n un, activa «vist» (la pesca o el clicker en fan el que s'ha triat) i ja no compta
    per a la propera. Va a part perquè mirar una foto triga ~0,1-0,2 s: la pesca i els clics no s'han d'esperar."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.vist = threading.Event()
        self.fi = threading.Event()
        threading.Thread(target=self.fil, daemon=True).start()

    def atura(self):
        self.fi.set()

    def fil(self):
        base, abans = None, []
        while not self.fi.wait(1):
            try:
                if user32.IsIconic(self.hwnd) or user32.GetForegroundWindow() == self.hwnd and cursor_visible():
                    continue             # minimitzat, o un menú obert (també té textos amb requadre)
                noms = noms_jugadors(capturar(self.hwnd))
            except Exception:
                log.exception("Guaita: no puc mirar la vista")
                continue
            if base is None:
                base = noms
                log.info("Guaita: %d noms a la vista en començar (no compten)", len(noms))
                continue
            nous = [n for n in noms if not any(a_prop(n, b) for b in base)]
            if any(a_prop(n, a) for n in nous for a in abans):
                log.info("Guaita: jugador a la vista %s", nous)
                base += nous
                nous = []
                self.vist.set()
            abans = nous


def gira(hwnd):
    """Fa mitja volta (cap a qui et pega d'esquena) i deixa el joc al davant: ara manes tu."""
    px = mitja_volta()
    log.info("Mitja volta (%d px)", px)

    def volta():
        fet, passos = 0, random.randint(14, 20)
        for i in range(1, passos + 1):
            x = round(px * i / passos)
            user32.mouse_event(0x0001, x - fet, 0, 0, 0)
            fet = x
            time.sleep(random.uniform(0.015, 0.03))
    if user32.GetForegroundWindow() == hwnd:
        volta()
    else:
        al_davant(hwnd, volta, torna=False)   # el clic perquè el joc agafi el ratolí va endavant, no a qui pega


def perill_canya(hwnd, parar):
    """Missatge per aturar la pesca abans de llançar, o "" si la canya (la de la mà) està bé.
    Si no la veu ho torna a provar uns segons: mai pesca sense poder-la protegir."""
    for _ in range(5):
        estat, casella, motiu = mira_eina(hwnd, 0, ESCALA)
        if estat is False:
            return ""
        if estat:
            return t("canya_vermella", n=casella)
        if parar.wait(1):
            return ""
    return t("canya_no_la_veig") + motiu


def encara_hi_es(hwnd, lloc, fons, base_n):
    """Cert si, un moment després de recollir, el suro encara flota on era (el clic no l'ha recollit)."""
    # recollit, desapareix (amb lag, fins a ~0,3 s tard); no recollit, segueix balancejant-se i pot estar
    # sota l'aigua 0,6 s seguits: mirem 1 s i n'hi ha prou amb veure'l 2 fotos
    time.sleep(0.6)
    fi, vist = time.time() + 1.0, 0
    while time.time() < fi and vist < 2:
        vist += mesura(capturar(hwnd), lloc, fons)[0] >= base_n * 0.5
        time.sleep(0.05)
    return vist >= 2


def pescar(hwnd, parar=None, avisa=print):
    """Pesca fins que s'activa parar (l'app) o Ctrl+C (consola).

    avisa rep cada missatge d'estat (a la consola, print; a l'app, la barra d'estat).
    """
    guaita = Guaita(hwnd) if any(JUGADOR.values()) else None
    try:
        _pescar(hwnd, parar, avisa, guaita)
    finally:
        if guaita:
            guaita.atura()


def _pescar(hwnd, parar, avisa, guaita):
    parar = parar or threading.Event()
    gana_ = Gana()
    avisa_ = avisa

    def avisa(text):
        """Un problema amb el menjar es queda a la vista a sota de cada missatge fins que s'arregla."""
        avisa_(text + ("\n⚠ " + gana_.avis if gana_.avis and gana_.avis != text else ""))
    avisa(t("pescant"))
    peixos = fallades = 0
    vigia = Vigia()
    vigia_log = VigiaLog()
    cops = Cops()
    eina_avisada = ""

    def servidor_canviat():
        esdev = vigia_log.canvi_servidor()
        if not esdev:
            return False
        log.info("Canvi de servidor o desconnexió (%s)", esdev)
        if MOGUT:
            treu_eina(hwnd, MOGUT)
        msg = t("servidor_canviat")
        avisa(msg)
        avis("mogut" if any(AVISOS["mogut"].values()) else "parat", msg)
        return True

    def dispara_mogut():
        if AVISOS["mogut"]["parar"]:
            if MOGUT:
                treu_eina(hwnd, MOGUT)
            msg = t("mogut", n=MOGUT) if MOGUT else t("mogut_sense_casella")
            avisa(msg)
            avis("mogut", msg)
            return True
        msg = t("mogut_avis")
        avisa(msg)
        avis("mogut", msg)
        vigia.reinicia()
        return False

    def mogut_despres(abans):
        if servidor_canviat():
            return True
        if (MOGUT or any(AVISOS["mogut"].values())) and vigia.mogut_entre(abans, hwnd):
            return dispara_mogut()
        vigia.reinicia()
        return False

    def mogut(img):
        """Si el servidor canvia, t'han pegat, apareix un jugador o t'han mogut, fa el que s'ha triat; cert si la pesca s'ha d'aturar."""
        if servidor_canviat():
            return True
        if any(PEGAT.values()) and cops.pegat(img, hwnd):
            avisa(cop(hwnd))     # sense «parar», la pesca continua
            if PEGAT["parar"]:
                return True
        if guaita and guaita.vist.is_set():
            guaita.vist.clear()
            avisa(jugador())
            if JUGADOR["parar"]:
                return True
        if (MOGUT or any(AVISOS["mogut"].values())) and vigia.mogut(img, hwnd):
            return dispara_mogut()
        return False
    prox_camera = time.time() + random.uniform(*CAMERA)
    prox_pas = time.time() + random.uniform(*PAS)
    if _venda["prox"] is None:
        _venda["prox"] = time.time() + random.uniform(*VENDA)
    while not parar.is_set():
        # entre llançaments: si el suro fos a l'aigua, moure la vista semblaria una picada
        if ACTIU["PAS"] and time.time() >= prox_pas and inactiu() >= INACTIU:
            abans_vista = vigia.foto(hwnd)
            al_davant(hwnd, pas)
            prox_pas = time.time() + random.uniform(*PAS)
            time.sleep(random.uniform(0.3, 0.6))
            if mogut_despres(abans_vista):
                return
        if ACTIU["VENDA"] and time.time() >= _venda["prox"]:  # la venda no espera: cada 7-10 min sí o sí
            abans_vista = vigia.foto(hwnd)
            al_davant(hwnd, lambda: vendre(hwnd))
            _venda["prox"] = time.time() + random.uniform(*VENDA)
            time.sleep(random.uniform(0.5, 1.0))
            if mogut_despres(abans_vista):
                return
        if ACTIU["CAMERA"] and time.time() >= prox_camera and inactiu() >= INACTIU:
            abans_vista = vigia.foto(hwnd)
            al_davant(hwnd, cercle)
            prox_camera = time.time() + random.uniform(*CAMERA)
            time.sleep(random.uniform(0.3, 0.6))
            if mogut_despres(abans_vista):
                return
        if gana_.toca() and not user32.IsIconic(hwnd):   # entre llançaments: la canya ja és recollida
            abans_vista = vigia.foto(hwnd)
            missatge = gana_.fes(hwnd)
            if missatge:
                avisa(missatge)
            if gana_.avis and AVISOS["menjar"]["parar"]:
                return
            if mogut_despres(abans_vista):
                return
            if parar.is_set():
                break
        if PROTEGIR or any(AVISOS["eina"].values()):   # abans de cada llançament: la canya ja és recollida
            perill = perill_canya(hwnd, parar)
            if perill:
                avisa(perill)
                if AVISOS["eina"]["parar"]:
                    avis("eina", perill)
                    return
                if eina_avisada != perill:
                    eina_avisada = perill
                    avis("eina", perill)
            else:
                eina_avisada = ""
            if parar.is_set():
                break
        if user32.IsIconic(hwnd):
            avisa(t("restauro"))             # capturar() el restaura
        lloc, fons, despres = llancar(hwnd)
        if mogut(fons) or mogut(despres):
            return
        if lloc is None:
            fallades += 1
            avisa(t("sense_suro"))
            if fallades == 4:
                sys.exit(t("4_fallades"))
            # sense clic extra: si no s'havia llançat, el proper clic llança;
            # si s'havia llançat i no l'hem vist, el proper recull i el següent llança
            time.sleep(1.5)
            continue
        fallades = 0
        # mida normal del suro: el màxim de 6 fotos (les bombolles en tapen a estones)
        mostres = [mesura(capturar(hwnd), lloc, fons) for _ in range(6)]
        base_n, lloc = max(mostres)
        baixos = 0
        inici = time.time()
        while time.time() - inici < ESPERA_MAX:
            if parar.is_set():
                clic(hwnd)                       # recull abans de parar
                avisa(t("pesca_aturada"))
                return
            ara = time.time()
            img = capturar(hwnd)
            if mogut(img):
                return
            n, centre = mesura(img, lloc, fons)
            if n < base_n * CAIGUDA:
                if baixos == 0:
                    enfonsat = ara               # foto on el suro ja era a sota
                baixos += 1
            else:
                baixos = 0
                if n > base_n * 0.7:
                    lloc = centre                # segueix el suro si es mou
            # si la vista canvia molt (t'estan movent), el suro desapareix però no és una picada
            if baixos and ara - enfonsat >= ENFONSAT_MIN and vigia.ultim <= LLINDAR_MOGUT:
                # la reacció compta des que s'ha enfonsat, no des que ho hem confirmat
                espera = reaccio()
                time.sleep(max(0, espera - (time.time() - enfonsat)))
                clic(hwnd)                       # recull
                ms = f"{(time.time() - enfonsat) * 1000:.0f}"
                if encara_hi_es(hwnd, lloc, fons, base_n):
                    # estirada curta: el suro torna a sortir i el clic no l'ha recollit; si llancéssim ara,
                    # el clic el recolliria (i la càmera es mouria amb el suro a l'aigua)
                    avisa(t("no_recollit"))
                    baixos = 0
                    continue
                peixos += 1
                avisa(t("peix_n", n=peixos, ms=ms)
                      + (t("vigilant_canya") if (PROTEGIR or any(AVISOS["eina"].values())) else ""))
                break
        else:
            clic(hwnd)                           # no ha picat: recull igualment
            if encara_hi_es(hwnd, lloc, fons, base_n):
                clic(hwnd)                       # el clic no ha arribat: que no llanci amb el suro a l'aigua
        time.sleep(random.uniform(0.8, 1.6))     # pausa abans de tornar a llançar
    avisa(t("pesca_aturada"))


if __name__ == "__main__":
    hwnd, titol = finestra_minecraft()
    print(f"Finestra: {titol!r}")
    try:
        prova(hwnd) if sys.argv[1:] == ["prova"] else pescar(hwnd)
    except KeyboardInterrupt:
        print("\nAturat.")
