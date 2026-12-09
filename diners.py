"""Minecraft Gadgets: pestanyes Pesca (tauler de diners + pesca automàtica) i Clicker (clicker.py).

El botó «Activa la pesca» engega la pesca automàtica de pesca.py (en segon pla)
i el mateix botó l'atura.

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
from clicker import BOTO, CAMP, CONFIG, Pestanya, escriu_config, llegeix_config

# el servidor posa icones (caràcters privats) abans del text i abans del $
PESCAT = re.compile(r"\[CHAT\].*?El jugador (\S+) ha pescado: (.+)")
VENUT = re.compile(r"\[CHAT\].*?Has vendido (\d+) pez/peces por\D*([\d.,]+)")
USUARI = re.compile(r"Setting user: (\S+)")

# rangs de temps de l'anti-AFK que es poden canviar a «⚙ Ajustos» (desats entre sessions)
RANGS = [("CAMERA", "Cercle de càmera", "s", 1), ("PAS", "Pas A/D", "min", 60), ("VENDA", "Venda (/pesca sellall)", "min", 60)]


DEFECTE = {nom: getattr(pesca, nom) for nom, *_ in RANGS}
ESPERA = pesca.INACTIU               # s sense tocar res abans de la càmera i el pas, si s'espera


def carrega_config():
    """Aplica a pesca.py els rangs desats (si n'hi ha i són bons)."""
    try:
        with open(CONFIG, encoding="utf-8") as f:
            desat = json.load(f)
        for nom, *_ in RANGS:
            a, b = (float(x) for x in desat[nom])
            if 1 <= a <= b:
                setattr(pesca, nom, (a, b))
        pesca.ACTIU.update({k: bool(v) for k, v in desat.get("ACTIU", {}).items() if k in pesca.ACTIU})
        pesca.INACTIU = ESPERA if desat.get("ESPERA", True) else 0
        pesca.PROTEGIR = bool(desat.get("PROTEGIR", False))
    except (OSError, ValueError, KeyError, TypeError):
        pass                       # sense fitxer o fitxer espatllat: valors per defecte


def desa_config():
    escriu_config({**llegeix_config(), **{nom: list(getattr(pesca, nom)) for nom, *_ in RANGS},
                   "ACTIU": pesca.ACTIU, "ESPERA": pesca.INACTIU > 0,
                   "PROTEGIR": pesca.PROTEGIR})


def diners(text):
    """'2.339,7.' -> 2339.7 (punt de milers, coma decimal, punt final de frase)."""
    return float(text.rstrip(".").replace(".", "").replace(",", "."))


def format_diners(x):
    """2339.7 -> '$2.339,70', com al joc."""
    return "$" + f"{x:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def buscar_registre():
    """El latest.log escrit més recentment (CurseForge o el launcher oficial)."""
    casa = os.path.expanduser("~")
    candidats = glob.glob(os.path.join(casa, "curseforge", "minecraft", "Instances", "*", "logs", "latest.log"))
    candidats.append(os.path.join(os.environ.get("APPDATA", ""), ".minecraft", "logs", "latest.log"))
    candidats = [c for c in candidats if os.path.isfile(c)]
    return max(candidats, key=os.path.getmtime) if candidats else None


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


class App:
    def __init__(self):
        self.c = Comptador()
        self.cami = buscar_registre()
        self.f = None
        self.pos = 0
        self.fil = None                  # fil de la pesca automàtica
        self.parar = threading.Event()
        self.msg_pesca = "Pesca automàtica aturada."

        registre.obre(actualitza.VERSION)
        actualitza.neteja()              # l'exe antic d'una actualització
        carrega_config()                 # abans de fer els ajustos, que mostren els valors desats
        arrel = tk.Tk()
        arrel.title("Minecraft Gadgets")
        arrel.report_callback_exception = lambda *e: registre.log.error("ERROR a la finestra", exc_info=e)
        # a l'exe, els fitxers afegits són a la carpeta temporal _MEIPASS
        icona = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icona.ico")
        if os.path.exists(icona):
            arrel.iconbitmap(icona)
        arrel.attributes("-topmost", True)
        arrel.configure(bg="#1e1e1e", padx=14, pady=10)
        arrel.resizable(False, False)
        self.w = tk.Frame(arrel, bg="#1e1e1e")   # la pestanya Pesca
        clicker = Pestanya(arrel)
        self.clicker = clicker.c         # l'«escala GUI» és la mateixa per a la canya
        self.ajustos = self.fer_ajustos(arrel)
        self.ajustos.grid(row=1, column=0, sticky="nsew")   # a la casella de Pesca, a sota
        pestanyes = tk.Frame(arrel, bg="#1e1e1e")
        pestanyes.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.botons_registre(arrel, pestanyes)
        botons_p = {}

        def mostra(nom):
            for n, (boto_p, marc) in botons_p.items():
                boto_p.config(bg="#333" if n == nom else "#1e1e1e", fg="#e8e8e8" if n == nom else "#8b8b8b")
                if n == nom:
                    marc.tkraise()  # totes dues a la mateixa casella: la finestra no canvia de mida

        for nom, marc in (("Pesca", self.w), ("Clicker", clicker.f)):
            botons_p[nom] = (tk.Button(pestanyes, text=nom, command=lambda n=nom: mostra(n), relief="flat",
                                       activebackground="#444", font=("Segoe UI", 10, "bold"), width=9,
                                       bd=0, highlightthickness=0, takefocus=0), marc)
            botons_p[nom][0].pack(side="left", padx=(0, 4))
            marc.grid(row=1, column=0, sticky="nsew")
        self.w.columnconfigure(1, weight=1)
        mostra("Pesca")
        estil = {"bg": "#1e1e1e", "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
        gran = {"bg": "#1e1e1e", "fg": "#7ee787", "font": ("Segoe UI", 18, "bold")}

        self.hora = tk.Label(self.w, **gran)
        self.hora.grid(row=0, column=0, columnspan=2, sticky="w")
        self.files = {}
        for i, (clau, nom) in enumerate([
            ("minut", "Diners/minut"), ("peix", "Diners/peix"), ("total", "Total venut"),
            ("peixos", "Peixos pescats / venuts"), ("ultima", "Última venda"), ("temps", "Temps"),
        ], start=1):
            tk.Label(self.w, text=nom, anchor="w", **estil).grid(row=i, column=0, sticky="w", padx=(0, 16))
            self.files[clau] = tk.Label(self.w, anchor="e", **estil)
            self.files[clau].grid(row=i, column=1, sticky="e")
        self.estat = tk.Label(self.w, anchor="w", bg="#1e1e1e", fg="#8b8b8b", font=("Segoe UI", 8))
        self.estat.grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.boto_pesca = tk.Button(self.w, command=self.pesca, relief="flat", fg="#ffffff",
                                    font=("Segoe UI", 11, "bold"), pady=4)
        protegir = tk.BooleanVar(value=pesca.PROTEGIR)

        def canvia_protegir():
            pesca.PROTEGIR = protegir.get()   # el fil de la pesca ho mira abans de cada llançament
            desa_config()
        tk.Checkbutton(self.w, text="🛡 Parar abans que la canya es trenqui", variable=protegir,
                       command=canvia_protegir, bg="#1e1e1e", fg="#e8e8e8", selectcolor="#333",
                       activebackground="#1e1e1e", activeforeground="#e8e8e8", font=("Segoe UI", 10),
                       cursor="hand2", bd=0, highlightthickness=0).grid(row=9, column=0, columnspan=2,
                                                                        sticky="w", pady=(8, 0))
        self.boto_pesca.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.estat_pesca = tk.Label(self.w, anchor="w", justify="left", wraplength=330, bg="#1e1e1e",
                                    fg="#8b8b8b", font=("Segoe UI", 8))
        self.estat_pesca.grid(row=11, column=0, columnspan=2, sticky="w", pady=(4, 0))
        botons = tk.Frame(self.w, bg="#1e1e1e")
        botons.grid(row=8, column=0, sticky="w", pady=(6, 0))
        boto = {"relief": "flat", "bg": "#333", "fg": "#e8e8e8", "activebackground": "#444", "width": 9}
        self.boto_pausa = tk.Button(botons, text="⏸ Pausa", command=self.pausa, **boto)
        self.boto_pausa.pack(side="left", padx=(0, 6))
        tk.Button(botons, text="Reinicia", command=self.reinicia, **boto).pack(side="left", padx=(0, 6))
        tk.Button(botons, text="⚙", command=self.ajustos.tkraise, relief="flat", bg="#333", fg="#e8e8e8",
                  activebackground="#444", width=3).pack(side="left")
        signa = tk.Label(self.w, text="Developed by Vlarac", cursor="hand2",
                         bg="#1e1e1e", fg="#6e7681", font=("Segoe UI", 8, "underline"))
        signa.grid(row=8, column=1, sticky="e", pady=(6, 0))
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))

        self.obrir(final=True)
        self.actualitza()
        self.w.mainloop()

    def botons_registre(self, arrel, pare):
        """Copiar o desar el registre amb un clic, per poder-lo passar quan alguna cosa falla."""
        def estat():
            c = self.clicker
            registre.log.info("Estat ara: %s · %s · %s · %s", "clicant" if c.clicant else "aturat",
                              c.error or "sense avís", self.msg_pesca, c.ajustos())

        def fet(boto, text, abans):
            boto.config(text=text)
            boto.after(2000, lambda: boto.config(text=abans))

        def copia():
            estat()
            arrel.clipboard_clear()
            arrel.clipboard_append(registre.text(300))
            arrel.update()
            fet(b_copia, "✔ Copiat", "📋 Copiar registre")

        def desa():
            estat()
            desti = os.path.join(os.path.expanduser("~"), "Desktop", "MinecraftGadgets-registre.txt")
            try:
                with open(desti, "w", encoding="utf-8") as f:
                    f.write(registre.text(100_000))
                fet(b_desa, "✔ A l'escriptori", "💾 Desar")
            except OSError:
                fet(b_desa, "✘ No s'ha pogut", "💾 Desar")

        estil = {**BOTO, "font": ("Segoe UI", 9), "bd": 0, "takefocus": 0}
        b_desa = tk.Button(pare, text="💾 Desar", command=desa, **estil)
        b_desa.pack(side="right")
        b_copia = tk.Button(pare, text="📋 Copiar registre", command=copia, **estil)
        b_copia.pack(side="right", padx=(0, 4))

    def reinicia(self):
        self.c.reinicia()
        self.boto_pausa.config(text="⏸ Pausa")
        self.pinta()

    def pausa(self):
        pausat = self.c.pausa(time.time())
        self.boto_pausa.config(text="▶ Continua" if pausat else "⏸ Pausa")
        self.pinta()

    def fer_ajustos(self, pare):
        """Ajustos de Pesca (botó ⚙): quines accions anti-AFK es fan i cada quant (a l'atzar dins del rang)."""
        fons = "#1e1e1e"
        w = tk.Frame(pare, bg=fons)
        text = {"bg": fons, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
        tk.Label(w, text="⚙ Ajustos de la pesca", font=("Segoe UI", 13, "bold"), bg=fons,
                 fg="#7ee787").grid(row=0, column=0, columnspan=5, sticky="w", pady=(0, 8))
        camps = {}
        caixa = {"bg": fons, "fg": "#e8e8e8", "selectcolor": "#333", "activebackground": fons,
                 "activeforeground": "#e8e8e8", "font": ("Segoe UI", 11), "anchor": "w", "cursor": "hand2"}
        actius = {}
        for i, (nom, etiqueta, unitat, factor) in enumerate(RANGS, start=1):
            actius[nom] = tk.BooleanVar(value=pesca.ACTIU[nom])
            tk.Checkbutton(w, text=etiqueta, variable=actius[nom], **caixa).grid(
                row=i, column=0, sticky="w", padx=(0, 16), pady=3)
            parell = []
            for j, valor in enumerate(getattr(pesca, nom)):
                e = tk.Entry(w, **CAMP)
                e.insert(0, f"{valor / factor:g}")
                e.grid(row=i, column=1 + 2 * j, pady=3)
                parell.append(e)
            tk.Label(w, text="a", **text).grid(row=i, column=2, padx=4)
            tk.Label(w, text=unitat, **text).grid(row=i, column=4, sticky="w", padx=(6, 0))
            camps[nom] = (parell, factor)
        espera = tk.BooleanVar(value=pesca.INACTIU > 0)
        tk.Checkbutton(w, text=f"Càmera i pas: esperar {ESPERA} s sense que toquis\nel ratolí ni el teclat",
                       variable=espera, justify="left", **caixa).grid(row=4, column=0, columnspan=5, sticky="w",
                                                                       pady=(8, 0))
        avis = tk.Label(w, text="Cada vegada tria un temps a l'atzar dins del rang. Sense esperar,\n"
                                "la càmera i el pas es fan encara que estiguis fent servir el ratolí.",
                        anchor="w", justify="left", bg=fons, fg="#8b8b8b", font=("Segoe UI", 8))
        avis.grid(row=5, column=0, columnspan=5, sticky="w", pady=(6, 0))

        def desa():
            nous = {}
            for nom, (parell, factor) in camps.items():
                try:
                    a, b = (float(e.get().replace(",", ".")) * factor for e in parell)
                except ValueError:
                    avis.config(text="Hi ha algun valor que no és un número.", fg="#f85149")
                    return
                if not 1 <= a <= b:
                    avis.config(text="El mínim ha de ser més petit que el màxim (i més d'1 s).", fg="#f85149")
                    return
                nous[nom] = (a, b)
            for nom, rang in nous.items():
                setattr(pesca, nom, rang)   # pesca.py els llegeix cada vegada que programa la propera
            pesca.ACTIU.update({nom: v.get() for nom, v in actius.items()})
            pesca.INACTIU = ESPERA if espera.get() else 0
            desa_config()
            avis.config(text="Desat.", fg="#7ee787")
            self.w.tkraise()

        def defecte():
            for nom, (parell, factor) in camps.items():
                for e, valor in zip(parell, DEFECTE[nom]):
                    e.delete(0, "end")
                    e.insert(0, f"{valor / factor:g}")
            for v in actius.values():
                v.set(True)
            espera.set(True)
        # actualització de l'exe des de GitHub (els fils només deixen el resultat a «res»: Tk va al fil principal)
        tk.Frame(w, bg="#333", height=1).grid(row=6, column=0, columnspan=5, sticky="ew", pady=(12, 8))
        tk.Label(w, text=f"Versió {actualitza.VERSION}", **text).grid(row=7, column=0, sticky="w")
        boto_act = tk.Button(w, text="Cerca actualitzacions", **BOTO)
        boto_act.grid(row=7, column=1, columnspan=4, sticky="e")
        estat_act = tk.Label(w, text="", anchor="w", justify="left", wraplength=330, bg=fons, fg="#8b8b8b",
                             font=("Segoe UI", 8))
        estat_act.grid(row=8, column=0, columnspan=5, sticky="w", pady=(4, 0))
        res = []

        def fil(feina, *args):
            try:
                res.append(("ok", feina(*args)))
            except Exception as e:
                res.append(("error", str(e) if isinstance(e, ValueError) else "No hi ha connexió amb GitHub."))

        def espera(quan_acaba):
            if not res:
                w.after(200, lambda: espera(quan_acaba))
                return
            quan_acaba(*res.pop())

        def cerca():
            boto_act.config(state="disabled")
            estat_act.config(text="Cercant…", fg="#8b8b8b")
            threading.Thread(target=fil, args=(actualitza.versio_nova,), daemon=True).start()
            espera(trobada)

        def trobada(tipus, nova):
            boto_act.config(state="normal")
            if tipus == "error":
                estat_act.config(text=nova, fg="#f85149")
            elif nova is None:
                estat_act.config(text=f"Ja tens l'última versió (v{actualitza.VERSION}).", fg="#7ee787")
            elif messagebox.askyesno("Actualització", f"Hi ha la v{nova[0]} (tens la v{actualitza.VERSION}). "
                                     "La poso ara? Els teus ajustos no es toquen.", parent=w):
                boto_act.config(state="disabled")
                estat_act.config(text=f"Baixant la v{nova[0]}…", fg="#8b8b8b")
                threading.Thread(target=fil, args=(actualitza.instala, nova[1], nova[2]), daemon=True).start()
                espera(instal_lada)
            else:
                estat_act.config(text=f"Hi ha la v{nova[0]} disponible.", fg="#8b8b8b")

        def instal_lada(tipus, _):
            if tipus == "ok":
                w.winfo_toplevel().destroy()      # l'exe nou ja s'ha engegat
            else:
                boto_act.config(state="normal")
                estat_act.config(text=_, fg="#f85149")
        boto_act.config(command=cerca)
        baix = tk.Frame(w, bg=fons)
        baix.grid(row=9, column=0, columnspan=5, sticky="ew", pady=(10, 0))
        tk.Button(baix, text="← Enrere", command=lambda: self.w.tkraise(), width=9, **BOTO).pack(side="left", padx=(0, 6))
        tk.Button(baix, text="Per defecte", command=defecte, width=11, **BOTO).pack(side="left")
        tk.Button(baix, text="Desa", command=desa, relief="flat", bg="#238636", activebackground="#2ea043",
                  fg="#ffffff", font=("Segoe UI", 10, "bold"), width=9, cursor="hand2").pack(side="right")
        return w

    def pesca(self):
        """Activa o atura la pesca automàtica (en un fil, perquè la finestra no es bloquegi)."""
        if self.fil and self.fil.is_alive():
            registre.log.info("Pesca: atura (botó)")
            self.parar.set()             # el fil recull la canya i s'acaba sol
        else:
            self.parar = threading.Event()
            pesca.ESCALA = self.clicker.escala
            registre.log.info("Pesca: activa (botó) · protegir canya %s", pesca.PROTEGIR)
            self.fil = threading.Thread(target=self.fil_pesca, daemon=True)
            self.fil.start()
        self.pinta()

    def fil_pesca(self):
        try:
            hwnd, _ = pesca.finestra_minecraft()
            pesca.pescar(hwnd, self.parar, self.avis)
        except SystemExit as e:          # pesca.py s'atura amb un missatge (no troba el joc, el suro...)
            self.avis(str(e))
        except Exception as e:
            registre.log.exception("ERROR a la pesca")
            self.avis(f"Error a la pesca: {e}")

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
            self.pos = self.f.tell()

    def pinta(self):
        r = self.c.resum(time.time())
        self.hora.config(text=f"{format_diners(r['hora'])} / hora")
        self.files["minut"].config(text=format_diners(r["minut"]))
        self.files["peix"].config(text=format_diners(r["peix"]))
        self.files["total"].config(text=f"{format_diners(self.c.total)} ({self.c.vendes} vendes)")
        self.files["peixos"].config(text=f"{self.c.pescats} / {self.c.venuts}")
        u = self.c.ultima
        self.files["ultima"].config(text=f"{u[0]} peixos per {format_diners(u[1])}" if u else "—")
        m = int(r["minuts"])
        self.files["temps"].config(text=f"{m // 60} h {m % 60:02d} min")
        if self.c.pausat_des is not None:
            self.estat.config(text="En pausa: no compta peixos, vendes ni temps.")
        elif not self.cami:
            self.estat.config(text="No trobo el registre del joc (latest.log). És obert?")
        else:
            self.estat.config(text=f"Llegint: {os.path.basename(os.path.dirname(os.path.dirname(self.cami)))}"
                                   f" · {self.c.usuari or 'usuari ?'}")

        viu = self.fil is not None and self.fil.is_alive()
        if viu and self.parar.is_set():
            self.boto_pesca.config(text="Aturant…", state="disabled", bg="#555")
        elif viu:
            self.boto_pesca.config(text="⏹ Atura la pesca", state="normal", bg="#b62324",
                                   activebackground="#da3633")
        else:
            self.boto_pesca.config(text="▶ Activa la pesca", state="normal", bg="#238636",
                                   activebackground="#2ea043")
        self.estat_pesca.config(text=self.msg_pesca)

    def actualitza(self):
        self.llegir()
        self.pinta()
        self.w.after(1000, self.actualitza)


if __name__ == "__main__":
    App()
