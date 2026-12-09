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
import os
import re
import sys
import threading
import time
import tkinter as tk
import webbrowser

import pesca
from clicker import Pestanya

# el servidor posa icones (caràcters privats) abans del text i abans del $
PESCAT = re.compile(r"\[CHAT\].*?El jugador (\S+) ha pescado: (.+)")
VENUT = re.compile(r"\[CHAT\].*?Has vendido (\d+) pez/peces por\D*([\d.,]+)")
USUARI = re.compile(r"Setting user: (\S+)")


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

        arrel = tk.Tk()
        arrel.title("Minecraft Gadgets")
        # a l'exe, els fitxers afegits són a la carpeta temporal _MEIPASS
        icona = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "icona.ico")
        if os.path.exists(icona):
            arrel.iconbitmap(icona)
        arrel.attributes("-topmost", True)
        arrel.configure(bg="#1e1e1e", padx=14, pady=10)
        arrel.resizable(False, False)
        self.w = tk.Frame(arrel, bg="#1e1e1e")   # la pestanya Pesca
        clicker = Pestanya(arrel)
        pestanyes = tk.Frame(arrel, bg="#1e1e1e")
        pestanyes.grid(row=0, column=0, sticky="w", pady=(0, 10))
        botons_p = {}

        def mostra(nom):
            for n, (boto_p, marc) in botons_p.items():
                boto_p.config(bg="#333" if n == nom else "#1e1e1e", fg="#e8e8e8" if n == nom else "#8b8b8b")
                marc.grid(row=1, column=0, sticky="nsew") if n == nom else marc.grid_remove()
        for nom, marc in (("Pesca", self.w), ("Clicker", clicker.f)):
            botons_p[nom] = (tk.Button(pestanyes, text=nom, command=lambda n=nom: mostra(n), relief="flat",
                                       activebackground="#444", font=("Segoe UI", 10, "bold"), width=9), marc)
            botons_p[nom][0].pack(side="left", padx=(0, 4))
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
        self.boto_pesca.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.estat_pesca = tk.Label(self.w, anchor="w", bg="#1e1e1e", fg="#8b8b8b", font=("Segoe UI", 8))
        self.estat_pesca.grid(row=10, column=0, columnspan=2, sticky="w", pady=(4, 0))
        botons = tk.Frame(self.w, bg="#1e1e1e")
        botons.grid(row=8, column=0, sticky="w", pady=(6, 0))
        boto = {"relief": "flat", "bg": "#333", "fg": "#e8e8e8", "activebackground": "#444", "width": 9}
        self.boto_pausa = tk.Button(botons, text="⏸ Pausa", command=self.pausa, **boto)
        self.boto_pausa.pack(side="left", padx=(0, 6))
        tk.Button(botons, text="Reinicia", command=self.reinicia, **boto).pack(side="left")
        signa = tk.Label(self.w, text="Developed by Vlarac", cursor="hand2",
                         bg="#1e1e1e", fg="#6e7681", font=("Segoe UI", 8, "underline"))
        signa.grid(row=8, column=1, sticky="e", pady=(6, 0))
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))

        self.obrir(final=True)
        self.actualitza()
        self.w.mainloop()

    def reinicia(self):
        self.c.reinicia()
        self.boto_pausa.config(text="⏸ Pausa")
        self.pinta()

    def pausa(self):
        pausat = self.c.pausa(time.time())
        self.boto_pausa.config(text="▶ Continua" if pausat else "⏸ Pausa")
        self.pinta()

    def pesca(self):
        """Activa o atura la pesca automàtica (en un fil, perquè la finestra no es bloquegi)."""
        if self.fil and self.fil.is_alive():
            self.parar.set()             # el fil recull la canya i s'acaba sol
        else:
            self.parar = threading.Event()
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
            self.avis(f"Error a la pesca: {e}")

    def avis(self, text):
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
