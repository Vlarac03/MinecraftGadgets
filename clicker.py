"""Clicker: clica sol a la posició del cursor mentre (o des que) prems una tecla.

Funciona amb qualsevol finestra al davant (és un clic de veritat, com el del ratolí).
La tecla d'activació es vigila a tot Windows amb GetAsyncKeyState.

Prova sense finestra:  python clicker.py prova
"""
import atexit
import collections
import ctypes
import json
import os
import random
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

import pesca
from pesca import barra_objectes, casella_triada, eina_trencant, user32  # noqa: F401
from registre import CARPETA, log

# què clicar -> (baixa, puja) de mouse_event; "tecla" fa servir keybd_event
BOTONS = {"esquerre": (0x0002, 0x0004), "mig": (0x0020, 0x0040), "dret": (0x0008, 0x0010)}
# el mateix, com a missatges per a la finestra del joc: (WM_xBUTTONDOWN, WM_xBUTTONUP, MK_xBUTTON)
MISSATGES = {"esquerre": (0x0201, 0x0202, 0x01), "mig": (0x0207, 0x0208, 0x10), "dret": (0x0204, 0x0205, 0x02)}

AJUDA = """Com funciona el Clicker

• Posa el cursor on vulguis clicar i prem la tecla d'activació (per defecte 6). Pot ser una tecla o un botó del ratolí (dret, del mig o els laterals). Funciona encara que la finestra activa sigui una altra, com el joc.
• Mode «Mantenir»: clica mentre tens la tecla premuda.
• Mode «Toggle»: prem un cop per engegar i un altre per aturar.
• «Aturar a»: s'atura sol després de N clics (0 = sense límit). El comptador torna a 0 cada vegada que engega.
• On clica: «a tot arreu» és un clic de veritat on hi ha el cursor, a qualsevol finestra. «Només al joc» clica dins de Minecraft encara que tinguis una altra finestra al davant, sense tocar el ratolí (cal F3 + P al joc i que la finestra no estigui minimitzada).
• Què clica: botó esquerre, del mig o dret del ratolí, o una tecla del teclat.
• Per canviar una tecla, prem el seu botó i després la tecla o el botó del ratolí nou (Esc cancel·la).
• «Com clica»: «Clics» fa clics repetits; «Mantingut (minar)» deixa el botó (o la tecla) premut tota l'estona, com per minar, i el deixa anar en aturar. En mode «Toggle», a més, el deixa anar i el torna a prémer cada minut per si el joc l'ha perdut. Combinat amb «Parar si l'eina es trenca», deixa de minar abans que el pic es trenqui.
• «Moure la càmera»: cada 30-60 s fa un cercle petit amb la càmera i la deixa on era, perquè el servidor no et vegi AFK (el rang és el de «Cercle de càmera» als ajustos de Pesca). Només ho fa amb el joc al davant, i durant ~1 s va amb el ratolí.
• «Parar si l'eina es trenca»: mira la barra de durabilitat de l'eina a la barra d'objectes del joc i para el clicker quan és ben vermella (queda ~10 % o menys, la barra ja és d'1-2 píxels). La casella és «auto» (la que tens a la mà, per defecte) o un número 1-9 si vols vigilar-ne una de fixa; també cal l'«Escala de la interfície» del joc (Opcions > Vídeo). Si no pot veure l'eina (joc minimitzat, menú obert, HUD amagada o escala mal posada), també para i diu què fer: mai pica sense protecció.
• STOP l'atura de seguida.

Alguns servidors no permeten els autoclickers: comprova'n les normes."""


# els ajustos de Pesca i del Clicker es desen junts (el Clicker, sota la clau «CLICKER»)
CONFIG = os.path.join(CARPETA, "config.json")
DESABLES = ("vk", "mode", "boto", "vk_clic", "cps", "limit", "on", "durab", "fixa", "escala", "mantingut", "camera")


def llegeix_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}                  # sense fitxer o espatllat: valors per defecte


def escriu_config(dades):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(dades, f)


REFER = 60  # s: en Toggle amb «Mantingut», cada quant es deixa anar i es torna a prémer

RATOLI = {0x01: "Clic esq.", 0x02: "Clic dret", 0x04: "Clic mig", 0x05: "Ratolí 4", 0x06: "Ratolí 5"}


