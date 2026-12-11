"""Actualització de l'exe des de la darrera release de GitHub (botó de «⚙ Ajustos»).

Només canvia MinecraftGadgets.exe: els ajustos (carpeta MinecraftGadgets d'APPDATA) no es toquen.
Prova sense finestra:  python actualitza.py   (diu si hi ha una versió nova)
"""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request

from textos import t

VERSION = "2.10.1"   # a pujar a cada release (ha de coincidir amb l'etiqueta de GitHub, sense la «v»)
REPO = "Vlarac03/MinecraftGadgets"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
EXE = "MinecraftGadgets.exe"


def numeros(versio):
    """'v2.10.1' -> (2, 10, 1), per comparar bé 2.10 amb 2.9."""
    return tuple(int(x) for x in versio.lstrip("v").split("."))


def versio_nova():
    """(versio, url, sha256) de la darrera release si és més nova que aquesta; None si ja la tens."""
    peticio = urllib.request.Request(API, headers={"User-Agent": "MinecraftGadgets"})
    with urllib.request.urlopen(peticio, timeout=15) as r:
        dades = json.load(r)
    tag = dades["tag_name"].lstrip("v")
    if numeros(tag) <= numeros(VERSION):
        return None
    for a in dades["assets"]:
        if a["name"] == EXE:
            return tag, a["browser_download_url"], (a.get("digest") or "").removeprefix("sha256:")
    raise ValueError(t("sense_exe", v=tag, exe=EXE))


def baixa(url, desti, sha256=""):
    """Baixa l'exe a «desti» i comprova que és el que GitHub diu (si dona el SHA-256)."""
    if not url.startswith(f"https://github.com/{REPO}/releases/download/"):
        raise ValueError(t("adreca"))
    resum = hashlib.sha256()
    peticio = urllib.request.Request(url, headers={"User-Agent": "MinecraftGadgets"})
    try:
        with urllib.request.urlopen(peticio, timeout=30) as r, open(desti, "wb") as f:
            while bloc := r.read(1 << 20):
                f.write(bloc)
                resum.update(bloc)
        if sha256 and resum.hexdigest() != sha256:
            raise ValueError(t("sha"))
    except BaseException:
        if os.path.exists(desti):
            os.remove(desti)         # una baixada tallada o dolenta no es queda a la carpeta
        raise


def canvia_exe(nou, actual):
    """Posa «nou» al lloc d'«actual». Windows deixa canviar el nom d'un exe en marxa, no esborrar-lo:
    l'antic queda com «.old» i s'esborra a la propera execució (neteja)."""
    vell = actual + ".old"
    if os.path.exists(vell):
        os.remove(vell)
    os.replace(actual, vell)
    try:
        os.replace(nou, actual)
    except OSError:
        os.replace(vell, actual)   # que no es quedi sense exe
        raise


def instala(url, sha256=""):
    """Baixa la versió nova, la posa al lloc de l'exe en marxa i l'engega. Només amb l'exe (no amb python)."""
    if not getattr(sys, "frozen", False):
        raise ValueError(t("nomes_exe"))
    actual = sys.executable
    nou = actual + ".new"
    baixa(url, nou, sha256)
    canvia_exe(nou, actual)
    reobre()


def reobre():
    """Engega una altra instància de l'app (l'exe o, sense exe, python amb el mateix script)."""
    ordre = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(sys.argv[0])]
    # l'exe nou no ha d'heretar les variables de l'exe antic (el PyInstaller hi desa la seva carpeta temporal)
    entorn = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEIPASS2"))}
    entorn["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen(ordre, env=entorn, close_fds=True, creationflags=0x00000008 | 0x00000200)


def neteja():
    """Esborra l'exe antic que va deixar l'última actualització (i una baixada a mitges, si n'hi ha)."""
    if getattr(sys, "frozen", False):
        for resta in (".old", ".new"):
            try:
                os.remove(sys.executable + resta)
            except OSError:
                pass


if __name__ == "__main__":
    n = versio_nova()
    print(f"Versió {VERSION}: " + (f"hi ha la {n[0]}" if n else "ja és l'última"))
