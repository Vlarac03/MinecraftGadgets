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
from tkinter import font as tkfont
from tkinter import messagebox

import accions
import pesca
from pesca import barra_objectes, casella_triada, eina_trencant, user32  # noqa: F401
from registre import CARPETA, log
from textos import t

# què clicar -> (baixa, puja) de mouse_event; "tecla" fa servir keybd_event
BOTONS = {"esquerre": (0x0002, 0x0004), "mig": (0x0020, 0x0040), "dret": (0x0008, 0x0010)}
# el mateix, com a missatges per a la finestra del joc: (WM_xBUTTONDOWN, WM_xBUTTONUP, MK_xBUTTON)
MISSATGES = {"esquerre": (0x0201, 0x0202, 0x01), "mig": (0x0207, 0x0208, 0x10), "dret": (0x0204, 0x0205, 0x02)}
# el mateix botó com a tecla virtual (per saber si la tecla d'activació és la mateixa que clica)
CLIC_VK = {"esquerre": 0x01, "mig": 0x04, "dret": 0x02}


# els ajustos de Pesca i del Clicker es desen junts (el Clicker, sota la clau «CLICKER»)
CONFIG = os.path.join(CARPETA, "config.json")
DESABLES = ("vk", "mode", "boto", "vk_clic", "vk_shop", "cps", "limit", "on", "fixa", "mantingut",
            "shop_actiu", "shop_min", "shop_max", "enc_actiu", "enc_nivell", "enc_tipus",
            "vertical_actiu", "vertical_graus", "vertical_vel",
            "vertical_lenta_cada", "vertical_lenta_dur")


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
RONDA_LENTA = 4.0  # s: durada d'un cicle vertical lent després de cada /shop

RATOLI = {0x01: "r_esq", 0x02: "r_dret", 0x04: "r_mig", 0x05: "r_4", 0x06: "r_5"}   # claus de textos.py


def xips_proteccio():
    """Icones discretes de les proteccions actives (eina, menjar, avisos)."""
    icones = []
    if pesca.PROTEGIR or any(pesca.AVISOS["eina"].values()):
        icones.append("🛡")
    if pesca.MENJAR:
        icones.append("🍖")
    if pesca.MOGUT > 0 or any(v for k in ("pegat", "jugador", "mogut") for v in pesca.AVISOS[k].values()):
        icones.append("👁")
    return " ".join(icones)


def format_compte(segons):
    """Converteix segons restants a 'M:SS'."""
    s = max(0, int(segons))
    return f"{s // 60}:{s % 60:02d}"


def format_temps(minuts):
    """Converteix minuts a 'H h MM min'."""
    m = int(minuts)
    return f"{m // 60} h {m % 60:02d} min"


def _ona_triangular(f):
    """Ona triangular de fase f ∈ [0, 1) amb rang [-1, 1]."""
    if f < 0.25:
        return 4.0 * f
    if f < 0.75:
        return 2.0 - 4.0 * f
    return 4.0 * f - 4.0


def nom_tecla(vk):
    """0x36 -> '6', 0x70 -> 'F1', 0x05 -> 'Ratolí 4'... (el nom que Windows dona a la tecla)."""
    if vk in RATOLI:
        return t(RATOLI[vk])
    scan = user32.MapVirtualKeyW(vk, 0)
    text = ctypes.create_unicode_buffer(32)
    if scan and user32.GetKeyNameTextW(scan << 16, text, 32):
        return text.value
    return f"0x{vk:02X}"