def nom_tecla(vk):
    """0x36 -> '6', 0x70 -> 'F1', 0x05 -> 'Ratolí 4'... (el nom que Windows dona a la tecla)."""
    if vk in RATOLI:
        return RATOLI[vk]
    scan = user32.MapVirtualKeyW(vk, 0)
    text = ctypes.create_unicode_buffer(32)
    if scan and user32.GetKeyNameTextW(scan << 16, text, 32):
        return text.value
    return f"0x{vk:02X}"


class CursorInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("hCursor", ctypes.c_void_p),
                ("x", ctypes.c_long), ("y", ctypes.c_long)]


def cursor_visible():
    """Amb el joc al davant, el cursor només es veu si hi ha un menú, l'inventari o el xat obert."""
    info = CursorInfo(cbSize=ctypes.sizeof(CursorInfo))
    return bool(user32.GetCursorInfo(ctypes.byref(info)) and info.flags & 1)


class Clicker:
    """El fil que vigila la tecla i clica. La finestra només en canvia els ajustos."""

    def __init__(self):
        self.vk = 0x36             # tecla d'activació: 6
        self.mode = "mantenir"     # o "commutar"
        self.boto = "esquerre"     # o "mig", "dret", "tecla"
        self.vk_clic = 0x45        # la tecla que es prem si boto == "tecla" (E)
        self.cps = 10.0            # clics per segon
        self.limit = 0             # 0 = sense límit
        self.on = "tot"            # o "joc": missatges a la finestra de Minecraft
        self.hwnd = None
        self.mantingut = False     # en lloc de clicar, manté el botó o la tecla premuts (minar)
        self.camera = False        # cada 30-60 s fa un cercle petit amb la càmera (anti-AFK)
        self.prox_camera = 0.0
        self.cec = 0               # mirades seguides sense poder veure l'eina
        self.vista = 0             # casella vigilada a l'última mirada
        self.motiu = ""            # per què no es veu l'eina, i què fer
        self.premut = None         # la via amb què està premut ara ("msg" o "real")
        self.reprem = 0.0          # quan toca repetir la pulsació mantinguda
        self.refer = 0.0           # quan toca deixar-la anar i tornar a prémer (Toggle)
        self.durab = False         # parar si la barra de durabilitat de l'eina és vermella
        self.fixa = 0              # casella de la barra d'objectes on és l'eina (1-9); 0 = la que tens a la mà
        self.escala = 2            # «Escala de la interfície» del joc
        self.error = ""
        self.vigila = True         # fals mentre es tria una tecla nova a la finestra
        self.capta = None          # funció que rep la tecla nova (mentre se'n tria una)
        self.capta_ratoli = False  # si la tecla nova pot ser un botó del ratolí
        self.clicant = False
        self.clics = 0
        self.recents = collections.deque()  # moments dels clics de l'últim segon
        self.joc = ""              # on és el joc, per al registre
        self.eina_abans = None     # l'última mirada a l'eina, per al registre
        atexit.register(self.deixa)  # que no es quedi el botó premut en tancar l'app
        threading.Thread(target=self.fil, daemon=True).start()

    def carrega(self):
        """Posa els ajustos desats; el que no és vàlid es queda amb el valor per defecte."""
        d = llegeix_config().get("CLICKER")
        if not isinstance(d, dict):
            return
        try:
            for nom, valors in (("mode", ("mantenir", "commutar")), ("boto", tuple(BOTONS) + ("tecla",)),
                                ("on", ("tot", "joc"))):
                if d.get(nom) in valors:
                    setattr(self, nom, d[nom])
            for nom in ("vk", "vk_clic"):
                if isinstance(d.get(nom), int) and 2 <= d[nom] < 0xFF:
                    setattr(self, nom, d[nom])
            if isinstance(d.get("camera"), bool):
                self.camera = d["camera"]
            if isinstance(d.get("mantingut"), bool):
                self.mantingut = d["mantingut"]
            if isinstance(d.get("durab"), bool):
                self.durab = d["durab"]
            if isinstance(d.get("fixa"), int) and 0 <= d["fixa"] <= 9:
                self.fixa = d["fixa"]
            if isinstance(d.get("escala"), int) and 1 <= d["escala"] <= 8:
                self.escala = d["escala"]
            if isinstance(d.get("cps"), (int, float)):
                self.cps = min(max(float(d["cps"]), 1), 100)
            if isinstance(d.get("limit"), int):
                self.limit = max(d["limit"], 0)
        except (TypeError, ValueError):
            pass

    def ajustos(self):
        return {nom: getattr(self, nom) for nom in DESABLES}

    def desa_config(self):
        try:
            escriu_config({**llegeix_config(), "CLICKER": self.ajustos()})
        except OSError:
            pass                   # no es pot escriure: els ajustos valen aquesta sessió

    def engega(self):
        self.error = ""
        if self.on == "joc":
            try:
                self.hwnd, _ = pesca.finestra_minecraft()
            except SystemExit as e:   # no troba el joc
                self.error = str(e)
                log.info("Clicker NO engegat: %s", e)
                return
        self.clics = 0
        self.cec = 0
        self.vista = 0
        self.recents.clear()
        self.prox_camera = time.time() + random.uniform(*pesca.CAMERA)
        self.joc, self.eina_abans = "", None
        log.info("Clicker ENGEGAT %s", self.ajustos())
        self.clicant = True

    def atura(self, motiu="botó STOP"):
        """motiu: per què s'atura, per al registre."""
        if self.clicant:
            self.clicant = False
            log.info("Clicker ATURAT: %s (%d clics)", motiu, self.clics)

    def mira_joc(self):
        """Anota al registre quan el joc passa al davant o al darrere, es minimitza o obre un menú."""
        try:
            hwnd, _ = pesca.finestra_minecraft()
        except SystemExit:
            joc = "no trobat"
        else:
            if user32.IsIconic(hwnd):
                joc = "minimitzat"
            elif user32.GetForegroundWindow() != hwnd:
                joc = "al darrere"
            else:
                joc = "al davant, amb menú, inventari o xat obert" if cursor_visible() else "al davant"
        if joc != self.joc:
            self.joc = joc
            log.info("Joc %s", joc)

    def mira_eina(self):
        """Durabilitat de l'eina del joc (pesca.mira_eina); desa la casella vigilada i el motiu."""
        try:
            hwnd, _ = pesca.finestra_minecraft()
        except SystemExit:
            self.motiu = "No trobo el joc: obre el Minecraft."
            return None
        estat, casella, self.motiu = pesca.mira_eina(hwnd, self.fixa, self.escala)
        self.vista = casella or self.vista
        return estat

    def mante(self, ara):
        """Prem i torna a prémer el que s'està mantenint. El joc oblida el botó premut quan canvies
        de finestra o s'obre un menú; repetir la pulsació el recupera i, si ja el tenia, no fa res."""
        try:
            hwnd, _ = pesca.finestra_minecraft()
        except SystemExit:
            hwnd = None
        davant = user32.GetForegroundWindow() == hwnd
        via = "msg" if self.on == "joc" and not davant else "real"
        if self.premut and self.premut != via:
            self.deixa()          # ha canviat la manera de prémer: puja per la d'abans
        # un clic real repetit només amb el joc al davant: en una altra finestra hi faria clics
        if not self.premut or ara >= self.reprem and (via == "msg" or davant):
            if not self.premut:
                self.refer = ara + REFER
                log.info("Premut amb %s", "un missatge al joc" if via == "msg" else "un clic de veritat")
            elif self.mode == "commutar" and ara >= self.refer:
                # de tant en tant, deixar anar i tornar a prémer: si el joc s'ha quedat encallat amb
                # el botó «premut» (p. ex. després d'un menú), repetir la pulsació no n'hi ha prou
                log.info("Deixa anar i torna a prémer")
                self.deixa()
                time.sleep(0.1)
                self.refer = ara + REFER
            self.premut = self.prem(True, via)
            self.reprem = ara + 0.5

    def mou_camera(self):
        """Cercle petit amb la càmera (el de Pesca), només si el joc és al davant: en segon pla no fa cas."""
        try:
            hwnd, _ = pesca.finestra_minecraft()
        except SystemExit:
            return
        if user32.GetForegroundWindow() == hwnd:
            log.info("Cercle de càmera")
            pesca.cercle()

    def per_segon(self):
        ara = time.perf_counter()
        while self.recents and ara - self.recents[0] > 1:
            self.recents.popleft()
        return len(self.recents)

    def prem(self, avall, via=None):
        """Baixa (avall) o puja el botó o la tecla; torna la via feta servir ("msg" o "real")
        perquè pugi per la mateixa. Amb el joc al davant, el joc (SDL) no fa cas dels missatges
        de clic: cal un clic de veritat."""
        if via is None:
            via = "msg" if self.on == "joc" and user32.GetForegroundWindow() != self.hwnd else "real"
        if via == "msg":
            if self.boto == "tecla":
                scan = user32.MapVirtualKeyW(self.vk_clic, 0)
                user32.SendMessageW(self.hwnd, 0x0100 if avall else 0x0101, self.vk_clic,
                                    (1 if avall else 0xC0000001) | scan << 16)  # WM_KEYDOWN / WM_KEYUP
            else:
                baixa, puja, mk = MISSATGES[self.boto]
                user32.SendMessageW(self.hwnd, baixa if avall else puja, mk if avall else 0, 0)
        elif self.boto == "tecla":
            scan = user32.MapVirtualKeyW(self.vk_clic, 0)
            user32.keybd_event(self.vk_clic, scan, 0 if avall else 0x0002, 0)  # 2 = KEYEVENTF_KEYUP
        else:
            baixa, puja = BOTONS[self.boto]
            user32.mouse_event(baixa if avall else puja, 0, 0, 0, 0)
        return via

    def clic(self, durada):
        via = self.prem(True)
        time.sleep(durada)
        self.prem(False, via)

    def deixa(self):
        """Puja el botó que s'estava mantenint (si n'hi ha cap)."""
        via, self.premut = self.premut, None
        if via:
            self.prem(False, via)

    def fil(self):
        ctypes.windll.winmm.timeBeginPeriod(1)  # sleep() precís de 1 ms (si no, uns 15 ms)
        abans = False
        proper = 0.0
        mirat_joc = 0.0
        premudes = None
        mirat = 0.0
        while True:
            if self.premut and not (self.clicant and self.mantingut):
                self.deixa()             # abans que res: també mentre es tria una tecla nova
            if self.capta:
                # la primera tecla que es prem de nou (el clic al botó «canvia» no compta: ja era premuda)
                ara_premudes = {vk for vk in range(2, 0xFF) if user32.GetAsyncKeyState(vk) & 0x8000}
                if premudes is None:      # primera volta: el que ja era premut no compta
                    premudes = ara_premudes
                noves = sorted(vk for vk in ara_premudes - premudes
                               if self.capta_ratoli or vk not in RATOLI)
                premudes = ara_premudes
                if noves:
                    capta, self.capta = self.capta, None
                    capta(None if noves[0] == 0x1B else noves[0])  # Esc cancel·la
                    abans = True          # la tecla nova encara és premuda: que no engegui en deixar-la
                time.sleep(0.005)
                continue
            premudes = None
            prem = self.vigila and bool(user32.GetAsyncKeyState(self.vk) & 0x8000)
            if prem != abans:
                if self.mode == "commutar":
                    if prem:
                        self.atura("tecla d'activació") if self.clicant else self.engega()
                elif prem:
                    self.engega()
                else:
                    self.atura("tecla d'activació deixada anar")
                abans = prem
                proper = time.perf_counter()
            ara = time.perf_counter()
            if self.clicant and self.durab and ara - mirat >= 0.5:
                mirat = ara
                vermella = self.mira_eina()
                if (vermella, self.vista) != self.eina_abans:
                    self.eina_abans = (vermella, self.vista)
                    log.info("Eina: %s (casella %d)",
                             {None: "no la veig", False: "bé", True: "VERMELLA"}[vermella], self.vista)
                self.cec = self.cec + 1 if vermella is None else 0
                if vermella:
                    self.error = "Aturat: l'eina és a punt de trencar-se (la barra de durabilitat és vermella)."
                    self.atura(self.error)
                # sense haver-la vist mai no comença; si la perd, espera 5 s (un menú que s'obre i es tanca)
                elif vermella is None and (self.cec >= 10 or not self.vista):
                    self.error = "Aturat per no trencar l'eina: no la veig. " + self.motiu
                    self.atura(self.error)
            if self.clicant and ara - mirat_joc >= 0.5:
                mirat_joc = ara
                self.mira_joc()
            if self.clicant and self.camera and time.time() >= self.prox_camera:
                self.prox_camera = time.time() + random.uniform(*pesca.CAMERA)
                self.mou_camera()
            if self.clicant and self.mantingut:
                if not self.premut or ara >= self.reprem:
                    self.mante(ara)
            elif self.clicant and ara >= proper:
                interval = 1 / self.cps
                # el joc mira algunes tecles i el botó dret un cop per tic (50 ms): un clic de 10 ms se li escapa
                self.clic(min(0.06, interval / 2))
                self.clics += 1
                self.recents.append(ara)
                proper = max(proper + interval, ara)  # si va tard, no fa ràfegues per recuperar
                if self.limit and self.clics >= self.limit:
                    self.atura("límit de clics")
            time.sleep(0.001)


