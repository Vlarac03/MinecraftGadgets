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
from clicker import (BOTO, BOTO_BG, BOTO_HOVER, CAMP, CONFIG, FONS, SIGNA_FG, TARGETA, TEXT_FG, TEXT_SUAU,
                     VERD, VERD_HOVER, VERD_TEXT, VERMELL, VERMELL_HOVER, VERMELL_TEXT, VORA, EscalaUI, Opcions,
                     Pestanya, escriu_config, format_compte, format_temps, llegeix_config, nom_tecla, xips_proteccio)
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
COMPACTE = False                     # només estadístiques a Pesca i Clicker


def carrega_config():
    """Aplica a pesca.py els ajustos desats (si n'hi ha i són bons)."""
    global DAVANT, COMPACTE
    desat = llegeix_config()
    if not desat:
        return
    try:
        DAVANT = bool(desat.get("DAVANT", True))
        COMPACTE = bool(desat.get("COMPACTE", False))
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
                   "MENJAR": pesca.MENJAR, "MENJAR_CASELLA": pesca.MENJAR_CASELLA, "ESCALA": pesca.ESCALA,
                   "DAVANT": DAVANT, "COMPACTE": COMPACTE})


def diners(text):
    """'2.339,7.' -> 2339.7 (punt de milers, coma decimal, punt final de frase)."""
    return float(text.rstrip(".").replace(".", "").replace(",", "."))


def format_diners(x):
    """2339.7 -> '$2.339,70', com al joc."""
    return "$" + f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


buscar_registre = pesca.buscar_registre


class _ComptadorBase:
    """Gestió comuna de temps, pausa i càlcul de minuts per als comptadors de guanys."""

    def _reinicia_temps(self):
        self.inici = None
        self.pausat_des = None
        self.temps_pausat = 0.0

    def pausa(self, ara):
        """Pausa o continua; torna True si ara queda en pausa."""
        if self.pausat_des is None:
            self.pausat_des = ara
            return True
        if self.inici is not None:
            self.temps_pausat += ara - max(self.pausat_des, self.inici)
        self.pausat_des = None
        return False

    def _minuts(self, ara):
        if self.inici is None:
            return 0
        ara = ara if self.pausat_des is None else max(self.pausat_des, self.inici)
        return (ara - self.inici - self.temps_pausat) / 60


class Comptador(_ComptadorBase):
    def __init__(self):
        self.usuari = None
        self.reinicia()

    def reinicia(self):
        self._reinicia_temps()
        self.pescats = self.venuts = self.vendes = 0
        self.total = 0.0
        self.ultima = None         # (quants peixos, diners) de l'última venda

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
        minuts = self._minuts(ara)
        per_min = self.total / minuts if minuts >= 1 else 0
        return {
            "hora": per_min * 60,
            "minut": per_min,
            "peix": self.total / self.venuts if self.venuts else 0,
            "minuts": minuts,
        }