class Clicker:
    """El fil que vigila la tecla i clica. La finestra només en canvia els ajustos."""

    def __init__(self):
        self.vk = 0x36             # tecla d'activació: 6
        self.vk_shop = 0x6F        # macro /shop: '/' del teclat numèric (VK_DIVIDE)
        self.mode = "mantenir"     # o "commutar"
        self.boto = "esquerre"     # o "mig", "dret", "tecla"
        self.vk_clic = 0x45        # la tecla que es prem si boto == "tecla" (E)
        self.cps = 10.0            # clics per segon
        self.limit = 0             # 0 = sense límit
        self.on = "tot"            # o "joc": missatges a la finestra de Minecraft
        self.hwnd = None
        self.mantingut = False     # en lloc de clicar, manté el botó o la tecla premuts (minar)
        self.prox_camera = 0.0
        self.cec = 0               # mirades seguides sense poder veure l'eina
        self.vista = 0             # casella vigilada a l'última mirada
        self.motiu = ""            # per què no es veu l'eina, i què fer
        self.premut = None         # la via amb què està premut ara ("msg" o "real")
        self.reprem = 0.0          # quan toca repetir la pulsació mantinguda
        self.refer = 0.0           # quan toca deixar-la anar i tornar a prémer (Toggle)
        self.fixa = 0              # casella de la barra d'objectes on és l'eina (1-9); 0 = la que tens a la mà
        # la tecla d'activació fa anar el que mana la pestanya: "clicker" o "pesca" (llavors només ho
        # demana amb peticio_pesca, i la finestra engega o atura la pesca)
        self.objectiu = "clicker"
        self.peticio_pesca = False
        self.ocupat = lambda: False   # cert si la pesca va: llavors el clicker no engega
        self.error = ""
        self.vigila = True         # fals mentre es tria una tecla nova a la finestra
        self.capta = None          # funció que rep la tecla nova (mentre se'n tria una)
        self.capta_ratoli = False  # si la tecla nova pot ser un botó del ratolí
        self.clicant = False
        self.clics = 0
        self.recents = collections.deque()  # moments dels clics de l'últim segon
        self.joc = ""              # on és el joc, per al registre
        self.eina_abans = None     # l'última mirada a l'eina, per al registre
        self.eina_avisada = ""     # últim avís de durabilitat sense parar, per no repetir-lo
        self.gana = pesca.Gana()   # menjar sol (pesca.MENJAR)
        self.guaita = None         # mira si apareix un jugador (pesca.Guaita), mentre clica
        self.msg_gana = ""         # l'últim que ha fet o el problema amb el menjar, per a la finestra
        self.shop_actiu = False
        self.shop_min = 1.5
        self.shop_max = 2.0
        self.prox_shop = 0.0
        self.shop_fallades = 0
        self.enc_actiu = False
        self.enc_nivell = 30
        self.enc_tipus = "espada"
        self.vertical_actiu = False
        self.vertical_graus = 60.0
        self.vertical_vel = 2.0
        self.vertical_lenta_cada = 12.0
        self.vertical_lenta_dur = 3.0
        self._prox_lenta = 0.0
        self._en_lenta = False
        self._px_grau = 10.0
        self._vert_fase = 0.0
        self._vert_y = 0
        self._vert_t = 0.0
        self._vert_actiu_ara = False
        self._vert_pausa_motiu = ""
        self._vert_lock = threading.Lock()
        self.prox_xp = 0.0
        self.msg_accio = ""
        self.vigia_log = None
        self._en_accio = False
        self._peticio_shop = False
        self._macro_actiu = False
        self._macro_parar = threading.Event()
        atexit.register(self.deixa)  # que no es quedi el botó premut en tancar l'app
        threading.Thread(target=self.fil_tecla, daemon=True).start()
        threading.Thread(target=self.fil_vertical, daemon=True).start()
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
            for nom in ("vk", "vk_clic", "vk_shop"):
                if isinstance(d.get(nom), int) and 2 <= d[nom] < 0xFF:
                    setattr(self, nom, d[nom])
            if isinstance(d.get("mantingut"), bool):
                self.mantingut = d["mantingut"]
            if isinstance(d.get("fixa"), int) and 0 <= d["fixa"] <= 9:
                self.fixa = d["fixa"]
            if isinstance(d.get("cps"), (int, float)):
                self.cps = min(max(float(d["cps"]), 1), 100)
            if isinstance(d.get("limit"), int):
                self.limit = max(d["limit"], 0)
            if isinstance(d.get("shop_actiu"), bool):
                self.shop_actiu = d["shop_actiu"]
            if isinstance(d.get("shop_min"), (int, float)) and isinstance(d.get("shop_max"), (int, float)):
                a, b = float(d["shop_min"]), float(d["shop_max"])
                if 0.1 <= a <= b <= 120:
                    self.shop_min, self.shop_max = a, b
            if isinstance(d.get("enc_actiu"), bool):
                self.enc_actiu = d["enc_actiu"]
            if d.get("enc_nivell") in accions.NIVELLS_LLIBRE:
                self.enc_nivell = d["enc_nivell"]
            if d.get("enc_tipus") in accions.TIPUS_LLIBRE:
                self.enc_tipus = d["enc_tipus"]
            if isinstance(d.get("vertical_actiu"), bool):
                self.vertical_actiu = d["vertical_actiu"]
            if isinstance(d.get("vertical_graus"), (int, float)):
                g = float(d["vertical_graus"])
                if 5 <= g <= 180:
                    self.vertical_graus = g
            if isinstance(d.get("vertical_vel"), (int, float)):
                v = float(d["vertical_vel"])
                if 0.1 <= v <= 20.0:
                    self.vertical_vel = v
            if isinstance(d.get("vertical_lenta_cada"), (int, float)):
                lc = float(d["vertical_lenta_cada"])
                if lc == 0 or 3 <= lc <= 300:
                    self.vertical_lenta_cada = lc
            if isinstance(d.get("vertical_lenta_dur"), (int, float)):
                ld = float(d["vertical_lenta_dur"])
                if 1.0 <= ld <= 15.0:
                    self.vertical_lenta_dur = ld
        except (TypeError, ValueError):
            pass

    def ajustos(self):
        return {nom: getattr(self, nom) for nom in DESABLES}

    def per_registre(self):
        """Els ajustos que fa servir, també els generals (protegir l'eina i el cercle de càmera)."""
        return {**self.ajustos(), "protegir": pesca.PROTEGIR, "mogut": pesca.MOGUT, "avisos": {k: [c for c, v in a.items() if v] for k, a in pesca.AVISOS.items() if any(a.values())}, "camera": pesca.ACTIU["CAMERA"],
                "menjar": pesca.MENJAR_CASELLA if pesca.MENJAR else False}

    def desa_config(self):
        try:
            escriu_config({**llegeix_config(), "CLICKER": self.ajustos()})
        except OSError:
            pass                   # no es pot escriure: els ajustos valen aquesta sessió

    def engega(self):
        if self._en_accio:
            return
        self.error = ""
        if self.ocupat():
            self.error = t("atura_pesca_abans")
        elif self.on == "joc":
            hwnd = self.finestra()
            if not hwnd or user32.IsIconic(hwnd):
                self.error = t("minimitzat") if hwnd else t("sense_joc")
            elif user32.GetForegroundWindow() == hwnd and pesca.cursor_visible():
                self.error = t("joc_en_menu")
            else:
                try:
                    img = pesca.capturar(hwnd)
                except OSError:
                    self.error = t("no_capturo")
                else:
                    if not pesca.casella_triada(img, pesca.ESCALA):
                        self.error = t("joc_en_menu")
        if self.error:
            log.info("Clicker NO engegat: %s", self.error)
            return
        self.clics = 0
        self.cec = 0
        self.vista = 0
        self.recents.clear()
        self.prox_camera = time.time() + random.uniform(*pesca.CAMERA)
        self.vigia = pesca.Vigia()
        self.vigia_log = pesca.VigiaLog()
        self.shop_fallades = 0
        self.cops = pesca.Cops()
        hwnd = self.finestra() if any(pesca.JUGADOR.values()) else None
        self.guaita = pesca.Guaita(hwnd) if hwnd else None
        self.gana = pesca.Gana()
        self.joc, self.eina_abans = "", None
        self.eina_avisada = ""
        self.msg_gana = ""
        self.msg_accio = ""
        ara_t = time.time()
        if self.prox_shop <= 0:
            self.prox_shop = ara_t + random.uniform(self.shop_min * 60, self.shop_max * 60)
        elif self.prox_shop < ara_t + 3.0:
            self.prox_shop = ara_t + 3.0
        self.prox_xp = ara_t + 2.0
        with self._vert_lock:
            self._px_grau = pesca.mitja_volta() / 180.0
            self._vert_fase = 0.0
            self._vert_y = 0
            self._vert_t = 0.0
            self._vert_actiu_ara = False
            self._vert_pausa_motiu = ""
            self._en_lenta = False
            self._prox_lenta = (time.perf_counter() + self.vertical_lenta_cada
                                if self.vertical_lenta_cada > 0 else 0.0)
        log.info("Clicker ENGEGAT %s", self.per_registre())
        self.clicant = True

    def atura(self, motiu="botó STOP"):
        """motiu: per què s'atura, per al registre."""
        if self.clicant:
            self.clicant = False
            log.info("Clicker ATURAT: %s (%d clics)", motiu, self.clics)
            if self.guaita:
                self.guaita.atura()

    def finestra(self):
        """La finestra del joc: la d'abans mentre segueixi oberta (buscar-la és lent); None si no hi és."""
        if not (self.hwnd and user32.IsWindow(self.hwnd) and user32.IsWindowVisible(self.hwnd)):
            try:
                self.hwnd, _ = pesca.finestra_minecraft()
            except SystemExit:
                self.hwnd = None
        return self.hwnd

    def mira_joc(self):
        """Anota al registre quan el joc passa al davant o al darrere, es minimitza o obre un menú."""
        hwnd = self.finestra()
        if not hwnd:
            joc = "no trobat"
        else:
            if user32.IsIconic(hwnd):
                joc = "minimitzat"
            elif user32.GetForegroundWindow() != hwnd:
                joc = "al darrere"
            else:
                joc = "al davant, amb menú, inventari o xat obert" if pesca.cursor_visible() else "al davant"
        if joc != self.joc:
            self.joc = joc
            log.info("Joc %s", joc)

    def mira_eina(self):
        """Durabilitat de l'eina del joc (pesca.mira_eina); desa la casella vigilada i el motiu."""
        hwnd = self.finestra()
        if not hwnd:
            self.motiu = t("obre_joc")
            return None
        estat, casella, self.motiu = pesca.mira_eina(hwnd, self.fixa, pesca.ESCALA)
        self.vista = casella or self.vista
        return estat

    def mante(self, ara):
        """Prem i torna a prémer el que s'està mantenint. El joc oblida el botó premut quan canvies
        de finestra o s'obre un menú; repetir la pulsació el recupera i, si ja el tenia, no fa res."""
        hwnd = self.finestra()
        davant = hwnd is not None and user32.GetForegroundWindow() == hwnd
        via = "msg" if self.on == "joc" and not davant else "real"
        if self.premut and self.premut != via:
            self.deixa()          # ha canviat la manera de prémer: puja per la d'abans
        # un clic real repetit només amb el joc al davant: en una altra finestra hi faria clics
        if not self.premut or ara >= self.reprem and (via == "msg" or davant):
            if not self.premut:
                self.refer = ara + REFER
                log.info("Premut amb %s", "un missatge al joc" if via == "msg" else "un clic de veritat")
            elif self.mode == "commutar" and ara >= self.refer and via == "real":
                # de tant en tant, deixar anar i tornar a prémer: si el joc s'ha quedat encallat amb
                # el botó «premut» (p. ex. després d'un menú), repetir la pulsació no n'hi ha prou.
                # Només amb el joc al davant: amb el joc al darrere, una pulsació nova per missatge no
                # torna a picar (registres del 09-10/12/2026: parava just després de cada represa)
                log.info("Deixa anar i torna a prémer")
                self.deixa()
                time.sleep(0.1)
                self.refer = ara + REFER
            self.premut = self.prem(True, via)
            self.reprem = ara + 0.5

    def _neteja_vertical(self):
        """Reinicia l'estat vertical sense moure la càmera (en aturar per reinici o teletransport)."""
        with self._vert_lock:
            self._vert_y = 0
            self._vert_fase = 0.0
            self._vert_t = 0.0
            self._vert_actiu_ara = False
            self._vert_pausa_motiu = ""
            self._en_lenta = False

    def _atura_servidor(self, hwnd, esdev):
        log.info("Canvi de servidor o desconnexió (%s)", esdev)
        self.error = t("servidor_canviat")
        self.atura("canvi de servidor o desconnexió")
        # Evita recentrar la càmera amb mouse_event quan ja som al lobby
        self._neteja_vertical()
        self.deixa()
        pesca.avis("mogut" if any(pesca.AVISOS["mogut"].values()) else "parat", self.error)
        if pesca.MOGUT and hwnd and not user32.IsIconic(hwnd):
            pesca.treu_eina(hwnd, pesca.MOGUT)

    def _dispara_mogut(self, hwnd):
        if pesca.AVISOS["mogut"]["parar"]:
            self.error = t("mogut", n=pesca.MOGUT) if pesca.MOGUT else t("mogut_sense_casella")
            pesca.avis("mogut", self.error)
            self.atura("m'han mogut")
            self._neteja_vertical()
            self.deixa()         # abans de canviar de casella, que no quedi el botó premut
            if pesca.MOGUT:
                pesca.treu_eina(hwnd, pesca.MOGUT)
        else:
            self.error = t("mogut_avis")
            pesca.avis("mogut", self.error)
            self.vigia.reinicia()

    def _comprova_accio(self, hwnd, abans):
        """Comprova reinici de servidor o canvi de vista després d'una acció; torna True si ha saltat."""
        if self.vigia_log:
            esdev = self.vigia_log.canvi_servidor()
            if esdev:
                self._atura_servidor(hwnd, esdev)
                return True
        if pesca.MOGUT or any(pesca.AVISOS["mogut"].values()):
            if self.vigia.mogut_entre(abans, hwnd):
                self._dispara_mogut(hwnd)
                return True
        self.vigia.reinicia()
        return False

    def mira_mogut(self):
        """Si el servidor canvia, t'han pegat, apareix un jugador o t'han mogut (teletransport, empenta), fa el que s'ha triat."""
        hwnd = self.finestra()
        if self.vigia_log:
            esdev = self.vigia_log.canvi_servidor()
            if esdev:
                self._atura_servidor(hwnd, esdev)
                return
        if not ((pesca.MOGUT or any(pesca.AVISOS["mogut"].values()) or any(pesca.PEGAT.values()) or self.guaita) and hwnd) or user32.IsIconic(hwnd):
            return
        try:
            img = pesca.capturar(hwnd)
        except OSError:
            return
        if any(pesca.PEGAT.values()) and self.cops.pegat(img, hwnd):
            if pesca.PEGAT["parar"]:
                self.atura("m'han pegat")
                self.deixa()         # de cop, abans del so i del gir
            self.error = pesca.cop(hwnd)
        elif self.guaita and self.guaita.vist.is_set():
            self.guaita.vist.clear()
            if pesca.JUGADOR["parar"]:
                self.atura("jugador a la vista")
                self.deixa()
            self.error = pesca.jugador()
        elif pesca.MOGUT or any(pesca.AVISOS["mogut"].values()):
            if self.mantingut and self.vertical_actiu and self._vert_actiu_ara:
                if self.vigia.mogut_vertical(img, hwnd):
                    self._dispara_mogut(hwnd)
            elif self.vigia.mogut(img, hwnd):
                self._dispara_mogut(hwnd)

    def mou_camera(self):
        """Cercle petit amb la càmera (el de Pesca). En segon pla el joc no en fa cas: com la pesca, el porta
        al davant un moment, però només si fa INACTIU s que no toques res. False = ho ha de tornar a provar."""
        if self.mantingut and self.vertical_actiu and self._vert_actiu_ara:
            return True
        hwnd = self.finestra()
        if not hwnd:
            return True
        if user32.GetForegroundWindow() == hwnd:
            self._centra_vertical(hwnd)
            abans = self.vigia.foto(hwnd)
            log.info("Cercle de càmera")
            pesca.cercle()
            self._comprova_accio(hwnd, abans)
            return True
        if pesca.inactiu() < pesca.INACTIU:
            return False
        self._centra_vertical(hwnd)
        abans = self.vigia.foto(hwnd)
        log.info("Cercle de càmera (porta el joc al davant un moment)")
        pesca.al_davant(hwnd, pesca.cercle)
        self._comprova_accio(hwnd, abans)
        return True

    def menja(self):
        """Una pausa per menjar si queden poques cuixetes (pesca.Gana): deixa anar el botó, menja i torna."""
        hwnd = self.finestra()
        if not hwnd or user32.IsIconic(hwnd):
            self.gana.prox = time.time() + pesca.MIRA_GANA
            return
        n, _ = pesca.gana(hwnd)
        if n is not None and n > pesca.GANA_MIN:   # el més habitual: no cal parar de clicar
            self.gana.prox = time.time() + pesca.MIRA_GANA
            self.gana.cec = 0
            if self.gana.avis == t("gana_no_la_veig"):
                self.gana.avis = self.msg_gana = ""
            return
        self.deixa()
        abans = self.vigia.foto(hwnd)
        missatge = self.gana.fes(hwnd)
        if missatge:
            self.msg_gana = missatge
        if self.gana.avis and pesca.AVISOS["menjar"]["parar"]:
            self.error = self.gana.avis
            self.atura(self.error)
            return
        time.sleep(0.25)
        self._comprova_accio(hwnd, abans)        # en menjar, la vista no és la d'abans

    def ven_shop(self):
        """Pausa el picat, ven Recursos i Tierra y piedra a /shop i reprèn."""
        hwnd = self.finestra()
        if not hwnd or user32.IsIconic(hwnd):
            self.prox_shop = time.time() + 30.0
            return
        self.deixa()
        abans = self.vigia.foto(hwnd)
        ok = accions.vendre_shop(hwnd, pesca.ESCALA, parar=lambda: not self.clicant)
        if not self.clicant:
            return
        time.sleep(0.25)
        if self._comprova_accio(hwnd, abans):
            return
        if ok:
            self.shop_fallades = 0
            self.msg_accio = t("shop_fet")
            if self.mantingut and self.vertical_actiu and self.clicant:
                self._ronda_lenta(hwnd, durada=self.vertical_lenta_dur)
                with self._vert_lock:
                    self._en_lenta = False
                    self._prox_lenta = (time.perf_counter() + self.vertical_lenta_cada
                                        if self.vertical_lenta_cada > 0 else 0.0)
            self.prox_shop = time.time() + random.uniform(self.shop_min * 60, self.shop_max * 60)
        else:
            self.shop_fallades += 1
            if self.shop_fallades >= 2:
                self.error = t("shop_aturat")
                self.msg_accio = self.error
                self.atura("2 fallades seguides de /shop")
                self.deixa()
                pesca.avis("parat", self.error)
                if pesca.MOGUT and hwnd and not user32.IsIconic(hwnd):
                    pesca.treu_eina(hwnd, pesca.MOGUT)
            else:
                self.msg_accio = t("shop_fallat")
                self.prox_shop = time.time() + 30.0

    def demana_shop(self):
        """Executa o cancel·la la macro independent de /shop (funciona encara que no estiguis minant)."""
        if self._macro_actiu:
            self._macro_parar.set()
            return
        if self._en_accio:
            return
        if self.ocupat():
            self.error = t("atura_pesca_abans")
            return
        self.error = ""
        self._peticio_shop = True

    def _executa_macro_shop(self):
        hwnd = self.finestra()
        if not hwnd or user32.IsIconic(hwnd):
            self.error = t("minimitzat") if hwnd else t("sense_joc")
            return
        era_clicant = self.clicant
        if era_clicant:
            self.deixa()
        abans = self.vigia.foto(hwnd) if (era_clicant and hasattr(self, "vigia")) else None
        log.info("Macro /shop engegada")
        ok = accions.vendre_shop(hwnd, pesca.ESCALA,
                                 parar=lambda: self._macro_parar.is_set() or (era_clicant and not self.clicant))
        if self._macro_parar.is_set():
            log.info("Macro /shop cancel·lada")
            return
        if era_clicant and not self.clicant:
            return
        if era_clicant:
            time.sleep(0.25)
            if self._comprova_accio(hwnd, abans):
                return
        if ok:
            self.msg_accio = t("shop_fet")
            if era_clicant and self.shop_actiu:
                self.prox_shop = time.time() + random.uniform(self.shop_min * 60, self.shop_max * 60)
        else:
            self.msg_accio = t("shop_fallat")

    def mira_xp(self):
        """Si el nivell d'XP arriba a enc_nivell, compra el llibre triat a /encantamientos."""
        hwnd = self.finestra()
        if not hwnd or user32.IsIconic(hwnd) or (user32.GetForegroundWindow() == hwnd and pesca.cursor_visible()):
            self.prox_xp = time.time() + 3.0
            return False
        try:
            img = pesca.capturar(hwnd)
        except OSError:
            self.prox_xp = time.time() + 3.0
            return False
        xp = accions.nivell_xp(img, pesca.ESCALA)
        if xp is None or xp < self.enc_nivell:
            self.prox_xp = time.time() + 3.0
            return False
        abans = self.vigia.foto(hwnd)
        log.info("XP %d >= %d: compro llibre %s", xp, self.enc_nivell, self.enc_tipus)
        ok = accions.comprar_llibre(hwnd, self.enc_tipus, self.enc_nivell, pesca.ESCALA,
                                    parar=lambda: not self.clicant)
        if not self.clicant:
            return True
        time.sleep(0.25)
        if self._comprova_accio(hwnd, abans):
            return True
        xp2 = None
        if ok:
            time.sleep(0.4)
            try:
                xp2 = accions.nivell_xp(pesca.capturar(hwnd), pesca.ESCALA)
            except OSError:
                pass
        if ok and (xp2 is None or xp2 < xp):
            self.msg_accio = t("enc_fet", tipus=t("llibre_" + self.enc_tipus), n=self.enc_nivell)
            self.prox_xp = time.time() + 3.0
        else:
            self.msg_accio = t("enc_fallat")
            self.prox_xp = time.time() + 30.0
        return True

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

    def _pas_vertical(self, ara):
        """Oscil·la la càmera amunt i avall a velocitat constant (ona triangular) amb el joc al davant."""
        esdev = ""
        hwnd = None
        with self._vert_lock:
            if not (self.clicant and self.mantingut and self.vertical_actiu and not self._en_accio):
                self._vert_t = 0.0
                self._vert_actiu_ara = False
                return
            hwnd = self.finestra()
            if not hwnd or user32.GetForegroundWindow() != hwnd or pesca.cursor_visible():
                self._vert_t = 0.0
                self._vert_actiu_ara = False
                motiu = ("sense finestra" if not hwnd
                         else "joc al darrere" if user32.GetForegroundWindow() != hwnd
                         else "cursor visible")
                if motiu != self._vert_pausa_motiu:
                    self._vert_pausa_motiu = motiu
                    log.info("Vertical pausat: %s", motiu)
                return
            if self._vert_pausa_motiu:
                esdev = self.vigia_log.canvi_servidor() if self.vigia_log else ""
                if esdev:
                    self._vert_t = 0.0
                    self._vert_actiu_ara = False
                else:
                    log.info("Vertical reprès")
                    self._vert_pausa_motiu = ""
            if not esdev:
                self._vert_actiu_ara = True
                if self._vert_t == 0.0:
                    self._vert_t = ara
                    return
                dt = ara - self._vert_t
                if dt < 0.004:
                    return
                self._vert_t = ara
                if not self._en_lenta and self.vertical_lenta_cada > 0 and self._prox_lenta == 0.0:
                    self._prox_lenta = ara + self.vertical_lenta_cada
                vel = (1.0 / self.vertical_lenta_dur) if self._en_lenta else self.vertical_vel
                nova_fase = self._vert_fase + vel * dt
                if nova_fase >= 1.0:
                    nova_fase %= 1.0
                    if self._en_lenta:
                        self._en_lenta = False
                        self._prox_lenta = (ara + self.vertical_lenta_cada
                                            if self.vertical_lenta_cada > 0 else 0.0)
                    elif self.vertical_lenta_cada > 0 and self._prox_lenta and ara >= self._prox_lenta:
                        self._en_lenta = True
                self._vert_fase = nova_fase
                amp_px = (self.vertical_graus / 2.0) * self._px_grau
                objectiu = round(amp_px * _ona_triangular(self._vert_fase))
                dy = objectiu - self._vert_y
                if dy:
                    user32.mouse_event(0x0001, 0, dy, 0, 0)
                    self._vert_y = objectiu
        if esdev:
            self._atura_servidor(hwnd, esdev)

    def _centra_vertical(self, hwnd=None):
        """Torna la càmera vertical al punt d'inici si el joc és al davant."""
        centrat = False
        with self._vert_lock:
            if self._vert_y:
                hwnd = hwnd or self.finestra()
                if hwnd and user32.GetForegroundWindow() == hwnd and not pesca.cursor_visible():
                    user32.mouse_event(0x0001, 0, -self._vert_y, 0, 0)
                    centrat = True
            self._vert_y = 0
            self._vert_fase = 0.0
            self._vert_t = 0.0
            self._vert_actiu_ara = False
            self._vert_pausa_motiu = ""
            self._en_lenta = False
        if centrat:
            time.sleep(0.08)

    def _ronda_lenta(self, hwnd, durada=RONDA_LENTA):
        """Fa 1 cicle vertical lent mantenint el clic per trencar blocs propers que no s'instaminen."""
        if not hwnd or user32.GetForegroundWindow() != hwnd:
            return
        fi_cur = time.perf_counter() + 0.5
        while self.clicant and user32.GetForegroundWindow() == hwnd and pesca.cursor_visible() and time.perf_counter() < fi_cur:
            time.sleep(0.05)
        if not self.clicant or user32.GetForegroundWindow() != hwnd or pesca.cursor_visible():
            return
        log.info("Ronda lenta vertical (%.1f s)", durada)
        self.mante(time.perf_counter())
        amp_px = (self.vertical_graus / 2.0) * self._px_grau
        y_actual = 0
        esdev_servidor = False
        t0 = time.perf_counter()
        ultim_log = t0
        try:
            while self.clicant:
                if user32.GetForegroundWindow() != hwnd or pesca.cursor_visible():
                    break
                ara = time.perf_counter()
                if self.vigia_log and ara - ultim_log >= 0.25:
                    ultim_log = ara
                    esdev = self.vigia_log.canvi_servidor()
                    if esdev:
                        esdev_servidor = True
                        self._atura_servidor(hwnd, esdev)
                        break
                f = (ara - t0) / durada
                if f >= 1.0:
                    break
                objectiu = round(amp_px * _ona_triangular(f))
                dy = objectiu - y_actual
                if dy:
                    user32.mouse_event(0x0001, 0, dy, 0, 0)
                    y_actual = objectiu
                time.sleep(0.005)
        finally:
            if not esdev_servidor and y_actual and user32.GetForegroundWindow() == hwnd and not pesca.cursor_visible():
                user32.mouse_event(0x0001, 0, -y_actual, 0, 0)

    def fil_vertical(self):
        """Fil propi per al moviment vertical: les captures de pantalla de fil() no el frenen."""
        while True:
            if self.clicant and self.mantingut and self.vertical_actiu and not self._en_accio:
                self._pas_vertical(time.perf_counter())
                time.sleep(0.005)
            else:
                self._vert_actiu_ara = False
                self._vert_t = 0.0
                time.sleep(0.02)

    def deixa(self):
        """Puja el botó que s'estava mantenint (si n'hi ha cap)."""
        self._centra_vertical()
        via, self.premut = self.premut, None
        if via:
            self.prem(False, via)

    def fil_tecla(self):
        """Vigila la tecla d'activació (o la captura d'una tecla nova) en un fil propi perquè cap acció no la bloquegi."""
        abans = False
        abans_shop = False
        premudes = None
        while True:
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
                    abans_shop = True
                time.sleep(0.005)
                continue
            premudes = None
            prem = self.vigila and bool(user32.GetAsyncKeyState(self.vk) & 0x8000)
            if prem != abans:
                if self.objectiu == "pesca":
                    self.peticio_pesca = self.peticio_pesca or prem   # la pesca va sempre com un toggle
                elif self.mode == "commutar":
                    if prem:
                        self.atura("tecla d'activació") if self.clicant else self.engega()
                elif prem:
                    self.engega()
                else:
                    self.atura("tecla d'activació deixada anar")
                abans = prem
            prem_shop = self.vigila and self.vk_shop != self.vk and bool(user32.GetAsyncKeyState(self.vk_shop) & 0x8000)
            if prem_shop and not abans_shop:
                self.demana_shop()
            abans_shop = prem_shop
            time.sleep(0.005)

    def fil(self):
        ctypes.windll.winmm.timeBeginPeriod(1)  # sleep() precís de 1 ms (si no, uns 15 ms)
        abans_clicant = False
        proper = 0.0
        prox_joc = 0.0
        mirat = 0.0
        while True:
            if self.premut and not (self.clicant and self.mantingut):
                self.deixa()             # abans que res: també mentre es tria una tecla nova
            if self._vert_y and not (self.clicant and self.mantingut and self.vertical_actiu):
                self._centra_vertical()
            if self._peticio_shop:
                self._peticio_shop = False
                self._en_accio = True
                self._macro_actiu = True
                self._macro_parar.clear()
                try:
                    self._executa_macro_shop()
                finally:
                    self._macro_actiu = False
                    self._en_accio = False
                proper = time.perf_counter()
                prox_joc = 0.0
            if self.clicant and not abans_clicant:
                proper = time.perf_counter()
            abans_clicant = self.clicant
            ara = time.perf_counter()
            if self.clicant and (pesca.PROTEGIR or any(pesca.AVISOS["eina"].values())) and ara - mirat >= 0.5:
                mirat = ara
                vermella = self.mira_eina()
                if (vermella, self.vista) != self.eina_abans:
                    self.eina_abans = (vermella, self.vista)
                    log.info("Eina: %s (casella %d)",
                             {None: "no la veig", False: "bé", True: "VERMELLA"}[vermella], self.vista)
                self.cec = self.cec + 1 if vermella is None else 0
                msg = ""
                if vermella:
                    msg = t("eina_vermella")
                # sense haver-la vist mai no comença; si la perd, espera 5 s (un menú que s'obre i es tanca)
                elif vermella is None and (self.cec >= 10 or not self.vista):
                    msg = t("eina_no_la_veig") + self.motiu
                elif vermella is False:
                    self.eina_avisada = ""
                if msg:
                    if pesca.AVISOS["eina"]["parar"]:
                        self.error = msg
                        self.atura(self.error)
                        pesca.avis("eina", self.error)
                    elif self.eina_avisada != msg:
                        self.eina_avisada = msg
                        self.error = msg
                        pesca.avis("eina", msg)
            if self.clicant and ara >= prox_joc:
                # Petit marge aleatori en vertical per no sincronitzar-se amb 2 cicles/s
                prox_joc = ara + (random.uniform(0.42, 0.58) if (self.mantingut and self.vertical_actiu) else 0.5)
                self.mira_joc()
                self.mira_mogut()
            if self.clicant and pesca.ACTIU["CAMERA"] and time.time() >= self.prox_camera:
                if self.mantingut and self.vertical_actiu and self._vert_actiu_ara:
                    self.prox_camera = time.time() + random.uniform(*pesca.CAMERA)
                else:
                    self._en_accio = True
                    try:
                        fet = self.mou_camera()
                    finally:
                        self._en_accio = False
                    if fet:
                        self.prox_camera = time.time() + random.uniform(*pesca.CAMERA)
                    else:
                        self.prox_camera = time.time() + 5   # estàs fent servir l'ordinador: d'aquí a 5 s
                    self.vigia.reinicia()                    # la vista ha girat i ha tornat: la d'abans no val
                    prox_joc = 0.0                           # el joc ha canviat de davant/darrere: que la pulsació es posi al dia
            if self.clicant and self.gana.toca():
                self._en_accio = True
                try:
                    self.menja()
                finally:
                    self._en_accio = False
                proper = time.perf_counter()
                prox_joc = 0.0           # el joc ha passat al davant i al darrere: que la pulsació es posi al dia
            if self.clicant and self.mantingut and self.shop_actiu and time.time() >= self.prox_shop:
                self._en_accio = True
                try:
                    self.ven_shop()
                finally:
                    self._en_accio = False
                proper = time.perf_counter()
                prox_joc = 0.0
            if self.clicant and not self.mantingut and self.enc_actiu and time.time() >= self.prox_xp:
                self._en_accio = True
                try:
                    fet = self.mira_xp()
                finally:
                    self._en_accio = False
                if fet:
                    proper = time.perf_counter()
                    prox_joc = 0.0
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
                    pesca.avis("parat", t("limit_fet", n=self.clics))
            time.sleep(0.001)