FONS = "#1e1e1e"
TEXT = {"bg": FONS, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
PETIT = {"bg": FONS, "fg": "#8b8b8b", "font": ("Segoe UI", 8)}
BOTO = {"relief": "flat", "bg": "#333", "fg": "#e8e8e8", "activebackground": "#444",
        "activeforeground": "#e8e8e8", "font": ("Segoe UI", 10), "cursor": "hand2"}
CAMP = {"bg": "#333", "fg": "#e8e8e8", "relief": "flat", "insertbackground": "#e8e8e8",
        "justify": "center", "font": ("Segoe UI", 11), "width": 6}


class Opcions(tk.Frame):
    """Botons units on només n'hi ha un de triat (com unes pestanyes petites)."""

    def __init__(self, pare, opcions, valor, quan_canvia):
        super().__init__(pare, bg=FONS)
        self.valor, self.quan_canvia, self.botons = valor, quan_canvia, {}
        for clau, text in opcions:
            b = tk.Button(self, text=text, command=lambda c=clau: self.tria(c), padx=8, bd=0, **BOTO)
            b.pack(side="left", padx=(0, 2))
            self.botons[clau] = b
        self.pinta()

    def tria(self, clau):
        self.valor = clau
        self.pinta()
        self.quan_canvia(clau)

    def pinta(self):
        for clau, b in self.botons.items():
            triat = clau == self.valor
            b.config(bg="#238636" if triat else "#333", fg="#ffffff" if triat else "#b0b0b0",
                     activebackground="#2ea043" if triat else "#444")


class Pestanya:
    """La pestanya «Clicker» de Minecraft Gadgets, amb el mateix aspecte que la de Pesca."""

    def __init__(self, pare):
        self.c = c = Clicker()
        c.carrega()
        self.canviant = None       # "vk" o "vk_clic" mentre s'espera la tecla nova
        self.f = f = tk.Frame(pare, bg=FONS)
        f.columnconfigure(1, weight=1)

        self.estat = tk.Label(f, font=("Segoe UI", 18, "bold"), bg=FONS, anchor="w")
        self.estat.grid(row=0, column=0, columnspan=2, sticky="w")
        self.clics = self.fila(1, "Clics", lambda pare: tk.Label(pare, anchor="e", **TEXT))
        self.ara = self.fila(2, "Clics per segon ara", lambda pare: tk.Label(pare, anchor="e", **TEXT))
        tk.Frame(f, bg="#333", height=1).grid(row=3, column=0, columnspan=2, sticky="ew", pady=8)

        self.b_vk = self.fila(4, "Tecla d'activació",
                              lambda pare: tk.Button(pare, command=lambda: self.canvia("vk"), padx=10, **BOTO))
        self.fila(5, "Mode", lambda pare: Opcions(pare, (("mantenir", "Mantenir"), ("commutar", "Toggle")),
                                                    c.mode, lambda v: self.posa("mode", v)))
        self.cps = self.fila(6, "Clics per segon", lambda pare: tk.Entry(pare, **CAMP))
        self.limit = self.fila(7, "Aturar a (0 = mai)", lambda pare: tk.Entry(pare, **CAMP))
        for camp in (self.cps, self.limit):
            camp.bind("<KeyRelease>", lambda _: self.desa())
            camp.bind("<FocusOut>", lambda _: self.mostra_camps())
        self.fila(8, "Què clica", lambda pare: Opcions(
            pare, (("esquerre", "Esquerre"), ("mig", "Mig"), ("dret", "Dret"), ("tecla", "Tecla")),
            c.boto, lambda v: self.posa("boto", v)))
        self.l_vk_clic = tk.Label(f, text="Tecla que prem", anchor="w", **TEXT)
        self.b_vk_clic = tk.Button(f, command=lambda: self.canvia("vk_clic"), padx=10, **BOTO)
        self.fila(10, "On clica", lambda pare: Opcions(pare, (("tot", "A tot arreu"), ("joc", "Només al joc")),
                                                         c.on, lambda v: self.posa("on", v)))

        self.fila(11, "Com clica", lambda pare: Opcions(
            pare, ((False, "Clics"), (True, "Mantingut (minar)")), c.mantingut, lambda v: self.posa("mantingut", v)))
        self.fila(12, "Moure la càmera (anti-AFK)", lambda pare: Opcions(
            pare, ((False, "No"), (True, "Sí")), c.camera, lambda v: self.posa("camera", v)))
        self.fila(13, "Parar si l'eina es trenca", lambda pare: Opcions(
            pare, ((False, "No"), (True, "Sí")), c.durab, lambda v: self.posa("durab", v)))
        self.l_eina = tk.Label(f, text="Casella · escala GUI", anchor="w", **TEXT)
        self.f_eina = tk.Frame(f, bg=FONS)
        self.casella = tk.Entry(self.f_eina, **{**CAMP, "width": 5})
        self.escala = tk.Entry(self.f_eina, **{**CAMP, "width": 3})
        self.casella.pack(side="left", padx=(0, 4))
        self.escala.pack(side="left")
        for camp in (self.casella, self.escala):
            camp.bind("<KeyRelease>", lambda _: self.desa())
            camp.bind("<FocusOut>", lambda _: self.mostra_camps())
        self.mostra_camps()

        self.avis = tk.Label(f, anchor="w", justify="left", wraplength=330, **PETIT)
        self.avis.grid(row=15, column=0, columnspan=2, sticky="w", pady=(8, 0))
        baix = tk.Frame(f, bg=FONS)
        baix.grid(row=16, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        tk.Button(baix, text="? Ajuda", width=9, command=lambda: messagebox.showinfo("Ajuda", AJUDA, parent=f),
                  **BOTO).pack(side="left")
        signa = tk.Label(baix, text="Developed by Vlarac", cursor="hand2",
                         bg=FONS, fg="#6e7681", font=("Segoe UI", 8, "underline"))
        signa.pack(side="right")
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))
        self.stop = tk.Button(f, text="⏹ STOP", command=c.atura, relief="flat", fg="#ffffff",
                              font=("Segoe UI", 11, "bold"), pady=4)
        self.stop.grid(row=17, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.pinta()

    def fila(self, r, text, fer):
        tk.Label(self.f, text=text, anchor="w", **TEXT).grid(row=r, column=0, sticky="w", padx=(0, 16), pady=2)
        w = fer(self.f)
        w.grid(row=r, column=1, sticky="e", pady=2)
        return w

    def posa(self, nom, valor):
        setattr(self.c, nom, valor)
        self.c.desa_config()

    def desa(self):
        try:
            self.c.cps = min(max(float(self.cps.get().replace(",", ".")), 1), 100)
        except ValueError:
            pass                    # a mig escriure: es queda el valor d'abans
        try:
            self.c.limit = max(int(self.limit.get()), 0)
        except ValueError:
            pass
        text = self.casella.get().strip().lower()
        try:
            self.c.fixa = 0 if text in ("", "auto") else min(max(int(text), 0), 9)   # 0 = auto
        except ValueError:
            pass
        try:
            self.c.escala = min(max(int(self.escala.get()), 1), 8)
        except ValueError:
            pass
        self.c.desa_config()

    def mostra_camps(self):
        """En sortir del camp, hi deixa el valor que es fa servir de veritat."""
        for camp, valor in ((self.cps, f"{self.c.cps:g}"), (self.limit, str(self.c.limit)),
                            (self.casella, str(self.c.fixa or "auto")), (self.escala, str(self.c.escala))):
            camp.delete(0, "end")
            camp.insert(0, valor)

    def canvia(self, quina):
        """Espera la tecla nova (a qualsevol finestra; el fil del clicker la detecta)."""
        self.c.atura("canvi de tecla")
        self.canviant = quina
        self.c.capta_ratoli = quina == "vk"   # la tecla que prem el clicker ha de ser del teclat
        self.c.capta = lambda vk: self.tecla_nova(quina, vk)

    def tecla_nova(self, quina, vk):    # crida-la des del fil del clicker
        if vk is not None:
            setattr(self.c, quina, vk)
            self.c.desa_config()
        self.canviant = None

    def pinta(self):
        c = self.c
        if c.clicant:
            self.estat.config(text="● Premut (minant)" if c.mantingut else "● Clicant", fg="#7ee787")
            self.stop.config(state="normal", bg="#b62324", activebackground="#da3633")
        else:
            self.estat.config(text="○ Aturat", fg="#8b8b8b")
            self.stop.config(state="disabled", bg="#333")
        # en mantingut no es fan clics: un 0 semblaria que no fa res
        self.clics.config(text="—" if c.mantingut else f"{c.clics}" + (f" / {c.limit}" if c.limit else ""))
        self.ara.config(text="—" if c.mantingut else str(c.per_segon()))
        self.b_vk.config(text="prem…" if self.canviant == "vk" else nom_tecla(c.vk))
        self.b_vk_clic.config(text="prem…" if self.canviant == "vk_clic" else nom_tecla(c.vk_clic))
        if c.durab:
            self.l_eina.grid(row=14, column=0, sticky="w", padx=(0, 16), pady=2)
            self.f_eina.grid(row=14, column=1, sticky="e", pady=2)
        else:
            self.l_eina.grid_remove()
            self.f_eina.grid_remove()
        if c.boto == "tecla":
            self.l_vk_clic.grid(row=9, column=0, sticky="w", padx=(0, 16), pady=2)
            self.b_vk_clic.grid(row=9, column=1, sticky="e", pady=2)
        else:
            self.l_vk_clic.grid_remove()
            self.b_vk_clic.grid_remove()
        mateix = c.on == "tot" and (c.vk == c.vk_clic if c.boto == "tecla"
                                    else RATOLI.get(c.vk) == {"esquerre": "Clic esq.", "mig": "Clic mig",
                                                              "dret": "Clic dret"}[c.boto])
        if c.error:
            self.avis.config(text=c.error)
        elif self.canviant:
            self.avis.config(text="Prem la tecla o el botó del ratolí nou (Esc per cancel·lar).")
        elif mateix:
            self.avis.config(text="Compte: la tecla d'activació és la mateixa que clica; tria'n una altra.")
        elif c.mantingut:
            self.avis.config(text=(f"Mantén {nom_tecla(c.vk)} premuda: el botó es manté premut (minar) fins que la deixis."
                                   if c.mode == "mantenir" else
                                   f"Prem {nom_tecla(c.vk)} per engegar o aturar: el botó es manté premut (minar)."))
        elif c.mode == "mantenir":
            self.avis.config(text=f"Mantén {nom_tecla(c.vk)} premuda per clicar"
                                  + (" dins del joc." if c.on == "joc" else " on hi ha el cursor."))
        else:
            self.avis.config(text=f"Prem {nom_tecla(c.vk)} per engegar o aturar.")
        if c.clicant and c.durab and c.vista:   # perquè es vegi que la protecció funciona
            self.avis.config(text=f"Vigilant l'eina de la casella {c.vista}. " + self.avis.cget("text"))
        self.f.after(100, self.pinta)

def prova():
    """Comprova el comptador, el límit i la velocitat amb una tecla que no fa res (F24)."""
    c = Clicker()
    c.vigila = False
    c.boto, c.vk_clic, c.cps, c.limit = "tecla", 0x87, 20, 10
    inici = time.perf_counter()
    c.engega()
    while c.clicant:
        time.sleep(0.01)
    durada = time.perf_counter() - inici
    assert c.clics == 10, c.clics
    assert 0.3 < durada < 0.7, durada  # 10 clics a 20/s: 9 intervals, ~0,45 s
    print(f"OK: {c.clics} clics en {durada:.2f} s; tecla d'activació: {nom_tecla(c.vk)}")


if __name__ == "__main__" and sys.argv[1:] == ["prova"]:
    prova()