class ComptadorShop(_ComptadorBase):
    """Comptador de vendes de /shop (mineria): agrupa les línies seguides d'una mateixa venda."""

    def __init__(self):
        self.reinicia()

    def reinicia(self):
        self._reinicia_temps()
        self.vendes = 0
        self.total = 0.0
        self.ultima = 0.0
        self._ultim_t = None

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
        minuts = self._minuts(ara)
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
        arrel.resizable(True, True)
        arrel.columnconfigure(0, weight=1)
        arrel.rowconfigure(1, weight=1)

        self.ui = EscalaUI(arrel)
        self.ui.aplica_estils()
        self.compacte = COMPACTE
        self.pestanya_actual = "pesca"
        self._aj_actual = "general"
        self._tancat = False
        self._bases = {}
        self._mides = {}
        self._ajustant = False
        self._resize_job = None
        self._ultim_avis_c = ""
        self._wrap_labels = []
        arrel.protocol("WM_DELETE_WINDOW", self.tanca)

        self.w = tk.Frame(arrel, bg=FONS)   # la pestanya Pesca
        self.ajustos = tk.Frame(arrel, bg=FONS)
        self.ajustos.columnconfigure(0, weight=1)
        self.ajustos.rowconfigure(1, weight=1)
        seccions = tk.Frame(self.ajustos, bg=FONS)
        seccions.grid(row=1, column=0, sticky="nsew")
        seccions.columnconfigure(0, weight=1)
        seccions.rowconfigure(0, weight=1)
        clicker = Pestanya(arrel, seccions, shop_stats=self.c_shop, fmt_diners=format_diners,
                           ui=self.ui, on_mode_change=lambda: self._aplica_vista(restaurar_mida=True))
        self.pestanya_clicker = clicker
        self.clicker = clicker.c
        self.clicker.ocupat = lambda: self.fil is not None and self.fil.is_alive()
        self.pinta_avis = {}
        self.opt_protegir = None
        # el que val per a la pesca i el clicker alhora va a General i Anti-AFK; Clicker només té el seu
        aj = {"general": self.ajustos_generals(seccions), "antiafk": self.ajustos_antiafk(seccions),
              "clicker": clicker.aj, "avisos": self.ajustos_avisos(seccions)}

        def mostra_aj(nom):
            self._aj_actual = nom
            for n, marc in aj.items():
                if n == nom:
                    marc.grid(row=0, column=0, sticky="nsew")
                else:
                    marc.grid_remove()
            if self._bases:
                self._aplica_vista(restaurar_mida=False, nomes_creixer=True)

        Opcions(self.ajustos, [(nom, t(nom)) for nom in aj], "general",
                mostra_aj).grid(row=0, column=0, sticky="w", pady=(0, 10))
        mostra_aj("general")

        self.pestanyes = pestanyes = tk.Frame(arrel, bg=FONS)
        pestanyes.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.botons_p = botons_p = {}
        self.boto_compacte = tk.Button(
            pestanyes, text="▼" if self.compacte else "▲", command=self.canvia_compacte,
            relief="flat", bg=FONS, fg=TEXT_SUAU, activebackground=BOTO_HOVER, activeforeground=TEXT_FG,
            font=self.ui.font("pestanya"), padx=8, bd=0, highlightthickness=0, takefocus=0, cursor="hand2")
        self.boto_compacte.pack(side="right")
        self.boto_compacte.bind("<Enter>", lambda _: self.boto_compacte.config(bg=BOTO_BG, fg=TEXT_FG))
        self.boto_compacte.bind("<Leave>", lambda _: self.boto_compacte.config(bg=FONS, fg=TEXT_SUAU))

        def pinta_tab(n):
            actiu = n == self.pestanya_actual
            botons_p[n][0].config(bg=BOTO_BG if actiu else FONS, fg=TEXT_FG if actiu else TEXT_SUAU)

        def mostra(nom):
            if self._bases and self.arrel.winfo_width() > 100 and self.arrel.winfo_height() > 60:
                self._mides[self._mode_mida()] = (self.arrel.winfo_width(), self.arrel.winfo_height())
            self.pestanya_actual = nom
            for n, (_boto_p, marc) in botons_p.items():
                pinta_tab(n)
                if n == nom:
                    marc.grid(row=1, column=0, sticky="nsew")
                else:
                    marc.grid_remove()
            if nom != "ajustos":     # a ⚙ la tecla segueix fent el de la pestanya d'abans
                self.clicker.objectiu = nom
                self.boto_compacte.pack(side="right")
            else:
                self.boto_compacte.pack_forget()
            self._aplica_vista(restaurar_mida=True)

        for nom, marc in (("pesca", self.w), ("clicker", clicker.f), ("ajustos", self.ajustos)):
            bp = tk.Button(pestanyes, text=t(nom), command=lambda n=nom: mostra(n), relief="flat",
                           activebackground=BOTO_HOVER, activeforeground=TEXT_FG, font=self.ui.font("pestanya"),
                           padx=10, bd=0, highlightthickness=0, takefocus=0, cursor="hand2")
            bp.bind("<Enter>", lambda _e, n=nom: n != self.pestanya_actual and botons_p[n][0].config(bg=TARGETA, fg=TEXT_FG))
            bp.bind("<Leave>", lambda _e, n=nom: pinta_tab(n))
            bp.pack(side="left", padx=(0, 4))
            botons_p[nom] = (bp, marc)

        self.w.columnconfigure(0, weight=1)
        estil_t = {"bg": TARGETA, "fg": TEXT_FG, "font": self.ui.font("text")}
        gran_t = {"bg": TARGETA, "fg": VERD_TEXT, "font": self.ui.font("titol")}

        self.marc_stats_pesca = sp = tk.Frame(self.w, bg=TARGETA, highlightbackground=VORA, highlightthickness=1,
                                              padx=10, pady=8)
        sp.columnconfigure(1, weight=1)
        sp.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.hora = tk.Label(sp, **gran_t)
        self.hora.grid(row=0, column=0, sticky="w", pady=(0, 2))
        marc_estat = tk.Frame(sp, bg=TARGETA)
        marc_estat.grid(row=0, column=1, sticky="e", pady=(0, 2))
        self.xips_pesca = tk.Label(marc_estat, text="", bg=TARGETA, fg=TEXT_SUAU, font=self.ui.font("petit"))
        self.xips_pesca.pack(side="left", padx=(0, 6))
        self.punt_pesca = tk.Label(marc_estat, text="○", bg=TARGETA, fg=TEXT_SUAU, font=self.ui.font("subtitol"))
        self.punt_pesca.pack(side="left")
        self.files = {}
        self._etiquetes_pesca = []
        for i, clau in enumerate(("minut", "peix", "total", "peixos", "ultima", "temps", "propera_venda"), start=1):
            etq = tk.Label(sp, text=t(clau), anchor="w", **estil_t)
            etq.grid(row=i, column=0, sticky="w", padx=(0, 16), pady=1)
            self._etiquetes_pesca.append(etq)
            self.files[clau] = tk.Label(sp, anchor="e", **estil_t)
            self.files[clau].grid(row=i, column=1, sticky="e", pady=1)
        self.avis_compacte = tk.Label(self.w, anchor="w", justify="left", wraplength=200,
                                      bg=FONS, fg=VERMELL_TEXT, font=self.ui.font("petit"))
        self.marc_controls_pesca = mc = tk.Frame(self.w, bg=FONS)
        mc.columnconfigure(1, weight=1)
        mc.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.estat = tk.Label(mc, anchor="w", justify="left", wraplength=330, bg=FONS, fg=TEXT_SUAU,
                              font=self.ui.font("petit"))
        self.estat.grid(row=0, column=0, columnspan=2, sticky="w", pady=(8, 0))
        botons = tk.Frame(mc, bg=FONS)
        botons.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.boto_pausa = tk.Button(botons, text=t("pausa"), command=self.pausa, padx=8, **BOTO)
        self.boto_pausa.pack(side="left", padx=(0, 6))
        tk.Button(botons, text=t("reinicia"), command=self.reinicia, padx=8, **BOTO).pack(side="left")
        signa = tk.Label(mc, text="Developed by Vlarac", cursor="hand2",
                         bg=FONS, fg=SIGNA_FG, font=self.ui.font("signa"))
        signa.grid(row=1, column=1, sticky="e", pady=(6, 0))
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))
        self.boto_pesca = tk.Button(mc, command=self.pesca, relief="flat", fg="#ffffff",
                                    font=self.ui.font("boto_gran"), pady=4, cursor="hand2")
        self.boto_pesca.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.estat_pesca = tk.Label(mc, anchor="w", justify="left", wraplength=330, bg=FONS,
                                    fg=TEXT_SUAU, font=self.ui.font("petit"))
        self.estat_pesca.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self._wrap_labels.extend([self.estat, self.estat_pesca, self.avis_compacte, clicker.avis, clicker.avis_compacte])

        self.obrir(final=True)
        self.llegir()
        self.pinta()
        mostra("pesca")
        arrel.bind("<Configure>", self._quan_redimensiona)
        self.w.after(1000, self.actualitza)
        self.tecla()
        self.w.mainloop()

    def tanca(self):
        self._tancat = True
        self.parar.set()
        self.clicker.atura("finestra tancada")
        self.clicker.deixa()
        if self.f:
            try:
                self.f.close()
            except OSError:
                pass
            self.f = None
        self.arrel.destroy()

    def _clau_vista(self):
        if self.pestanya_actual == "ajustos":
            return ("ajustos", self._aj_actual, False)
        if self.pestanya_actual == "clicker":
            return ("clicker", self.compacte, bool(self.clicker.mantingut))
        return ("pesca", self.compacte, False)

    def _mode_mida(self):
        if self.pestanya_actual == "ajustos":
            return ("ajustos", False)
        return (self.pestanya_actual, self.compacte)

    def canvia_compacte(self):
        if self.arrel.winfo_width() > 100 and self.arrel.winfo_height() > 60:
            self._mides[self._mode_mida()] = (self.arrel.winfo_width(), self.arrel.winfo_height())
        self.compacte = not self.compacte
        global COMPACTE
        COMPACTE = self.compacte
        desa_config()
        self._aplica_vista(restaurar_mida=True)

    def _mesura_base(self, clau):
        arrel = self.arrel
        self.ui.escala(1.0)
        arrel.configure(padx=14, pady=10)
        self.pestanyes.grid_configure(pady=(0, 10))
        self.marc_stats_pesca.configure(padx=10, pady=8)
        for etq in self._etiquetes_pesca:
            etq.grid_configure(padx=(0, 16))
        self.pestanya_clicker.ajusta_espai(10, 8, 16)
        self.botons_p["ajustos"][0].config(text=t("ajustos"))
        for b, _m in self.botons_p.values():
            b.config(padx=10)
        self.boto_compacte.config(padx=8)
        for lbl in self._wrap_labels:
            lbl.config(wraplength=330)
        arrel.geometry("")
        arrel.update_idletasks()
        self._bases[clau] = (arrel.winfo_reqwidth(), arrel.winfo_reqheight())

    def _aplica_vista(self, restaurar_mida=True, nomes_creixer=False):
        arrel = self.arrel
        self._ajustant = True
        if self.compacte:
            self.marc_controls_pesca.grid_remove()
        else:
            self._ultim_avis_c = ""
            self.avis_compacte.grid_remove()
            self.marc_controls_pesca.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.pestanya_clicker.posa_compacte(self.compacte)
        self.boto_compacte.config(text="▼" if self.compacte else "▲")
        if self.compacte and self.pestanya_actual == "clicker":
            arrel.minsize(180, 120)
        elif self.compacte and self.pestanya_actual == "pesca":
            arrel.minsize(225, 225)
        else:
            arrel.minsize(250, 210)
        clau = self._clau_vista()
        if clau not in self._bases:
            self._mesura_base(clau)
        base_w, base_h = self._bases[clau]
        mode = self._mode_mida()
        if nomes_creixer:
            w = max(arrel.winfo_width(), base_w)
            h = max(arrel.winfo_height(), base_h)
        elif restaurar_mida and mode in self._mides:
            w, h = self._mides[mode]
        else:
            w, h = base_w, base_h
        arrel.geometry(f"{w}x{h}")
        self._adapta_mida(w, h)
        if self._resize_job is not None:
            arrel.after_cancel(self._resize_job)
            self._resize_job = None
        arrel.after(60, lambda: setattr(self, "_ajustant", False))

    def _quan_redimensiona(self, ev):
        if ev.widget is not self.arrel or self._ajustant:
            return
        if ev.width > 100 and ev.height > 60:
            self._mides[self._mode_mida()] = (ev.width, ev.height)
        if self._resize_job is not None:
            self.arrel.after_cancel(self._resize_job)
        self._resize_job = self.arrel.after(30, lambda w=ev.width, h=ev.height: self._adapta_mida_event(w, h))

    def _adapta_mida_event(self, w, h):
        self._resize_job = None
        if not self._ajustant:
            self._adapta_mida(w, h)

    def _adapta_mida(self, w, h):
        base = self._bases.get(self._clau_vista())
        if not base or w <= 0 or h <= 0:
            return
        base_w, base_h = base
        factor = min(w / base_w, h / base_h)
        if factor < 1.0:
            factor *= 0.98
        self.ui.escala(factor)
        f_pad = min(max(factor, 0.45), 1.35)
        px = max(5, round(14 * f_pad))
        py = max(3, round(10 * f_pad))
        self.arrel.configure(padx=px, pady=py)
        self.pestanyes.grid_configure(pady=(0, max(2, round(10 * f_pad))))
        c_px = max(4, round(10 * f_pad))
        c_py = max(3, round(8 * f_pad))
        gap = max(6, round(16 * f_pad))
        self.marc_stats_pesca.configure(padx=c_px, pady=c_py)
        for etq in self._etiquetes_pesca:
            etq.grid_configure(padx=(0, gap))
        self.pestanya_clicker.ajusta_espai(c_px, c_py, gap)
        estreta = w < 270
        self.botons_p["ajustos"][0].config(text="⚙" if estreta else t("ajustos"))
        for b, _m in self.botons_p.values():
            b.config(padx=5 if estreta else 10)
        self.boto_compacte.config(padx=5 if estreta else 8)
        wrap = max(120, w - 2 * px - 8)
        for lbl in self._wrap_labels:
            lbl.config(wraplength=wrap)

    def tecla(self):
        """La tecla d'activació a la pestanya Pesca: el fil del clicker ho demana, aquí (fil de Tk) es fa."""
        if self._tancat:
            return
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
        text = {"bg": FONS, "fg": TEXT_FG, "font": self.ui.font("text")}
        camps = {}
        caixa = {"bg": FONS, "fg": TEXT_FG, "selectcolor": BOTO_BG, "activebackground": FONS,
                 "activeforeground": TEXT_FG, "font": self.ui.font("text"), "anchor": "w", "cursor": "hand2"}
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
        avis = tk.Label(w, text=t("atzar"), anchor="w", justify="left", bg=FONS, fg=TEXT_SUAU, font=self.ui.font("petit"))
        avis.grid(row=4, column=0, columnspan=5, sticky="w", pady=(6, 0))

        def desa():
            nous = {}
            for nom, (parell, factor) in camps.items():
                try:
                    a, b = (float(e.get().replace(",", ".")) * factor for e in parell)
                except ValueError:
                    avis.config(text=t("no_numero"), fg=VERMELL_TEXT)
                    return
                if not 1 <= a <= b:
                    avis.config(text=t("minim_maxim"), fg=VERMELL_TEXT)
                    return
                nous[nom] = (a, b)
            for nom, rang in nous.items():
                setattr(pesca, nom, rang)   # pesca.py els llegeix cada vegada que programa la propera
            pesca.ACTIU.update({nom: v.get() for nom, v in actius.items()})
            pesca.INACTIU = ESPERA if espera.get() else 0
            desa_config()
            avis.config(text=t("desat"), fg=VERD_TEXT)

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
        tk.Button(baix, text=t("desa"), command=desa, relief="flat", bg=VERD, activebackground=VERD_HOVER,
                  fg="#ffffff", font=self.ui.font("pestanya"), width=9, cursor="hand2").pack(side="right")
        return w

    def ajustos_avisos(self, pare):
        """Secció «Avisos» de ⚙ Ajustos: què fer quan passa cada cosa (pesca.AVISOS), cada botó per separat
        (verd = activat). La pesca i el clicker ho llegeixen en el moment: no cal reiniciar-los."""
        w = tk.Frame(pare, bg=FONS)
        w.columnconfigure(1, weight=1)

        def pinta(cosa, clau, b):
            on = pesca.AVISOS[cosa][clau]
            b.config(bg=VERD if on else BOTO_BG, fg="#ffffff" if on else "#b0b8c1",
                     activebackground=VERD_HOVER if on else BOTO_HOVER)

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
            tk.Label(w, text=t("avis_" + cosa), anchor="w", bg=FONS, fg=TEXT_FG, font=self.ui.font("text")).grid(
                row=r, column=0, sticky="w", padx=(0, 16), pady=2)
            marc = tk.Frame(w, bg=FONS)
            marc.grid(row=r, column=1, sticky="e", pady=2)
            for clau in botons:
                b = tk.Button(marc, text=t("boto_" + clau), padx=8, bd=0, **BOTO)
                b.config(command=lambda c=cosa, k=clau, b=b: canvia(c, k, b))
                b.pack(side="left", padx=(0, 2))
                self.pinta_avis[(cosa, clau)] = lambda c=cosa, k=clau, b=b: pinta(c, k, b)
                pinta(cosa, clau, b)
        nota = tk.Label(w, text=t("avisos_nota"), anchor="w", justify="left", wraplength=420, bg=FONS, fg=TEXT_SUAU,
                        font=self.ui.font("petit"))
        nota.grid(row=len(pesca.AVISOS), column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._wrap_labels.append(nota)
        return w

    def ajustos_generals(self, pare):
        """Secció «General» de ⚙ Ajustos: idioma, escala de la GUI, sempre al davant, registre i actualitzacions."""
        w = tk.Frame(pare, bg=FONS)
        w.columnconfigure(1, weight=1)
        text = {"bg": FONS, "fg": TEXT_FG, "font": self.ui.font("text")}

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
            self.tanca()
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

        tk.Frame(w, bg=VORA, height=1).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        self.botons_registre(fila(8, t("registre"), tk.Frame(w, bg=FONS)))

        # actualització de l'exe des de GitHub (els fils només deixen el resultat a «res»: Tk va al fil principal)
        tk.Frame(w, bg=VORA, height=1).grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        boto_act = fila(10, t("versio", v=actualitza.VERSION), tk.Button(w, text=t("cerca_act"), **BOTO))
        estat_act = tk.Label(w, text="", anchor="w", justify="left", wraplength=330, bg=FONS, fg=TEXT_SUAU,
                             font=self.ui.font("petit"))
        estat_act.grid(row=11, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self._wrap_labels.append(estat_act)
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
            estat_act.config(text=t("cercant"), fg=TEXT_SUAU)
            threading.Thread(target=fil, args=(actualitza.versio_nova,), daemon=True).start()
            espera(trobada)

        def trobada(tipus, nova):
            boto_act.config(state="normal")
            if tipus == "error":
                estat_act.config(text=nova, fg=VERMELL_TEXT)
            elif nova is None:
                estat_act.config(text=t("ultima_versio", v=actualitza.VERSION), fg=VERD_TEXT)
            elif messagebox.askyesno(t("actualitzacio"), t("la_poso", n=nova[0], v=actualitza.VERSION), parent=w):
                boto_act.config(state="disabled")
                estat_act.config(text=t("baixant", n=nova[0]), fg=TEXT_SUAU)
                threading.Thread(target=fil, args=(actualitza.instala, nova[1], nova[2]), daemon=True).start()
                espera(instal_lada)
            else:
                estat_act.config(text=t("disponible", n=nova[0]), fg=TEXT_SUAU)

        def instal_lada(tipus, _):
            if tipus == "ok":
                self.tanca()      # l'exe nou ja s'ha engegat
            else:
                boto_act.config(state="normal")
                estat_act.config(text=_, fg=VERMELL_TEXT)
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

    def _avis_urgent_pesca(self):
        msg = self.msg_pesca or ""
        if "\n⚠ " in msg:
            return "⚠ " + msg.split("\n⚠ ", 1)[1]
        prefix_peix = t("peix_n", n=0, ms=0).split("0")[0]
        if not msg or msg in (t("pesca_aturada_inici"), t("pescant"), t("pesca_aturada")) or msg.startswith(prefix_peix):
            return ""
        return msg

    def pinta(self):
        r = self.c.resum(time.time())
        self.hora.config(text=t("per_hora", d=format_diners(r["hora"])))
        self.files["minut"].config(text=format_diners(r["minut"]))
        self.files["peix"].config(text=format_diners(r["peix"]))
        self.files["total"].config(text=t("vendes", d=format_diners(self.c.total), n=self.c.vendes))
        self.files["peixos"].config(text=f"{self.c.pescats} / {self.c.venuts}")
        u = self.c.ultima
        self.files["ultima"].config(text=t("venda", n=u[0], d=format_diners(u[1])) if u else "—")
        self.files["temps"].config(text=format_temps(r["minuts"]))
        viu = self.fil is not None and self.fil.is_alive()
        self.files["propera_venda"].config(
            text=format_compte(pesca._venda["prox"] - time.time())
            if (viu and pesca.ACTIU["VENDA"] and pesca._venda["prox"] is not None) else "—"
        )
        if self.c.pausat_des is not None:
            self.estat.config(text=t("en_pausa"))
        elif not self.cami:
            self.estat.config(text=t("sense_log"))
        else:
            self.estat.config(text=t("llegint", inst=os.path.basename(os.path.dirname(os.path.dirname(self.cami))),
                                     usuari=self.c.usuari or t("usuari"))
                              + ("\n" + t("esperant_xat") if self.c.inici is None else ""))

        self.xips_pesca.config(text=xips_proteccio())
        self.punt_pesca.config(text="●" if viu else "○", fg=VERD_TEXT if viu else TEXT_SUAU)
        k = nom_tecla(self.clicker.vk)
        if viu and self.parar.is_set():
            self.boto_pesca.config(text=t("aturant"), state="disabled", bg="#555")
        elif viu:
            self.boto_pesca.config(text=t("atura_pesca", k=k), state="normal", bg=VERMELL,
                                   activebackground=VERMELL_HOVER)
        else:
            self.boto_pesca.config(text=t("activa_pesca", k=k), state="normal", bg=VERD,
                                   activebackground=VERD_HOVER)
        self.estat_pesca.config(text=self.msg_pesca)
        urgent = self._avis_urgent_pesca() if self.compacte else ""
        if urgent != self._ultim_avis_c:
            self._ultim_avis_c = urgent
            if urgent:
                self.avis_compacte.config(text="⚠ " + urgent if not urgent.startswith("⚠") else urgent)
                self.avis_compacte.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
            else:
                self.avis_compacte.grid_remove()

    def actualitza(self):
        if self._tancat:
            return
        self.llegir()
        self.pinta()
        self.w.after(1000, self.actualitza)


if __name__ == "__main__":
    App()
