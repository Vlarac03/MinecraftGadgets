"""Minecraft Gadgets: pestanyes Pesca (tauler de diners + pesca automàtica) i Clicker (clicker.py).

El botó «Activa la pesca» (o la tecla d'activació del Clicker, a la pestanya Pesca) engega
la pesca automàtica de pesca.py (en segon pla), i el mateix botó l'atura. La pestanya
«⚙ Ajustos» té els de pesca, els del clicker i els generals (idioma, escala, etc.).

Llegeix el xat del registre del joc (logs/latest.log) mentre jugues i calcula,
des que obres l'app (o des que prems «Reinicia»), sense comptar les estones
en pausa:
  diners/hora, diners/minut, diners/peix, peixos pescats i venuts, total.

Fa servir els missatges del servidor:
  «El jugador <tu> ha pescado: ...»        -> un peix pescat
  «Has vendido 3 pez/peces por  $2.339,7.» -> una venda (/pesca sellall)

Executa:  python diners.py      (o MinecraftGadgets.exe)
"""
import glob
import json
import os
import re
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

import actualitza
import pesca
import registre
import textos
from clicker import BOTO, CAMP, CONFIG, FONS, Opcions, Pestanya, escriu_config, llegeix_config, nom_tecla
from textos import t

# el servidor posa icones (caràcters privats) abans del text i abans del $
PESCAT = re.compile(r"\[CHAT\].*?El jugador (\S+) ha pescado: (.+)")
VENUT = re.compile(r"\[CHAT\].*?Has vendido (\d+) pez/peces por\D*([\d.,]+)")
VENUT_SHOP = re.compile(r"\[CHAT\].*?Has vendido (\d+) de .+? por\D*([\d.,]+)")
USUARI = re.compile(r"Setting user: (\S+)")

# rangs de temps de l'anti-AFK que es poden canviar a «⚙ Ajustos» (desats entre sessions)
RANGS = [("CAMERA", "s", 1), ("PAS", "min", 60), ("VENDA", "min", 60)]   # el nom es tradueix amb t("rang_...")


DEFECTE = {nom: getattr(pesca, nom) for nom, *_ in RANGS}
ESPERA = pesca.INACTIU               # s sense tocar res abans de la càmera i el pas, si s'espera
DAVANT = True                        # la finestra, sempre al davant


def carrega_config():
    """Aplica a pesca.py els ajustos desats (si n'hi ha i són bons)."""
    global DAVANT
    try:
        with open(CONFIG, encoding="utf-8") as f:
            desat = json.load(f)
        DAVANT = bool(desat.get("DAVANT", True))
        escala = desat.get("ESCALA", (desat.get("CLICKER") or {}).get("escala"))   # fins a la v2.7, era del Clicker
        if isinstance(escala, int) and 1 <= escala <= 8:
            pesca.ESCALA = escala
        # fins a la v2.8.0, la protecció era a part per a la canya i per al clicker: si n'hi havia una, queda
        mogut = desat.get("MOGUT", 0)
        pesca.MOGUT = mogut if isinstance(mogut, int) and 0 <= mogut <= 9 else 0
        pesca.MENJAR = desat.get("MENJAR") is True
        casella = desat.get("MENJAR_CASELLA", pesca.MENJAR_CASELLA)
        pesca.MENJAR_CASELLA = casella if isinstance(casella, int) and 1 <= casella <= 9 else 9
        pesca.PROTEGIR = bool(desat.get("PROTEGIR")) or (desat.get("CLICKER") or {}).get("durab") is True
        avisos_desats = desat.get("AVISOS") or {}
        for cosa, triat in avisos_desats.items():
            if cosa in pesca.AVISOS and isinstance(triat, dict):
                pesca.AVISOS[cosa].update({k: v is True for k, v in triat.items() if k in pesca.AVISOS[cosa]})
        # migració des de v2.11.0: «mogut» i «eina» hereten parar de MOGUT i PROTEGIR si no hi era desat
        if not isinstance(avisos_desats.get("mogut"), dict) or "parar" not in avisos_desats["mogut"]:
            pesca.AVISOS["mogut"]["parar"] = pesca.MOGUT > 0
        if not isinstance(avisos_desats.get("eina"), dict) or "parar" not in avisos_desats["eina"]:
            pesca.AVISOS["eina"]["parar"] = pesca.PROTEGIR
        else:
            pesca.PROTEGIR = pesca.AVISOS["eina"]["parar"]
    except (OSError, ValueError, AttributeError, TypeError):
        return                     # sense fitxer o fitxer espatllat: valors per defecte
    try:
        for nom, *_ in RANGS:
            a, b = (float(x) for x in desat[nom])
            if 1 <= a <= b:
                setattr(pesca, nom, (a, b))
        pesca.ACTIU.update({k: bool(v) for k, v in desat.get("ACTIU", {}).items() if k in pesca.ACTIU})
        pesca.INACTIU = ESPERA if desat.get("ESPERA", True) else 0
    except (ValueError, KeyError, TypeError, AttributeError):
        pass                       # sense rangs desats o espatllats: valors per defecte