class EscalaUI:
    """Escala les fonts compartides de la interfície en redimensionar la finestra.

    Les estadístiques escalen fins a 2.0x; els controls es mantenen proporcionats.
    """

    BASE = {
        "titol": ("Segoe UI", 18, "bold", False, 9, 2.0),
        "subtitol": ("Segoe UI", 14, "bold", False, 8, 2.0),
        "text": ("Segoe UI", 11, "normal", False, 7, 1.8),
        "boto_gran": ("Segoe UI", 11, "bold", False, 8, 1.35),
        "boto": ("Segoe UI", 10, "normal", False, 7, 1.3),
        "pestanya": ("Segoe UI", 10, "bold", False, 7, 1.3),
        "petit": ("Segoe UI", 8, "normal", False, 6, 1.25),
        "signa": ("Segoe UI", 8, "normal", True, 6, 1.2),
    }

    def __init__(self, arrel):
        self._factor = 1.0
        self._fonts = {
            nom: tkfont.Font(root=arrel, family=fam, size=pt, weight=pes, underline=sub)
            for nom, (fam, pt, pes, sub, _min, _maxf) in self.BASE.items()
        }

    def font(self, nom):
        return self._fonts[nom]

    def aplica_estils(self):
        TEXT["font"] = self._fonts["text"]
        PETIT["font"] = self._fonts["petit"]
        BOTO["font"] = self._fonts["boto"]
        CAMP["font"] = self._fonts["text"]

    def escala(self, factor):
        f = round(min(max(factor, 0.55), 2.0) * 20) / 20
        if f == self._factor:
            return False
        self._factor = f
        for nom, (_fam, pt, _pes, _sub, minim, max_f) in self.BASE.items():
            self._fonts[nom].configure(size=max(minim, round(pt * min(f, max_f))))
        return True


