"""Registre del que fa l'app (per saber per què s'ha parat), a %APPDATA%\\MinecraftGadgets\\registre.log."""
import atexit
import logging
import os
import platform
import sys
import threading
from logging.handlers import RotatingFileHandler

CARPETA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "MinecraftGadgets")
CAMI = os.path.join(CARPETA, "registre.log")
log = logging.getLogger("gadgets")
log.setLevel(logging.INFO)


def obre(versio):
    """Comença a escriure el registre. Ho fa només l'app: sense cridar-la, log.info no fa res."""
    try:
        os.makedirs(CARPETA, exist_ok=True)
        fitxer = RotatingFileHandler(CAMI, maxBytes=300_000, backupCount=1, encoding="utf-8")
    except OSError:
        return                       # no es pot escriure: l'app funciona igual
    fitxer.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%d/%m %H:%M:%S"))
    log.addHandler(fitxer)
    # amb --noconsole, l'error d'un fil moriria en silenci: que quedi escrit
    sys.excepthook = lambda *e: log.error("ERROR no previst", exc_info=e)
    threading.excepthook = lambda a: log.error("ERROR en un fil",
                                               exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    log.info("--- Minecraft Gadgets v%s · Windows %s ---", versio, platform.version())
    atexit.register(log.info, "App tancada")


def text(linies=300):
    """Les últimes línies del registre (el fitxer anterior inclòs), per enganxar-les o desar-les."""
    totes = []
    for cami in (CAMI + ".1", CAMI):
        try:
            with open(cami, encoding="utf-8", errors="replace") as f:
                totes += f.readlines()
        except OSError:
            pass
    return "".join(totes[-linies:])