def desa_config():
    escriu_config({**llegeix_config(), **{nom: list(getattr(pesca, nom)) for nom, *_ in RANGS},
                   "ACTIU": pesca.ACTIU, "ESPERA": pesca.INACTIU > 0,
                   "PROTEGIR": pesca.PROTEGIR, "MOGUT": pesca.MOGUT, "AVISOS": pesca.AVISOS,
                   "MENJAR": pesca.MENJAR, "MENJAR_CASELLA": pesca.MENJAR_CASELLA, "ESCALA": pesca.ESCALA, "DAVANT": DAVANT})


def diners(text):
    """'2.339,7.' -> 2339.7 (punt de milers, coma decimal, punt final de frase)."""
    return float(text.rstrip(".").replace(".", "").replace(",", "."))


def format_diners(x):
    """2339.7 -> '$2.339,70', com al joc."""
    return "$" + f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


buscar_registre = pesca.buscar_registre


class Comptador:
    def __init__(self):
        self.usuari = None
        self.reinicia()

    def reinicia(self):
        self.inici = None          # primer peix o venda vist
        self.pausat_des = None     # quan s'ha posat en pausa (None: comptant)
        self.temps_pausat = 0.0    # segons en pausa des de l'inici
        self.pescats = self.venuts = self.vendes = 0
        self.total = 0.0
        self.ultima = None         # (quants peixos, diners) de l'última venda

    def pausa(self, ara):
        """Pausa o continua; torna True si ara queda en pausa."""
        if self.pausat_des is None:
            self.pausat_des = ara
            return True
        if self.inici is not None:
            self.temps_pausat += ara - max(self.pausat_des, self.inici)
        self.pausat_des = None
        return False

    def linia(self, text, ara):
        m = USUARI.search(text)
        if m:
            self.usuari = m.group(1)
            return
        if self.pausat_des is not None:  # en pausa: ni peixos ni vendes
            return
        m = PESCAT.search(text)
        if m and (self.usuari is None or m.group(1) == self.usuari):
            self.inici = ara if self.inici is None else self.inici
            self.pescats += 1
            return
        m = VENUT.search(text)
        if m:
            self.inici = ara if self.inici is None else self.inici
            n, d = int(m.group(1)), diners(m.group(2))
            self.venuts += n
            self.vendes += 1
            self.total += d
            self.ultima = (n, d)

    def resum(self, ara):
        if self.inici is None:
            minuts = 0
        else:
            ara = ara if self.pausat_des is None else max(self.pausat_des, self.inici)
            minuts = (ara - self.inici - self.temps_pausat) / 60
        per_min = self.total / minuts if minuts >= 1 else 0
        return {
            "hora": per_min * 60,
            "minut": per_min,
            "peix": self.total / self.venuts if self.venuts else 0,
            "minuts": minuts,
        }