TEMA = {
    "fons": "#181a1f",
    "targeta": "#21252b",
    "vora": "#30363d",
    "boto_bg": "#2b3038",
    "boto_hover": "#383e48",
    "verd": "#238636",
    "verd_hover": "#2ea043",
    "verd_text": "#7ee787",
    "vermell": "#b62324",
    "vermell_hover": "#da3633",
    "vermell_text": "#f85149",
    "text_fg": "#e6edf3",
    "text_suau": "#8b949e",
    "signa_fg": "#6e7681",
}
FONS = TEMA["fons"]
TARGETA = TEMA["targeta"]
VORA = TEMA["vora"]
BOTO_BG = TEMA["boto_bg"]
BOTO_HOVER = TEMA["boto_hover"]
VERD = TEMA["verd"]
VERD_HOVER = TEMA["verd_hover"]
VERD_TEXT = TEMA["verd_text"]
VERMELL = TEMA["vermell"]
VERMELL_HOVER = TEMA["vermell_hover"]
VERMELL_TEXT = TEMA["vermell_text"]
TEXT_FG = TEMA["text_fg"]
TEXT_SUAU = TEMA["text_suau"]
SIGNA_FG = TEMA["signa_fg"]

TEXT = {"bg": FONS, "fg": TEXT_FG, "font": ("Segoe UI", 11)}
PETIT = {"bg": FONS, "fg": TEXT_SUAU, "font": ("Segoe UI", 8)}
BOTO = {"relief": "flat", "bg": BOTO_BG, "fg": TEXT_FG, "activebackground": BOTO_HOVER,
        "activeforeground": TEXT_FG, "font": ("Segoe UI", 10), "cursor": "hand2"}
