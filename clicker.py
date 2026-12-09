"""Clicker: clica sol a la posició del cursor mentre (o des que) prems una tecla.

Funciona amb qualsevol finestra al davant (és un clic de veritat, com el del ratolí).
La tecla d'activació es vigila a tot Windows amb GetAsyncKeyState.

Prova sense finestra:  python clicker.py prova
"""
import collections
import ctypes
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

import pesca
from pesca import user32

# què clicar -> (baixa, puja) de mouse_event; "tecla" fa servir keybd_event
BOTONS = {"esquerre": (0x0002, 0x0004), "mig": (0x0020, 0x0040), "dret": (0x0008, 0x0010)}
# el mateix, com a missatges per a la finestra del joc: (WM_xBUTTONDOWN, WM_xBUTTONUP, MK_xBUTTON)
MISSATGES = {"esquerre": (0x0201, 0x0202, 0x01), "mig": (0x0207, 0x0208, 0x10), "dret": (0x0204, 0x0205, 0x02)}

AJUDA = """Com funciona el Clicker

• Posa el cursor on vulguis clicar i prem la tecla d'activació (per defecte 6). Funciona encara que la finestra activa sigui una altra, com el joc.
• Mode «mantenir»: clica mentre tens la tecla premuda.
• Mode «commutar»: prem un cop per engegar i un altre per aturar.
• «Aturar a»: s'atura sol després de N clics (0 = sense límit). El comptador torna a 0 cada vegada que engega.
• On clica: «a tot arreu» és un clic de veritat on hi ha el cursor, a qualsevol finestra. «Només al joc» clica dins de Minecraft encara que tinguis una altra finestra al davant, sense tocar el ratolí (cal F3 + P al joc i que la finestra no estigui minimitzada).
• Què clica: botó esquerre, del mig o dret del ratolí, o una tecla del teclat.
• Per canviar una tecla, prem el seu botó i després la tecla nova.
• STOP l'atura de seguida.

Alguns servidors no permeten els autoclickers: comprova'n les normes."""


def nom_tecla(vk):
    """0x36 -> '6', 0x70 -> 'F1'... (el nom que Windows dona a la tecla)."""
    scan = user32.MapVirtualKeyW(vk, 0)
    text = ctypes.create_unicode_buffer(32)
    if scan and user32.GetKeyNameTextW(scan << 16, text, 32):
        return text.value
    return f"0x{vk:02X}"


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
        self.error = ""
        self.vigila = True         # fals mentre es tria una tecla nova a la finestra
        self.clicant = False
        self.clics = 0
        self.recents = collections.deque()  # moments dels clics de l'últim segon
        threading.Thread(target=self.fil, daemon=True).start()

    def engega(self):
        self.error = ""
        if self.on == "joc":
            try:
                self.hwnd, _ = pesca.finestra_minecraft()
            except SystemExit as e:   # no troba el joc
                self.error = str(e)
                return
        self.clics = 0
        self.recents.clear()
        self.clicant = True

    def atura(self):
        self.clicant = False

    def per_segon(self):
        ara = time.perf_counter()
        while self.recents and ara - self.recents[0] > 1:
            self.recents.popleft()
        return len(self.recents)

    def clic(self, durada):
        if self.on == "joc":
            if self.boto == "tecla":
                scan = user32.MapVirtualKeyW(self.vk_clic, 0)
                user32.SendMessageW(self.hwnd, 0x0100, self.vk_clic, 1 | scan << 16)  # WM_KEYDOWN
                time.sleep(durada)
                user32.SendMessageW(self.hwnd, 0x0101, self.vk_clic, 0xC0000001 | scan << 16)  # WM_KEYUP
            else:
                baixa, puja, mk = MISSATGES[self.boto]
                user32.SendMessageW(self.hwnd, baixa, mk, 0)
                time.sleep(durada)
                user32.SendMessageW(self.hwnd, puja, 0, 0)
        elif self.boto == "tecla":
            scan = user32.MapVirtualKeyW(self.vk_clic, 0)
            user32.keybd_event(self.vk_clic, scan, 0, 0)
            time.sleep(durada)
            user32.keybd_event(self.vk_clic, scan, 0x0002, 0)  # KEYEVENTF_KEYUP
        else:
            baixa, puja = BOTONS[self.boto]
            user32.mouse_event(baixa, 0, 0, 0, 0)
            time.sleep(durada)
            user32.mouse_event(puja, 0, 0, 0, 0)

    def fil(self):
        ctypes.windll.winmm.timeBeginPeriod(1)  # sleep() precís de 1 ms (si no, uns 15 ms)
        abans = False
        proper = 0.0
        while True:
            prem = self.vigila and bool(user32.GetAsyncKeyState(self.vk) & 0x8000)
            if prem != abans:
                if self.mode == "commutar":
                    if prem:
                        self.atura() if self.clicant else self.engega()
                elif prem:
                    self.engega()
                else:
                    self.atura()
                abans = prem
                proper = time.perf_counter()
            ara = time.perf_counter()
            if self.clicant and ara >= proper:
                interval = 1 / self.cps
                self.clic(min(0.01, interval / 3))
                self.clics += 1
                self.recents.append(ara)
                proper = max(proper + interval, ara)  # si va tard, no fa ràfegues per recuperar
                if self.limit and self.clics >= self.limit:
                    self.atura()
            time.sleep(0.001)