class ComptadorShop:
    """Comptador de vendes de /shop (mineria): agrupa les línies seguides d'una mateixa venda."""

    def __init__(self):
        self.reinicia()

    def reinicia(self):
        self.inici = None
        self.pausat_des = None
        self.temps_pausat = 0.0
        self.vendes = 0
        self.total = 0.0
        self.ultima = 0.0
        self._ultim_t = None

    def pausa(self, ara):
        if self.pausat_des is None:
            self.pausat_des = ara
            return True
        if self.inici is not None:
            self.temps_pausat += ara - max(self.pausat_des, self.inici)
        self.pausat_des = None
        return False

    def linia(self, text, ara):
        if self.pausat_des is not None:
            return
        m = VENUT_SHOP.search(text)
        if not m:
            return
        d = diners(m.group(2))
        if self.inici is None:
            self.inici = ara
        if self._ultim_t is not None and ara - self._ultim_t <= 10.0:
            self.ultima += d
        else:
            self.vendes += 1
            self.ultima = d
        self.total += d
        self._ultim_t = ara

    def resum(self, ara):
        if self.inici is None:
            minuts = 0
        else:
            ara = ara if self.pausat_des is None else max(self.pausat_des, self.inici)
            minuts = (ara - self.inici - self.temps_pausat) / 60
        per_min = self.total / minuts if minuts >= 1 else 0
        return {
            "hora": per_min * 60,
            "minut": per_min,
            "venda": self.total / self.vendes if self.vendes else 0,
            "minuts": minuts,
        }