CAMP = {"bg": BOTO_BG, "fg": TEXT_FG, "relief": "flat", "insertbackground": TEXT_FG,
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
            b.config(bg=VERD if triat else BOTO_BG, fg="#ffffff" if triat else "#b0b8c1",
                     activebackground=VERD_HOVER if triat else BOTO_HOVER)


class Pestanya:
    """La pestanya «Clicker» de Minecraft Gadgets (estat, tecla, mode, com clica i STOP) i la secció «Clicker»
    de ⚙ Ajustos (la resta d'opcions), dins de «pare_ajustos»."""

    def __init__(self, pare, pare_ajustos, shop_stats=None, fmt_diners=None, ui=None, on_mode_change=None):
        self.c = c = Clicker()
        c.carrega()
        self.shop_stats = shop_stats
        self.fmt_diners = fmt_diners or (lambda x: f"${x:.2f}")
        self.ui = ui
        self.on_mode_change = on_mode_change
        self.compacte = False
        self._ultim_layout = None
        self._ultim_avis_c = ""
        self._gap = 16
        self.canviant = None       # "vk" o "vk_clic" mentre s'espera la tecla nova
        self.f = f = tk.Frame(pare, bg=FONS)
        self.aj = aj = tk.Frame(pare_ajustos, bg=FONS)
        f.columnconfigure(0, weight=1)
        aj.columnconfigure(1, weight=1)

        f_titol = ui.font("titol") if ui else ("Segoe UI", 18, "bold")
        f_subtitol = ui.font("subtitol") if ui else ("Segoe UI", 14, "bold")
        f_boto_gran = ui.font("boto_gran") if ui else ("Segoe UI", 11, "bold")
        f_petit = ui.font("petit") if ui else PETIT["font"]
        f_signa = ui.font("signa") if ui else ("Segoe UI", 8, "underline")
        text_t = {**TEXT, "bg": TARGETA}

        self.marc_stats = st = tk.Frame(f, bg=TARGETA, highlightbackground=VORA, highlightthickness=1,
                                        padx=10, pady=8)
        st.columnconfigure(1, weight=1)
        st.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.estat = tk.Label(st, font=f_titol, bg=TARGETA, anchor="w")
        self.estat.grid(row=0, column=0, sticky="w")
        self.xips = tk.Label(st, text="", anchor="e", bg=TARGETA, fg=TEXT_SUAU, font=f_petit)
        self.xips.grid(row=0, column=1, sticky="e")
        self.l_clics = tk.Label(st, text=t("clics"), anchor="w", **text_t)
        self.clics = tk.Label(st, anchor="e", **text_t)
        self.l_ara = tk.Label(st, text=t("cps_ara"), anchor="w", **text_t)
        self.ara = tk.Label(st, anchor="e", **text_t)
        self.l_clics.grid(row=1, column=0, sticky="w", padx=(0, 16), pady=1)
        self.clics.grid(row=1, column=1, sticky="e", pady=1)
        self.l_ara.grid(row=2, column=0, sticky="w", padx=(0, 16), pady=1)
        self.ara.grid(row=2, column=1, sticky="e", pady=1)
        self.marc_shop_stats = ms = tk.Frame(st, bg=TARGETA)
        ms.columnconfigure(1, weight=1)
        self.s_hora = tk.Label(ms, font=f_subtitol, bg=TARGETA, fg=VERD_TEXT, anchor="w")
        self.s_hora.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 2))
        self._etiquetes_stats = [self.l_clics, self.l_ara]
        self.s_venda = self._fila_stats(ms, 1, t("per_venda"), text_t)
        self.s_ultima = self._fila_stats(ms, 2, t("ultima"), text_t)
        self.s_total = self._fila_stats(ms, 3, t("total"), text_t)
        self.s_temps = self._fila_stats(ms, 4, t("temps"), text_t)
        self.s_prox = self._fila_stats(ms, 5, t("propera_venda"), text_t)
        self.ms_botons = ms_botons = tk.Frame(ms, bg=TARGETA)
        ms_botons.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.b_s_pausa = tk.Button(ms_botons, text=t("pausa"), command=self.pausa_shop, padx=8, **BOTO)
        self.b_s_pausa.pack(side="left", padx=(0, 6))
        tk.Button(ms_botons, text=t("reinicia"), command=self.reinicia_shop, padx=8, **BOTO).pack(side="left")

        self.avis_compacte = tk.Label(f, anchor="w", justify="left", wraplength=200,
                                      bg=FONS, fg=VERMELL_TEXT, font=f_petit)

        self.marc_controls = mc = tk.Frame(f, bg=FONS)
        mc.columnconfigure(1, weight=1)
        mc.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Frame(mc, bg=VORA, height=1).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        marc_perfils = tk.Frame(mc, bg=FONS)
        self.b_perfil_minar = tk.Button(marc_perfils, text=t("perfil_minar"),
                                        command=lambda: self.aplica_perfil("minar"), padx=8, bd=0, **BOTO)
        self.b_perfil_minar.pack(side="left", padx=(0, 2))
        self.b_perfil_pegar = tk.Button(marc_perfils, text=t("perfil_pegar"),
                                        command=lambda: self.aplica_perfil("pegar"), padx=8, bd=0, **BOTO)
        self.b_perfil_pegar.pack(side="left")
        tk.Label(mc, text=t("perfil"), anchor="w", **TEXT).grid(row=1, column=0, sticky="w", padx=(0, 16), pady=2)
        marc_perfils.grid(row=1, column=1, sticky="e", pady=2)
        self.b_vk = self.fila(mc, 2, t("tecla_act"),
                              lambda pare: tk.Button(pare, command=lambda: self.canvia("vk"), padx=10, **BOTO))
        self.fila(mc, 3, t("mode"), lambda pare: Opcions(pare, (("mantenir", t("mantenir")), ("commutar", t("toggle"))),
                                                          c.mode, lambda v: self.posa("mode", v)))
        self.o_com_clica = self.fila(mc, 4, t("com_clica"), lambda pare: Opcions(
            pare, ((False, t("clics")), (True, t("mantingut"))), c.mantingut, lambda v: self.posa("mantingut", v)))
        self.l_shop = tk.Label(mc, text=t("shop_toggle"), anchor="w", **TEXT)
        self.o_shop = Opcions(mc, ((False, t("no")), (True, t("si"))), c.shop_actiu,
                              lambda v: self.posa("shop_actiu", v))
        self.l_enc = tk.Label(mc, text=t("enc_toggle"), anchor="w", **TEXT)
        self.o_enc = Opcions(mc, ((False, t("no")), (True, t("si"))), c.enc_actiu,
                             lambda v: self.posa("enc_actiu", v))
        self.l_vert = tk.Label(mc, text=t("vert_toggle"), anchor="w", **TEXT)
        self.o_vert = Opcions(mc, ((False, t("no")), (True, t("si"))), c.vertical_actiu,
                              lambda v: self.posa("vertical_actiu", v))
        self.b_shop_ara = tk.Button(mc, command=c.demana_shop, padx=10, pady=3, **BOTO)
        self.b_shop_ara.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.avis = tk.Label(mc, anchor="w", justify="left", wraplength=330, **PETIT)
        self.avis.grid(row=8, column=0, columnspan=2, sticky="w", pady=(8, 0))
        baix = tk.Frame(mc, bg=FONS)
        baix.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        tk.Button(baix, text=t("ajuda"), width=9, **BOTO,
                  command=lambda: messagebox.showinfo(t("ajuda_titol"), t("ajuda_text"), parent=f)).pack(side="left")
        signa = tk.Label(baix, text="Developed by Vlarac", cursor="hand2",
                         bg=FONS, fg=SIGNA_FG, font=f_signa)
        signa.pack(side="right")
        signa.bind("<Button-1>", lambda _: webbrowser.open("https://github.com/Vlarac03"))
        self.stop = tk.Button(mc, text="⏹ STOP", command=c.atura, relief="flat", fg="#ffffff",
                              font=f_boto_gran, pady=4, cursor="hand2")
        self.stop.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        self.cps = self.fila(aj, 0, t("cps"), lambda pare: tk.Entry(pare, **CAMP))
        self.limit = self.fila(aj, 1, t("limit"), lambda pare: tk.Entry(pare, **CAMP))
        self.fila(aj, 2, t("que_clica"), lambda pare: Opcions(
            pare, (("esquerre", t("esquerre")), ("mig", t("mig")), ("dret", t("dret")), ("tecla", t("tecla"))),
            c.boto, lambda v: self.posa("boto", v)))
        self.l_vk_clic = tk.Label(aj, text=t("tecla_prem"), anchor="w", **TEXT)
        self.b_vk_clic = tk.Button(aj, command=lambda: self.canvia("vk_clic"), padx=10, **BOTO)
        self.fila(aj, 4, t("on_clica"), lambda pare: Opcions(pare, (("tot", t("tot")), ("joc", t("joc"))),
                                                               c.on, lambda v: self.posa("on", v)))
        self.l_eina = tk.Label(aj, text=t("casella"), anchor="w", **TEXT)
        self.casella = tk.Entry(aj, **CAMP)
        tk.Frame(aj, bg=VORA, height=1).grid(row=9, column=0, columnspan=2, sticky="ew", pady=8)
        marc_shop = tk.Frame(aj, bg=FONS)
        self.shop_min = tk.Entry(marc_shop, **{**CAMP, "width": 5})
        self.shop_max = tk.Entry(marc_shop, **{**CAMP, "width": 5})
        self.shop_min.pack(side="left")
        tk.Label(marc_shop, text=t("a"), **TEXT).pack(side="left", padx=4)
        self.shop_max.pack(side="left")
        tk.Label(marc_shop, text="min", **TEXT).pack(side="left", padx=(6, 0))
        tk.Label(aj, text=t("shop_rang"), anchor="w", **TEXT).grid(row=10, column=0, sticky="w", padx=(0, 16), pady=2)
        marc_shop.grid(row=10, column=1, sticky="e", pady=2)
        self.b_vk_shop = self.fila(aj, 11, t("tecla_shop"),
                                   lambda pare: tk.Button(pare, command=lambda: self.canvia("vk_shop"), padx=10, **BOTO))
        marc_vg = tk.Frame(aj, bg=FONS)
        self.vert_graus = tk.Entry(marc_vg, **{**CAMP, "width": 5})
        self.vert_graus.pack(side="left")
        tk.Label(marc_vg, text="°", **TEXT).pack(side="left", padx=(6, 0))
        tk.Label(aj, text=t("vert_graus"), anchor="w", **TEXT).grid(row=12, column=0, sticky="w", padx=(0, 16), pady=2)
        marc_vg.grid(row=12, column=1, sticky="e", pady=2)
        marc_vv = tk.Frame(aj, bg=FONS)
        self.vert_vel = tk.Entry(marc_vv, **{**CAMP, "width": 5})
        self.vert_vel.pack(side="left")
        tk.Label(marc_vv, text=t("cicles_s"), **TEXT).pack(side="left", padx=(6, 0))
        tk.Label(aj, text=t("vert_vel"), anchor="w", **TEXT).grid(row=13, column=0, sticky="w", padx=(0, 16), pady=2)
        marc_vv.grid(row=13, column=1, sticky="e", pady=2)
        marc_vl = tk.Frame(aj, bg=FONS)
        self.vert_lenta_cada = tk.Entry(marc_vl, **{**CAMP, "width": 5})
        self.vert_lenta_dur = tk.Entry(marc_vl, **{**CAMP, "width": 5})
        self.vert_lenta_cada.pack(side="left")
        tk.Label(marc_vl, text="s /", **TEXT).pack(side="left", padx=4)
        self.vert_lenta_dur.pack(side="left")
        tk.Label(marc_vl, text="s", **TEXT).pack(side="left", padx=(4, 0))
        tk.Label(aj, text=t("vert_lenta"), anchor="w", **TEXT).grid(row=14, column=0, sticky="w", padx=(0, 16), pady=2)
        marc_vl.grid(row=14, column=1, sticky="e", pady=2)
        self.fila(aj, 15, t("enc_nivell"), lambda pare: Opcions(
            pare, [(n, str(n)) for n in accions.NIVELLS_LLIBRE], c.enc_nivell,
            lambda v: self.posa("enc_nivell", v)))
        tk.Label(aj, text=t("enc_tipus"), anchor="nw", **TEXT).grid(row=16, column=0, sticky="nw", padx=(0, 16), pady=4)
        marc_tipus = tk.Frame(aj, bg=FONS)
        marc_tipus.grid(row=16, column=1, sticky="e", pady=2)
        self.b_tipus = {}
        for idx, tip in enumerate(accions.TIPUS_LLIBRE):
            b = tk.Button(marc_tipus, text=t("llibre_" + tip), command=lambda tp=tip: self.tria_tipus(tp),
                          padx=6, width=8, bd=0, **BOTO)
            b.grid(row=idx // 4, column=idx % 4, padx=(0, 2), pady=(0, 2))
            self.b_tipus[tip] = b
        self._pinta_tipus()
        for camp in (self.cps, self.limit, self.casella, self.shop_min, self.shop_max,
                     self.vert_graus, self.vert_vel, self.vert_lenta_cada, self.vert_lenta_dur):
            camp.bind("<KeyRelease>", lambda _: self.desa())
            camp.bind("<FocusOut>", lambda _: self.mostra_camps())
        self.mostra_camps()
        self.pinta()

    def _fila_stats(self, marc, r, text, estil):
        lbl = tk.Label(marc, text=text, anchor="w", **estil)
        lbl.grid(row=r, column=0, sticky="w", padx=(0, 16), pady=1)
        self._etiquetes_stats.append(lbl)
        w = tk.Label(marc, anchor="e", **estil)
        w.grid(row=r, column=1, sticky="e", pady=1)
        return w

    def fila(self, marc, r, text, fer):
        tk.Label(marc, text=text, anchor="w", **TEXT).grid(row=r, column=0, sticky="w", padx=(0, 16), pady=2)
        w = fer(marc)
        w.grid(row=r, column=1, sticky="e", pady=2)
        return w

    def ajusta_espai(self, px, py, gap):
        self._gap = gap
        self.marc_stats.configure(padx=px, pady=py)
        for lbl in self._etiquetes_stats:
            lbl.grid_configure(padx=(0, gap))

    def posa_compacte(self, actiu):
        self.compacte = bool(actiu)
        if self.compacte:
            self.marc_controls.grid_remove()
            self.ms_botons.grid_remove()
        else:
            self._ultim_avis_c = ""
            self.avis_compacte.grid_remove()
            self.marc_controls.grid(row=2, column=0, columnspan=2, sticky="ew")
            self.ms_botons.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))

    def aplica_perfil(self, nom):
        """Aplica amb un clic el paquet de Minar o de Pegar."""
        c = self.c
        if nom == "minar":
            c.mantingut = True
            c.shop_actiu = True
            c.vertical_actiu = True
            c.enc_actiu = False
            if c.prox_shop <= 0:
                c.prox_shop = time.time() + random.uniform(c.shop_min * 60, c.shop_max * 60)
        elif nom == "pegar":
            c.mantingut = False
            c.enc_actiu = True
            c.shop_actiu = False
            c.vertical_actiu = False
            c.prox_xp = time.time() + 1.0
        else:
            return
        for opt, val in ((self.o_com_clica, c.mantingut), (self.o_shop, c.shop_actiu),
                         (self.o_vert, c.vertical_actiu), (self.o_enc, c.enc_actiu)):
            opt.valor = val
            opt.pinta()
        c.desa_config()
        self.pinta(reprogramar=False)
        if self.on_mode_change:
            self.on_mode_change()

    def posa(self, nom, valor):
        setattr(self.c, nom, valor)
        if nom == "shop_actiu" and valor and self.c.prox_shop <= 0:
            self.c.prox_shop = time.time() + random.uniform(self.c.shop_min * 60, self.c.shop_max * 60)
        elif nom == "enc_actiu" and valor:
            self.c.prox_xp = time.time() + 1.0
        self.c.desa_config()
        if nom == "mantingut" and self.on_mode_change:
            self.pinta(reprogramar=False)
            self.on_mode_change()

    def tria_tipus(self, tipus):
        self.posa("enc_tipus", tipus)
        self._pinta_tipus()

    def _pinta_tipus(self):
        for tip, b in self.b_tipus.items():
            triat = tip == self.c.enc_tipus
            b.config(bg=VERD if triat else BOTO_BG, fg="#ffffff" if triat else "#b0b8c1",
                     activebackground=VERD_HOVER if triat else BOTO_HOVER)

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
            a = float(self.shop_min.get().replace(",", "."))
            b = float(self.shop_max.get().replace(",", "."))
            if 0.1 <= a <= b <= 120:
                self.c.shop_min, self.c.shop_max = a, b
        except ValueError:
            pass
        try:
            g = float(self.vert_graus.get().replace(",", "."))
            if 5 <= g <= 180:
                self.c.vertical_graus = g
        except ValueError:
            pass
        try:
            v = float(self.vert_vel.get().replace(",", "."))
            if 0.1 <= v <= 20.0:
                self.c.vertical_vel = v
        except ValueError:
            pass
        try:
            lc = float(self.vert_lenta_cada.get().replace(",", "."))
            if lc == 0 or 3 <= lc <= 300:
                self.c.vertical_lenta_cada = lc
        except ValueError:
            pass
        try:
            ld = float(self.vert_lenta_dur.get().replace(",", "."))
            if 1.0 <= ld <= 15.0:
                self.c.vertical_lenta_dur = ld
        except ValueError:
            pass
        self.c.desa_config()

    def mostra_camps(self):
        """En sortir del camp, hi deixa el valor que es fa servir de veritat."""
        for camp, valor in ((self.cps, f"{self.c.cps:g}"), (self.limit, str(self.c.limit)),
                            (self.casella, str(self.c.fixa or "auto")),
                            (self.shop_min, f"{self.c.shop_min:g}"), (self.shop_max, f"{self.c.shop_max:g}"),
                            (self.vert_graus, f"{self.c.vertical_graus:g}"),
                            (self.vert_vel, f"{self.c.vertical_vel:g}"),
                            (self.vert_lenta_cada, f"{self.c.vertical_lenta_cada:g}"),
                            (self.vert_lenta_dur, f"{self.c.vertical_lenta_dur:g}")):
            camp.delete(0, "end")
            camp.insert(0, valor)

    def canvia(self, quina):
        """Espera la tecla nova (a qualsevol finestra; el fil del clicker la detecta)."""
        self.c.atura("canvi de tecla")
        self.canviant = quina
        self.c.capta_ratoli = quina in ("vk", "vk_shop")   # la tecla que prem el clicker ha de ser del teclat
        self.c.capta = lambda vk: self.tecla_nova(quina, vk)

    def tecla_nova(self, quina, vk):    # crida-la des del fil del clicker
        if vk is not None:
            setattr(self.c, quina, vk)
            self.c.desa_config()
        self.canviant = None

    def pausa_shop(self):
        if self.shop_stats:
            pausat = self.shop_stats.pausa(time.time())
            self.b_s_pausa.config(text=t("continua") if pausat else t("pausa"))

    def reinicia_shop(self):
        if self.shop_stats:
            self.shop_stats.reinicia()
            self.b_s_pausa.config(text=t("pausa"))

    def pinta(self, reprogramar=True):
        c = self.c
        if c.clicant:
            self.estat.config(text=t("premut") if c.mantingut else t("clicant"), fg=VERD_TEXT)
            self.stop.config(state="normal", bg=VERMELL, activebackground=VERMELL_HOVER)
        else:
            self.estat.config(text=t("aturat"), fg=TEXT_SUAU)
            self.stop.config(state="disabled", bg=BOTO_BG)
        # només toca el grid quan canvia la disposició (evita redibuixos innecessaris 10 cops/s)
        layout = (bool(c.mantingut), bool(self.shop_stats), bool(pesca.PROTEGIR), c.boto == "tecla")
        if layout != self._ultim_layout:
            self._ultim_layout = layout
            if c.mantingut and self.shop_stats:
                self.l_clics.grid_remove()
                self.clics.grid_remove()
                self.l_ara.grid_remove()
                self.ara.grid_remove()
                self.marc_shop_stats.grid(row=1, rowspan=2, column=0, columnspan=2, sticky="ew")
            else:
                self.marc_shop_stats.grid_remove()
                self.l_clics.grid(row=1, column=0, sticky="w", padx=(0, self._gap), pady=1)
                self.clics.grid(row=1, column=1, sticky="e", pady=1)
                self.l_ara.grid(row=2, column=0, sticky="w", padx=(0, self._gap), pady=1)
                self.ara.grid(row=2, column=1, sticky="e", pady=1)
            for etiqueta, camp, r, veure in ((self.l_eina, self.casella, 8, pesca.PROTEGIR),
                                             (self.l_vk_clic, self.b_vk_clic, 3, c.boto == "tecla")):
                if veure:
                    etiqueta.grid(row=r, column=0, sticky="w", padx=(0, 16), pady=2)
                    camp.grid(row=r, column=1, sticky="e", pady=2)
                else:
                    etiqueta.grid_remove()
                    camp.grid_remove()
            for etiqueta, camp, r, veure in ((self.l_shop, self.o_shop, 5, c.mantingut),
                                             (self.l_enc, self.o_enc, 5, not c.mantingut),
                                             (self.l_vert, self.o_vert, 6, c.mantingut)):
                if veure:
                    etiqueta.grid(row=r, column=0, sticky="w", padx=(0, 16), pady=2)
                    camp.grid(row=r, column=1, sticky="e", pady=2)
                else:
                    etiqueta.grid_remove()
                    camp.grid_remove()
        self.xips.config(text=xips_proteccio())
        minar_on = c.mantingut and c.shop_actiu and c.vertical_actiu and not c.enc_actiu
        pegar_on = (not c.mantingut) and c.enc_actiu and not c.shop_actiu and not c.vertical_actiu
        for b, on in ((self.b_perfil_minar, minar_on), (self.b_perfil_pegar, pegar_on)):
            b.config(bg=VERD if on else BOTO_BG, fg="#ffffff" if on else "#b0b8c1",
                     activebackground=VERD_HOVER if on else BOTO_HOVER)
        if c.mantingut and self.shop_stats:
            r = self.shop_stats.resum(time.time())
            fmt = self.fmt_diners
            self.s_hora.config(text=t("per_hora", d=fmt(r["hora"])))
            self.s_venda.config(text=fmt(r["venda"]))
            self.s_ultima.config(text=fmt(self.shop_stats.ultima) if self.shop_stats.vendes else "—")
            self.s_total.config(text=t("vendes", d=fmt(self.shop_stats.total), n=self.shop_stats.vendes))
            self.s_temps.config(text=format_temps(r["minuts"]))
            self.s_prox.config(text=format_compte(c.prox_shop - time.time())
                               if (c.clicant and c.shop_actiu and c.prox_shop > 0) else "—")
        else:
            self.clics.config(text="—" if c.mantingut else f"{c.clics}" + (f" / {c.limit}" if c.limit else ""))
            self.ara.config(text="—" if c.mantingut else str(c.per_segon()))
        self.b_vk.config(text=t("prem") if self.canviant == "vk" else nom_tecla(c.vk))
        self.b_vk_clic.config(text=t("prem") if self.canviant == "vk_clic" else nom_tecla(c.vk_clic))
        self.b_vk_shop.config(text=t("prem") if self.canviant == "vk_shop" else nom_tecla(c.vk_shop))
        self.b_shop_ara.config(text=t("aturant") if c._macro_actiu else t("vendre_ara", k=nom_tecla(c.vk_shop)))
        mateix = c.on == "tot" and c.vk == (c.vk_clic if c.boto == "tecla" else CLIC_VK[c.boto])
        k = nom_tecla(c.vk)
        if c.error:
            text = c.error
        elif self.canviant:
            text = t("prem_nova")
        elif mateix:
            text = t("mateixa")
        elif c.mantingut:
            text = t("mante_mantingut" if c.mode == "mantenir" else "toggle_mantingut", k=k)
        elif c.mode == "mantenir":
            text = t("mante_joc" if c.on == "joc" else "mante_cursor", k=k)
        else:
            text = t("toggle_clics", k=k)
        if c.clicant and pesca.PROTEGIR and c.vista:   # perquè es vegi que la protecció funciona
            text = t("vigilant_eina", n=c.vista) + text
        if c.msg_gana and pesca.MENJAR:
            text += "\n" + ("⚠ " if c.msg_gana == c.gana.avis else "") + c.msg_gana
        if c.msg_accio:
            text += "\n" + c.msg_accio
        self.avis.config(text=text)
        urgent = c.error or (("⚠ " + c.msg_gana) if (c.msg_gana and c.msg_gana == c.gana.avis and pesca.MENJAR)
                             else (c.msg_accio if c.msg_accio in (t("shop_fallat"), t("enc_fallat")) else ""))
        mostrar = urgent if self.compacte else ""
        if mostrar != self._ultim_avis_c:
            self._ultim_avis_c = mostrar
            if mostrar:
                self.avis_compacte.config(text="⚠ " + mostrar if not mostrar.startswith("⚠") else mostrar)
                self.avis_compacte.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))
            else:
                self.avis_compacte.grid_remove()
        if reprogramar:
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