class Pestanya:
    """La pestanya «Clicker» de Minecraft Gadgets."""

    def __init__(self, pare):
        self.c = Clicker()
        self.canviant = None       # "vk" o "vk_clic" mentre s'espera la tecla nova
        fons = "#1e1e1e"
        self.f = tk.Frame(pare, bg=fons)
        estil = {"bg": fons, "fg": "#e8e8e8", "font": ("Segoe UI", 11)}
        petit = {"bg": fons, "fg": "#8b8b8b", "font": ("Segoe UI", 8)}
        boto = {"relief": "flat", "bg": "#333", "fg": "#e8e8e8", "activebackground": "#444"}
        opcio = {"bg": fons, "fg": "#e8e8e8", "selectcolor": "#333", "activebackground": fons,
                 "activeforeground": "#e8e8e8", "font": ("Segoe UI", 10)}

        self.estat = tk.Label(self.f, font=("Segoe UI", 18, "bold"), bg=fons)
        self.estat.grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(self.f, text="Clics", anchor="w", **estil).grid(row=1, column=0, sticky="w")
        self.clics = tk.Label(self.f, anchor="e", **estil)
        self.clics.grid(row=1, column=1, sticky="e")
        tk.Label(self.f, text="Clics/s ara", anchor="w", **estil).grid(row=2, column=0, sticky="w")
        self.ara = tk.Label(self.f, anchor="e", **estil)
        self.ara.grid(row=2, column=1, sticky="e")

        def fila(r, text):
            tk.Label(self.f, text=text, anchor="w", **estil).grid(row=r, column=0, sticky="w",
                                                                  padx=(0, 16), pady=(6, 0))
        fila(3, "Tecla d'activació")
        self.b_vk = tk.Button(self.f, command=lambda: self.canvia("vk"), width=8, **boto)
        self.b_vk.grid(row=3, column=1, sticky="e", pady=(6, 0))

        fila(4, "Mode")
        self.mode = tk.StringVar(value=self.c.mode)
        modes = tk.Frame(self.f, bg=fons)
        modes.grid(row=4, column=1, sticky="e", pady=(6, 0))
        for m in ("mantenir", "commutar"):
            tk.Radiobutton(modes, text=m, value=m, variable=self.mode, command=self.desa,
                           **opcio).pack(side="left")

        fila(5, "Clics per segon")
        self.cps = tk.Spinbox(self.f, from_=1, to=100, width=6, command=self.desa, **self.camp())
        self.cps.grid(row=5, column=1, sticky="e", pady=(6, 0))
        self.cps.delete(0, "end")
        self.cps.insert(0, "10")

        fila(6, "Aturar a (0 = mai)")
        self.limit = tk.Spinbox(self.f, from_=0, to=1_000_000, width=6, command=self.desa, **self.camp())
        self.limit.grid(row=6, column=1, sticky="e", pady=(6, 0))
        for camp in (self.cps, self.limit):
            camp.bind("<KeyRelease>", lambda _: self.desa())

        fila(7, "On clica")
        self.on = tk.StringVar(value=self.c.on)
        ons = tk.Frame(self.f, bg=fons)
        ons.grid(row=7, column=1, sticky="e", pady=(6, 0))
        for valor, text in (("tot", "a tot arreu"), ("joc", "només al joc")):
            tk.Radiobutton(ons, text=text, value=valor, variable=self.on, command=self.desa,
                           **opcio).pack(side="left")

        fila(8, "Què clica")
        self.boto = tk.StringVar(value=self.c.boto)
        quins = tk.Frame(self.f, bg=fons)
        quins.grid(row=9, column=0, columnspan=2, sticky="w")
        for valor, text in (("esquerre", "Esquerre"), ("mig", "Mig"), ("dret", "Dret"), ("tecla", "Tecla:")):
            tk.Radiobutton(quins, text=text, value=valor, variable=self.boto, command=self.desa,
                           **opcio).pack(side="left")
        self.b_vk_clic = tk.Button(quins, command=lambda: self.canvia("vk_clic"), width=6, **boto)
        self.b_vk_clic.pack(side="left", padx=(2, 0))

        self.avis = tk.Label(self.f, anchor="w", **petit)
        self.avis.grid(row=10, column=0, columnspan=2, sticky="w", pady=(8, 0))
        baix = tk.Frame(self.f, bg=fons)
        baix.grid(row=11, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        tk.Button(baix, text="⏹ STOP", command=self.c.atura, relief="flat", bg="#b62324",
                  activebackground="#da3633", fg="#ffffff", font=("Segoe UI", 11, "bold"),
                  width=9).pack(side="left", padx=(0, 6))
        tk.Button(baix, text="Ajuda", command=lambda: messagebox.showinfo("Ajuda", AJUDA, parent=self.f),
                  width=9, **boto).pack(side="left")
        signa = tk.Label(baix, text="Developed by Vlarac", cursor="hand2",
                         bg=fons, fg="#6e7681", font=("Segoe UI", 8, "underline"))
        signa.pack(side="right")
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))

        self.f.bind_all("<Key>", self.tecla_nova, add="+")
        self.pinta()

    @staticmethod
    def camp():
        return {"bg": "#333", "fg": "#e8e8e8", "buttonbackground": "#444", "relief": "flat",
                "insertbackground": "#e8e8e8", "justify": "right", "font": ("Segoe UI", 10)}

    def desa(self):
        self.c.mode = self.mode.get()
        self.c.boto = self.boto.get()
        self.c.on = self.on.get()
        try:
            self.c.cps = min(max(float(self.cps.get().replace(",", ".")), 1), 100)
        except ValueError:
            pass                    # a mig escriure: es queda el valor d'abans
        try:
            self.c.limit = max(int(self.limit.get()), 0)
        except ValueError:
            pass

    def canvia(self, quina):
        """Espera que es premi la tecla nova (a la finestra de l'app)."""
        self.c.atura()
        self.c.vigila = False
        self.canviant = quina
        self.f.focus_set()
        self.pinta()

    def tecla_nova(self, e):
        if not self.canviant:
            return
        if e.keycode != 0x1B:       # Esc cancel·la
            setattr(self.c, self.canviant, e.keycode)  # a Windows, keycode és el codi virtual de la tecla
        self.canviant = None
        # que la tecla que acabes de prémer no engegui el clicker en deixar-la anar
        self.f.after(300, lambda: setattr(self.c, "vigila", True))
        self.pinta()

    def pinta(self):
        c = self.c
        if c.clicant:
            self.estat.config(text="● Clicant", fg="#7ee787")
        else:
            self.estat.config(text="○ Idle", fg="#8b8b8b")
        self.clics.config(text=f"{c.clics}" + (f" / {c.limit}" if c.limit else ""))
        self.ara.config(text=str(c.per_segon()))
        self.b_vk.config(text="prem…" if self.canviant == "vk" else nom_tecla(c.vk))
        self.b_vk_clic.config(text="prem…" if self.canviant == "vk_clic" else nom_tecla(c.vk_clic))
        if c.error:
            self.avis.config(text=c.error)
        elif self.canviant:
            self.avis.config(text="Prem la tecla nova (Esc per cancel·lar).")
        elif c.mode == "mantenir":
            self.avis.config(text=f"Mantén {nom_tecla(c.vk)} premuda per clicar" + (" dins del joc." if c.on == "joc" else " on hi ha el cursor."))
        else:
            self.avis.config(text=f"Prem {nom_tecla(c.vk)} per engegar o aturar.")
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