class App:
    def __init__(self):
        self.c = Comptador()
        self.c_shop = ComptadorShop()
        self.cami = buscar_registre()
        self.f = None
        self.pos = 0
        self.fil = None                  # fil de la pesca automàtica
        self.parar = threading.Event()
        self.msg_pesca = t("pesca_aturada_inici")

        registre.obre(actualitza.VERSION)
        actualitza.neteja()              # l'exe antic d'una actualització, o una baixada a mitges
        carrega_config()                 # abans de fer els ajustos, que mostren els valors desats
        self.arrel = arrel = tk.Tk()
        arrel.title("Minecraft Gadgets")
        arrel.report_callback_exception = lambda *e: registre.log.error("ERROR a la finestra", exc_info=e)
        # a l'exe, els fitxers afegits són a la carpeta temporal _MEIPASS
        icona = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icona.ico")
        if os.path.exists(icona):
            arrel.iconbitmap(icona)
            arrel.iconbitmap(default=icona)  # també la de la classe: la barra de tasques hi posava la ploma de Tk
        arrel.attributes("-topmost", DAVANT)
        arrel.configure(bg=FONS, padx=14, pady=10)
        arrel.resizable(False, False)
        self.w = tk.Frame(arrel, bg=FONS)   # la pestanya Pesca
        self.ajustos = tk.Frame(arrel, bg=FONS)
        seccions = tk.Frame(self.ajustos, bg=FONS)
        seccions.grid(row=1, column=0, sticky="nsew")
        clicker = Pestanya(arrel, seccions, shop_stats=self.c_shop, fmt_diners=format_diners)
        self.clicker = clicker.c
        self.clicker.ocupat = lambda: self.fil is not None and self.fil.is_alive()
        self.pinta_avis = {}
        self.opt_protegir = None
        # el que val per a la pesca i el clicker alhora va a General i Anti-AFK; Clicker només té el seu
        aj = {"general": self.ajustos_generals(seccions), "antiafk": self.ajustos_antiafk(seccions),
              "clicker": clicker.aj, "avisos": self.ajustos_avisos(seccions)}
        for marc in aj.values():
            marc.grid(row=0, column=0, sticky="nsew")   # una sobre l'altra: la finestra no canvia de mida
        Opcions(self.ajustos, [(nom, t(nom)) for nom in aj], "general",
                lambda nom: aj[nom].tkraise()).grid(row=0, column=0, sticky="w", pady=(0, 10))
        aj["general"].tkraise()

        pestanyes = tk.Frame(arrel, bg=FONS)
        pestanyes.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        botons_p = {}

        def mostra(nom):
            for n, (boto_p, marc) in botons_p.items():
                boto_p.config(bg="#333" if n == nom else FONS, fg="#e8e8e8" if n == nom else "#8b8b8b")
                if n == nom:
                    marc.tkraise()  # totes a la mateixa casella: la finestra no canvia de mida
            if nom != "ajustos":     # a ⚙ la tecla segueix fent el de la pestanya d'abans
                self.clicker.objectiu = nom

        for nom, marc in (("pesca", self.w), ("clicker", clicker.f), ("ajustos", self.ajustos)):
            botons_p[nom] = (tk.Button(pestanyes, text=t(nom), command=lambda n=nom: mostra(n), relief="flat",
                                       activebackground="#444", font=("Segoe UI", 10, "bold"), padx=10,
                                       bd=0, highlightthickness=0, takefocus=0), marc)
            botons_p[nom][0].pack(side="left", padx=(0, 4))
            marc.grid(row=1, column=0, sticky="nsew")
        self.w.columnconfigure(1, weight=1)
        mostra("pesca")
        estil = {"bg": FONS, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
        gran = {"bg": FONS, "fg": "#7ee787", "font": ("Segoe UI", 18, "bold")}

        self.hora = tk.Label(self.w, **gran)
        self.hora.grid(row=0, column=0, columnspan=2, sticky="w")
        self.files = {}
        for i, clau in enumerate(("minut", "peix", "total", "peixos", "ultima", "temps"), start=1):
            tk.Label(self.w, text=t(clau), anchor="w", **estil).grid(row=i, column=0, sticky="w", padx=(0, 16))
            self.files[clau] = tk.Label(self.w, anchor="e", **estil)
            self.files[clau].grid(row=i, column=1, sticky="e")
        self.estat = tk.Label(self.w, anchor="w", justify="left", wraplength=330, bg=FONS, fg="#8b8b8b",
                              font=("Segoe UI", 8))
        self.estat.grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.boto_pesca = tk.Button(self.w, command=self.pesca, relief="flat", fg="#ffffff",
                                    font=("Segoe UI", 11, "bold"), pady=4)
        self.boto_pesca.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.estat_pesca = tk.Label(self.w, anchor="w", justify="left", wraplength=330, bg=FONS,
                                    fg="#8b8b8b", font=("Segoe UI", 8))
        self.estat_pesca.grid(row=11, column=0, columnspan=2, sticky="w", pady=(4, 0))
        botons = tk.Frame(self.w, bg=FONS)
        botons.grid(row=8, column=0, sticky="w", pady=(6, 0))
        boto = {"relief": "flat", "bg": "#333", "fg": "#e8e8e8", "activebackground": "#444", "padx": 8}
        self.boto_pausa = tk.Button(botons, text=t("pausa"), command=self.pausa, **boto)
        self.boto_pausa.pack(side="left", padx=(0, 6))
        tk.Button(botons, text=t("reinicia"), command=self.reinicia, **boto).pack(side="left")
        signa = tk.Label(self.w, text="Developed by Vlarac", cursor="hand2",
                         bg=FONS, fg="#6e7681", font=("Segoe UI", 8, "underline"))
        signa.grid(row=8, column=1, sticky="e", pady=(6, 0))
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))

        self.obrir(final=True)
        self.actualitza()
        self.tecla()
        self.w.mainloop()

    def tecla(self):
        """La tecla d'activació a la pestanya Pesca: el fil del clicker ho demana, aquí (fil de Tk) es fa."""
        if self.clicker.peticio_pesca:
            self.clicker.peticio_pesca = False
            self.pesca()
        self.w.after(50, self.tecla)

    def reinicia(self):
        self.c.reinicia()
        self.boto_pausa.config(text=t("pausa"))
        self.pinta()

    def pausa(self):
        pausat = self.c.pausa(time.time())
        self.boto_pausa.config(text=t("continua") if pausat else t("pausa"))
        self.pinta()

    def ajustos_antiafk(self, pare):
        """Secció «Anti-AFK» de ⚙ Ajustos: quines accions es fan i cada quant (a l'atzar dins del rang).
        El cercle de càmera val per a la pesca i el clicker; el pas i la venda, només per a la pesca."""
        w = tk.Frame(pare, bg=FONS)
        text = {"bg": FONS, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
        camps = {}
        caixa = {"bg": FONS, "fg": "#e8e8e8", "selectcolor": "#333", "activebackground": FONS,
                 "activeforeground": "#e8e8e8", "font": ("Segoe UI", 11), "anchor": "w", "cursor": "hand2"}
        actius = {}
        for i, (nom, unitat, factor) in enumerate(RANGS):
            actius[nom] = tk.BooleanVar(value=pesca.ACTIU[nom])
            tk.Checkbutton(w, text=t("rang_" + nom), variable=actius[nom], **caixa).grid(
                row=i, column=0, sticky="w", padx=(0, 16), pady=3)
            parell = []
            for j, valor in enumerate(getattr(pesca, nom)):
                e = tk.Entry(w, **CAMP)
                e.insert(0, f"{valor / factor:g}")
                e.grid(row=i, column=1 + 2 * j, pady=3)
                parell.append(e)
            tk.Label(w, text=t("a"), **text).grid(row=i, column=2, padx=4)
            tk.Label(w, text=unitat, **text).grid(row=i, column=4, sticky="w", padx=(6, 0))
            camps[nom] = (parell, factor)
        espera = tk.BooleanVar(value=pesca.INACTIU > 0)
        tk.Checkbutton(w, text=t("esperar", s=ESPERA), variable=espera, justify="left", **caixa).grid(
            row=3, column=0, columnspan=5, sticky="w", pady=(8, 0))
        avis = tk.Label(w, text=t("atzar"), anchor="w", justify="left", bg=FONS, fg="#8b8b8b", font=("Segoe UI", 8))
        avis.grid(row=4, column=0, columnspan=5, sticky="w", pady=(6, 0))

        def desa():
            nous = {}
            for nom, (parell, factor) in camps.items():
                try:
                    a, b = (float(e.get().replace(",", ".")) * factor for e in parell)
                except ValueError:
                    avis.config(text=t("no_numero"), fg="#f85149")
                    return
                if not 1 <= a <= b:
                    avis.config(text=t("minim_maxim"), fg="#f85149")
                    return
                nous[nom] = (a, b)
            for nom, rang in nous.items():
                setattr(pesca, nom, rang)   # pesca.py els llegeix cada vegada que programa la propera
            pesca.ACTIU.update({nom: v.get() for nom, v in actius.items()})
            pesca.INACTIU = ESPERA if espera.get() else 0
            desa_config()
            avis.config(text=t("desat"), fg="#7ee787")

        def defecte():
            for nom, (parell, factor) in camps.items():
                for e, valor in zip(parell, DEFECTE[nom]):
                    e.delete(0, "end")
                    e.insert(0, f"{valor / factor:g}")
            for v in actius.values():
                v.set(True)
            espera.set(True)
        baix = tk.Frame(w, bg=FONS)
        baix.grid(row=6, column=0, columnspan=5, sticky="ew", pady=(12, 0))
        tk.Button(baix, text=t("per_defecte"), command=defecte, padx=8, **BOTO).pack(side="left")
        tk.Button(baix, text=t("desa"), command=desa, relief="flat", bg="#238636", activebackground="#2ea043",
                  fg="#ffffff", font=("Segoe UI", 10, "bold"), width=9, cursor="hand2").pack(side="right")
        return w

    def ajustos_avisos(self, pare):
        """Secció «Avisos» de ⚙ Ajustos: què fer quan passa cada cosa (pesca.AVISOS), cada botó per separat
        (verd = activat). La pesca i el clicker ho llegeixen en el moment: no cal reiniciar-los."""
        w = tk.Frame(pare, bg=FONS)
        w.columnconfigure(1, weight=1)

        def pinta(cosa, clau, b):
            on = pesca.AVISOS[cosa][clau]
            b.config(bg="#238636" if on else "#333", fg="#ffffff" if on else "#b0b0b0",
                     activebackground="#2ea043" if on else "#444")

        def canvia(cosa, clau, b):
            pesca.AVISOS[cosa][clau] = not pesca.AVISOS[cosa][clau]
            pinta(cosa, clau, b)
            if (cosa, clau) == ("eina", "parar"):
                pesca.PROTEGIR = pesca.AVISOS["eina"]["parar"]
                if self.opt_protegir:
                    self.opt_protegir.valor = pesca.PROTEGIR
                    self.opt_protegir.pinta()
            desa_config()
        for r, (cosa, botons) in enumerate(pesca.AVISOS.items()):
            tk.Label(w, text=t("avis_" + cosa), anchor="w", bg=FONS, fg="#e8e8e8", font=("Segoe UI", 11)).grid(
                row=r, column=0, sticky="w", padx=(0, 16), pady=2)
            marc = tk.Frame(w, bg=FONS)
            marc.grid(row=r, column=1, sticky="e", pady=2)
            for clau in botons:
                b = tk.Button(marc, text=t("boto_" + clau), padx=8, bd=0, **BOTO)
                b.config(command=lambda c=cosa, k=clau, b=b: canvia(c, k, b))
                b.pack(side="left", padx=(0, 2))
                self.pinta_avis[(cosa, clau)] = lambda c=cosa, k=clau, b=b: pinta(c, k, b)
                pinta(cosa, clau, b)
        tk.Label(w, text=t("avisos_nota"), anchor="w", justify="left", wraplength=420, bg=FONS, fg="#8b8b8b",
                 font=("Segoe UI", 8)).grid(row=len(pesca.AVISOS), column=0, columnspan=2, sticky="w", pady=(8, 0))
        return w

    def ajustos_generals(self, pare):
        """Secció «General» de ⚙ Ajustos: idioma, escala de la GUI, sempre al davant, registre i actualitzacions."""
        w = tk.Frame(pare, bg=FONS)
        w.columnconfigure(1, weight=1)
        text = {"bg": FONS, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}

        def fila(r, etiqueta, widget):
            tk.Label(w, text=etiqueta, anchor="w", **text).grid(row=r, column=0, sticky="w", padx=(0, 16), pady=2)
            widget.grid(row=r, column=1, sticky="e", pady=2)
            return widget

        def idioma(nou):
            if nou == textos.IDIOMA:
                return
            if not messagebox.askyesno(t("idioma"), t("reobrir"), parent=w):
                tria.valor = textos.IDIOMA
                tria.pinta()
                return
            registre.log.info("Idioma: %s (es torna a obrir)", nou)
            self.parar.set()
            self.clicker.atura("canvi d'idioma")
            escriu_config({**llegeix_config(), "IDIOMA": nou})
            actualitza.reobre()
            self.arrel.destroy()
        tria = fila(0, t("idioma"), Opcions(w, list(textos.NOMS.items()), textos.IDIOMA, idioma))

        escala = fila(1, t("escala"), tk.Entry(w, **{**CAMP, "width": 3}))
        escala.insert(0, str(pesca.ESCALA))

        def canvia_escala(_):
            try:
                pesca.ESCALA = min(max(int(escala.get()), 1), 8)
            except ValueError:
                return                       # a mig escriure
            desa_config()
        escala.bind("<KeyRelease>", canvia_escala)
        escala.bind("<FocusOut>", lambda _: (escala.delete(0, "end"), escala.insert(0, str(pesca.ESCALA))))

        def davant(v):
            global DAVANT
            DAVANT = v
            self.arrel.attributes("-topmost", v)
            desa_config()
        fila(2, t("davant"), Opcions(w, ((False, t("no")), (True, t("si"))), DAVANT, davant))

        def protegir(v):
            pesca.PROTEGIR = v       # la pesca ho mira abans de cada llançament i el clicker cada 0,5 s
            pesca.AVISOS["eina"]["parar"] = v
            if ("eina", "parar") in self.pinta_avis:
                self.pinta_avis[("eina", "parar")]()
            desa_config()
        self.opt_protegir = fila(3, t("protegir_eina"), Opcions(w, ((False, t("no")), (True, t("si"))), pesca.PROTEGIR, protegir))

        def mogut(v):
            abans = pesca.MOGUT
            pesca.MOGUT = v          # la pesca ho mira a cada foto i el clicker cada 0,5 s
            if abans == 0 and v > 0:
                pesca.AVISOS["mogut"]["parar"] = True
                if ("mogut", "parar") in self.pinta_avis:
                    self.pinta_avis[("mogut", "parar")]()
            desa_config()
        fila(4, t("mogut_ajust"), Opcions(w, [(0, t("no"))] + [(n, str(n)) for n in range(1, 10)],
                                           pesca.MOGUT, mogut))

        def menjar(v):
            pesca.MENJAR = v         # la pesca ho mira entre llançaments i el clicker cada minut
            desa_config()
        fila(5, t("menjar"), Opcions(w, ((False, t("no")), (True, t("si"))), pesca.MENJAR, menjar))

        def casella_menjar(v):
            pesca.MENJAR_CASELLA = v
            desa_config()
        fila(6, t("casella_menjar"), Opcions(w, [(n, str(n)) for n in range(1, 10)], pesca.MENJAR_CASELLA,
                                              casella_menjar))

        tk.Frame(w, bg="#333", height=1).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        self.botons_registre(fila(8, t("registre"), tk.Frame(w, bg=FONS)))

        # actualització de l'exe des de GitHub (els fils només deixen el resultat a «res»: Tk va al fil principal)
        tk.Frame(w, bg="#333", height=1).grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        boto_act = fila(10, t("versio", v=actualitza.VERSION), tk.Button(w, text=t("cerca_act"), **BOTO))
        estat_act = tk.Label(w, text="", anchor="w", justify="left", wraplength=330, bg=FONS, fg="#8b8b8b",
                             font=("Segoe UI", 8))
        estat_act.grid(row=11, column=0, columnspan=2, sticky="w", pady=(4, 0))
        res = []

        def fil(feina, *args):
            try:
                res.append(("ok", feina(*args)))
            except Exception as e:
                registre.log.warning("Actualització: %r", e)
                # el motiu real (certificat, antivirus, límit de GitHub...) ajuda a saber per què falla
                res.append(("error", str(e) if isinstance(e, ValueError) else f"{t('sense_connexio')} ({e})"))

        def espera(quan_acaba):
            if not res:
                w.after(200, lambda: espera(quan_acaba))
                return
            quan_acaba(*res.pop())

        def cerca():
            boto_act.config(state="disabled")
            estat_act.config(text=t("cercant"), fg="#8b8b8b")
            threading.Thread(target=fil, args=(actualitza.versio_nova,), daemon=True).start()
            espera(trobada)

        def trobada(tipus, nova):
            boto_act.config(state="normal")
            if tipus == "error":
                estat_act.config(text=nova, fg="#f85149")
            elif nova is None:
                estat_act.config(text=t("ultima_versio", v=actualitza.VERSION), fg="#7ee787")
            elif messagebox.askyesno(t("actualitzacio"), t("la_poso", n=nova[0], v=actualitza.VERSION), parent=w):
                boto_act.config(state="disabled")
                estat_act.config(text=t("baixant", n=nova[0]), fg="#8b8b8b")
                threading.Thread(target=fil, args=(actualitza.instala, nova[1], nova[2]), daemon=True).start()
                espera(instal_lada)
            else:
                estat_act.config(text=t("disponible", n=nova[0]), fg="#8b8b8b")

        def instal_lada(tipus, _):
            if tipus == "ok":
                self.arrel.destroy()      # l'exe nou ja s'ha engegat
            else:
                boto_act.config(state="normal")
                estat_act.config(text=_, fg="#f85149")
        boto_act.config(command=cerca)
        return w

    def botons_registre(self, pare):
        """Copiar o desar el registre amb un clic, per poder-lo passar quan alguna cosa falla."""
        def estat():
            c = self.clicker
            if self.fil and self.fil.is_alive():     # només en parla de la que va (no poden anar alhora)
                registre.log.info("Estat ara: pescant · %s", self.msg_pesca)
            else:
                registre.log.info("Estat ara: clicker %s · %s · %s", "clicant" if c.clicant else "aturat",
                                  c.error or "sense avís", c.per_registre())

        def fet(boto, text, abans):
            boto.config(text=text)
            boto.after(2000, lambda: boto.config(text=abans))

        def copia():
            estat()
            self.arrel.clipboard_clear()
            self.arrel.clipboard_append(registre.text(300))
            self.arrel.update()
            fet(b_copia, t("copiat"), t("copiar_registre"))

        def desa():
            estat()
            desti = os.path.join(os.path.expanduser("~"), "Desktop", "MinecraftGadgets-registre.txt")
            try:
                with open(desti, "w", encoding="utf-8") as f:
                    f.write(registre.text(100_000))
                fet(b_desa, t("a_escriptori"), t("desar_registre"))
            except OSError:
                fet(b_desa, t("no_ha_pogut"), t("desar_registre"))

        estil = {**BOTO, "padx": 8, "bd": 0, "takefocus": 0}
        b_copia = tk.Button(pare, text=t("copiar_registre"), command=copia, **estil)
        b_copia.pack(side="left", padx=(0, 4))
        b_desa = tk.Button(pare, text=t("desar_registre"), command=desa, **estil)
        b_desa.pack(side="left")

    def pesca(self):
        """Activa o atura la pesca automàtica (en un fil, perquè la finestra no es bloquegi)."""
        if self.fil and self.fil.is_alive():
            registre.log.info("Pesca: atura")
            self.parar.set()             # el fil recull la canya i s'acaba sol
        elif self.clicker.clicant:       # tots dos alhora es trepitgen (clics, càmera)
            self.avis(t("atura_clicker"))
        else:
            self.parar = threading.Event()
            registre.log.info("Pesca: activa · protegir canya %s · menjar %s", pesca.PROTEGIR,
                              pesca.MENJAR_CASELLA if pesca.MENJAR else "no")
            self.fil = threading.Thread(target=self.fil_pesca, daemon=True)
            self.fil.start()
        self.pinta()

    def fil_pesca(self):
        try:
            hwnd, _ = pesca.finestra_minecraft()
            pesca.pescar(hwnd, self.parar, self.avis)
        except SystemExit as e:          # pesca.py s'atura amb un missatge (no troba el joc, el suro...)
            self.avis(str(e))
            pesca.avis("parat", str(e))
        except Exception as e:
            registre.log.exception("ERROR a la pesca")
            self.avis(t("error_pesca", e=e))
            pesca.avis("parat", t("error_pesca", e=e))

    def avis(self, text):
        registre.log.info("Pesca: %s", text)
        self.msg_pesca = text            # des del fil: només el desem, el pinta() el mostra

    def obrir(self, final):
        """Obre el registre; amb final=True només compta el que s'escrigui a partir d'ara."""
        if not self.cami:
            return
        if self.f:
            self.f.close()
        self.f = open(self.cami, encoding="utf-8", errors="replace")
        # el nom d'usuari surt al principi del registre: el busquem abans de saltar al final
        for _ in range(500):
            m = USUARI.search(self.f.readline())
            if m:
                self.c.usuari = m.group(1)
                break
        if final:
            self.f.seek(0, os.SEEK_END)
        else:
            self.f.seek(0)
        self.pos = self.f.tell()

    def llegir(self):
        if not self.cami:
            self.cami = buscar_registre()
            if self.cami:
                self.obrir(final=True)
            return
        try:
            mida = os.path.getsize(self.cami)
        except OSError:
            return
        if mida < self.pos:  # el joc s'ha reiniciat i ha començat un registre nou
            self.obrir(final=False)
        ara = time.time()
        while True:
            text = self.f.readline()
            if not text.endswith("\n"):  # línia a mig escriure: la llegim la propera vegada
                self.f.seek(self.pos)
                break
            self.c.linia(text, ara)
            self.c_shop.linia(text, ara)
            self.pos = self.f.tell()

    def pinta(self):
        r = self.c.resum(time.time())
        self.hora.config(text=t("per_hora", d=format_diners(r["hora"])))
        self.files["minut"].config(text=format_diners(r["minut"]))
        self.files["peix"].config(text=format_diners(r["peix"]))
        self.files["total"].config(text=t("vendes", d=format_diners(self.c.total), n=self.c.vendes))
        self.files["peixos"].config(text=f"{self.c.pescats} / {self.c.venuts}")
        u = self.c.ultima
        self.files["ultima"].config(text=t("venda", n=u[0], d=format_diners(u[1])) if u else "—")
        m = int(r["minuts"])
        self.files["temps"].config(text=f"{m // 60} h {m % 60:02d} min")
        if self.c.pausat_des is not None:
            self.estat.config(text=t("en_pausa"))
        elif not self.cami:
            self.estat.config(text=t("sense_log"))
        else:
            self.estat.config(text=t("llegint", inst=os.path.basename(os.path.dirname(os.path.dirname(self.cami))),
                                     usuari=self.c.usuari or t("usuari"))
                              + ("\n" + t("esperant_xat") if self.c.inici is None else ""))

        viu = self.fil is not None and self.fil.is_alive()
        k = nom_tecla(self.clicker.vk)
        if viu and self.parar.is_set():
            self.boto_pesca.config(text=t("aturant"), state="disabled", bg="#555")
        elif viu:
            self.boto_pesca.config(text=t("atura_pesca", k=k), state="normal", bg="#b62324",
                                   activebackground="#da3633")
        else:
            self.boto_pesca.config(text=t("activa_pesca", k=k), state="normal", bg="#238636",
                                   activebackground="#2ea043")
        self.estat_pesca.config(text=self.msg_pesca)

    def actualitza(self):
        self.llegir()
        self.pinta()
        self.w.after(1000, self.actualitza)


if __name__ == "__main__":
    App()
