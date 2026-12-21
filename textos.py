"""Textos de l'app en català, castellà i anglès. t("clau", nom=valor) torna el de l'idioma triat.

L'idioma es desa a config.json («IDIOMA»); si no n'hi ha, el de Windows (català, castellà o, si no, anglès).
"""
import ctypes
import json
import os

from registre import CARPETA

IDIOMES = ("ca", "es", "en")
NOMS = {"ca": "Català", "es": "Español", "en": "English"}


def idioma_windows():
    llengua = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF   # idioma principal
    return {0x03: "ca", 0x0A: "es"}.get(llengua, "en")


def idioma_desat():
    try:
        with open(os.path.join(CARPETA, "config.json"), encoding="utf-8") as f:
            triat = json.load(f).get("IDIOMA")
    except (OSError, ValueError, AttributeError):
        triat = None
    return triat if triat in IDIOMES else idioma_windows()


IDIOMA = idioma_desat()


def t(clau, **valors):
    text = TEXTOS[clau][IDIOMES.index(IDIOMA)]
    return text.format(**valors) if valors else text


TEXTOS = {
    # pestanyes
    "pesca": ("Pesca", "Pesca", "Fishing"),
    "clicker": ("Clicker", "Clicker", "Clicker"),
    "ajustos": ("⚙ Ajustos", "⚙ Ajustes", "⚙ Settings"),
    "general": ("General", "General", "General"),
    "antiafk": ("Anti-AFK", "Anti-AFK", "Anti-AFK"),

    # tauler de diners
    "per_hora": ("{d} / hora", "{d} / hora", "{d} / hour"),
    "minut": ("Diners/minut", "Dinero/minuto", "Money/minute"),
    "peix": ("Diners/peix", "Dinero/pez", "Money/fish"),
    "per_venda": ("Diners/venda", "Dinero/venta", "Money/sale"),
    "total": ("Total venut", "Total vendido", "Total sold"),
    "peixos": ("Peixos pescats / venuts", "Peces pescados / vendidos", "Fish caught / sold"),
    "ultima": ("Última venda", "Última venta", "Last sale"),
    "temps": ("Temps", "Tiempo", "Time"),
    "vendes": ("{d} ({n} vendes)", "{d} ({n} ventas)", "{d} ({n} sales)"),
    "venda": ("{n} peixos per {d}", "{n} peces por {d}", "{n} fish for {d}"),
    "pausa": ("⏸ Pausa", "⏸ Pausa", "⏸ Pause"),
    "continua": ("▶ Continua", "▶ Continuar", "▶ Resume"),
    "reinicia": ("Reinicia", "Reiniciar", "Reset"),
    "en_pausa": ("En pausa: no compta peixos, vendes ni temps.", "En pausa: no cuenta peces, ventas ni tiempo.",
                 "Paused: fish, sales and time are not counted."),
    "sense_log": ("No trobo el registre del joc (latest.log). És obert?",
                  "No encuentro el registro del juego (latest.log). ¿Está abierto?",
                  "Can't find the game log (latest.log). Is the game open?"),
    "llegint": ("Llegint: {inst} · {usuari}", "Leyendo: {inst} · {usuari}", "Reading: {inst} · {usuari}"),
    "usuari": ("usuari ?", "usuario ?", "user ?"),
    "esperant_xat": ("Esperant missatges de pesca al xat (només entén els del servidor diosesmc).",
                     "Esperando mensajes de pesca en el chat (solo entiende los del servidor diosesmc).",
                     "Waiting for fishing messages in chat (only the diosesmc server's are understood)."),
    "aturant": ("Aturant…", "Deteniendo…", "Stopping…"),
    "atura_pesca": ("⏹ Atura la pesca ({k})", "⏹ Detener la pesca ({k})", "⏹ Stop fishing ({k})"),
    "activa_pesca": ("▶ Activa la pesca ({k})", "▶ Activar la pesca ({k})", "▶ Start fishing ({k})"),
    "pesca_aturada_inici": ("Pesca automàtica aturada.", "Pesca automática detenida.", "Auto fishing stopped."),
    "error_pesca": ("Error a la pesca: {e}", "Error en la pesca: {e}", "Fishing error: {e}"),
    "atura_clicker": ("Atura el clicker abans d'engegar la pesca.", "Detén el clicker antes de activar la pesca.",
                      "Stop the clicker before starting fishing."),

    # pesca.py
    "sense_joc": ("No trobo la finestra del joc Minecraft. És obert?",
                  "No encuentro la ventana de Minecraft. ¿Está abierto?",
                  "Can't find the Minecraft window. Is it open?"),
    "restauro": ("El joc estava minimitzat: l'he tornat a obrir darrere de les altres finestres.",
                 "El juego estaba minimizado: lo he vuelto a abrir detrás de las demás ventanas.",
                 "The game was minimised: it has been restored behind the other windows."),
    "minimitzat": ("El joc està minimitzat: restaura'l. Pot estar tapat per altres finestres o a l'altra "
                   "pantalla, però no minimitzat.",
                   "El juego está minimizado: restáuralo. Puede estar tapado por otras ventanas o en la otra "
                   "pantalla, pero no minimizado.",
                   "The game is minimised: restore it. It can be covered by other windows or on another "
                   "screen, but not minimised."),
    "fes_aixo": ("Fes això:\n1. Tanca menús, inventari i xat.\n2. La barra d'objectes s'ha de veure (F1 l'amaga).\n"
                 "3. Al joc, Opcions > Vídeo > Escala de la interfície: el mateix número que a ⚙ Ajustos > "
                 "General (ara {e}).\n4. Finestra maximitzada o pantalla completa (F11).",
                 "Haz esto:\n1. Cierra menús, inventario y chat.\n2. La barra de objetos se tiene que ver (F1 la "
                 "oculta).\n3. En el juego, Opciones > Gráficos > Escala de interfaz: el mismo número que en "
                 "⚙ Ajustes > General (ahora {e}).\n4. Ventana maximizada o pantalla completa (F11).",
                 "Do this:\n1. Close menus, inventory and chat.\n2. The hotbar must be visible (F1 hides it).\n"
                 "3. In game, Options > Video > GUI Scale: the same number as in ⚙ Settings > General "
                 "(now {e}).\n4. Maximised window or full screen (F11)."),
    "no_capturo": ("No puc capturar la finestra del joc: posa-la en mode finestra maximitzada.",
                   "No puedo capturar la ventana del juego: ponla en modo ventana maximizada.",
                   "Can't capture the game window: put it in maximised window mode."),
    "canya_vermella": ("Pesca aturada: la canya (casella {n}) és a punt de trencar-se.",
                       "Pesca detenida: la caña (casilla {n}) está a punto de romperse.",
                       "Fishing stopped: the rod (slot {n}) is about to break."),
    "canya_no_la_veig": ("Pesca aturada per no trencar la canya: no la veig. ",
                         "Pesca detenida para no romper la caña: no la veo. ",
                         "Fishing stopped to avoid breaking the rod: it can't be seen. "),
    "pescant": ("Pescant.", "Pescando.", "Fishing."),
    "sense_suro": ("No veig el suro: mira l'aigua més de prop. Torno a provar.",
                   "No veo el corcho: mira el agua más de cerca. Vuelvo a probar.",
                   "Can't see the bobber: look at the water from closer. Trying again."),
    "4_fallades": ("4 llançaments sense veure el suro: mira l'aigua de prop, amb el suro al mig de la pantalla.",
                   "4 lanzamientos sin ver el corcho: mira el agua de cerca, con el corcho en el centro de la "
                   "pantalla.",
                   "4 casts without seeing the bobber: look at the water from close, with the bobber in the "
                   "middle of the screen."),
    "pesca_aturada": ("Pesca aturada.", "Pesca detenida.", "Fishing stopped."),
    "no_recollit": ("El suro segueix a l'aigua (no era picada): continuo esperant.",
                    "El corcho sigue en el agua (no era picada): sigo esperando.",
                    "The bobber is still in the water (not a bite): still waiting."),
    "peix_n": ("Peix {n} (reacció {ms} ms)", "Pez {n} (reacción {ms} ms)", "Fish {n} (reaction {ms} ms)"),
    "vigilant_canya": (" · vigilant la canya", " · vigilando la caña", " · watching the rod"),

    # ajustos de pesca
    "rang_CAMERA": ("Cercle de càmera", "Círculo de cámara", "Camera circle"),
    "rang_PAS": ("Pas A/D", "Paso A/D", "A/D step"),
    "rang_VENDA": ("Venda (/pesca sellall)", "Venta (/pesca sellall)", "Sell (/pesca sellall)"),
    "a": ("a", "a", "to"),
    "esperar": ("Càmera i pas: esperar {s} s sense que toquis\nel ratolí ni el teclat",
                "Cámara y paso: esperar {s} s sin que toques\nel ratón ni el teclado",
                "Camera and step: wait until the mouse and\nkeyboard have been idle for {s} s"),
    "atzar": ("Cada vegada tria un temps a l'atzar dins del rang. Sense esperar,\nla càmera i el pas es fan "
              "encara que estiguis fent servir el ratolí.",
              "Cada vez elige un tiempo al azar dentro del rango. Sin esperar,\nla cámara y el paso se hacen "
              "aunque estés usando el ratón.",
              "Each time a random time within the range is picked. Without waiting,\ncamera and step happen "
              "even while you are using the mouse."),
    "no_numero": ("Hi ha algun valor que no és un número.", "Algún valor no es un número.",
                  "Some value is not a number."),
    "minim_maxim": ("El mínim ha de ser més petit que el màxim (i més d'1 s).",
                    "El mínimo debe ser menor que el máximo (y más de 1 s).",
                    "The minimum must be lower than the maximum (and over 1 s)."),
    "desat": ("Desat.", "Guardado.", "Saved."),
    "protegir_eina": ("Parar abans que l'eina es trenqui", "Parar antes de que la herramienta se rompa",
                      "Stop before the tool breaks"),
    "mogut_ajust": ("Si em mouen, parar i passar a la casella", "Si me mueven, parar y pasar a la casilla",
                    "If I get moved, stop and switch to slot"),
    "mogut": ("Aturat: t'han mogut (teletransport o empenta). He passat a la casella {n}.",
              "Detenido: te han movido (teletransporte o empujón). He pasado a la casilla {n}.",
              "Stopped: you were moved (teleport or push). Switched to slot {n}."),
    "mogut_sense_casella": ("Aturat: t'han mogut (teletransport o empenta).",
                            "Detenido: te han movido (teletransporte o empujón).",
                            "Stopped: you were moved (teleport or push)."),
    "mogut_avis": ("T'han mogut (teletransport o empenta).",
                   "Te han movido (teletransporte o empujón).",
                   "You were moved (teleport or push)."),
    "servidor_canviat": ("Aturat: el servidor s'ha reiniciat o t'ha desconnectat.",
                         "Detenido: el servidor se ha reiniciado o te ha desconectado.",
                         "Stopped: the server restarted or disconnected you."),
    "shop_aturat": ("Aturat: /shop ha fallat 2 vegades seguides (servidor reiniciat o zona AFK?).",
                    "Detenido: /shop ha fallado 2 veces seguidas (¿servidor reiniciado o zona AFK?).",
                    "Stopped: /shop failed twice in a row (server restarted or AFK zone?)."),
    "avisos": ("Avisos", "Avisos", "Alerts"),
    "avis_pegat": ("Si em peguen", "Si me pegan", "If I get hit"),
    "avis_jugador": ("Si apareix un jugador", "Si aparece un jugador", "If a player shows up"),
    "avis_mogut": ("Si em mouen", "Si me mueven", "If I get moved"),
    "avis_eina": ("Si l'eina es trenca", "Si la herramienta se rompe", "If the tool breaks"),
    "avis_menjar": ("Si falla el menjar", "Si falla la comida", "If eating fails"),
    "avis_parat": ("Si para per un altre motiu", "Si para por otro motivo", "If it stops for another reason"),
    "boto_parar": ("Parar", "Parar", "Stop"),
    "boto_girar": ("Girar-me", "Girarme", "Turn"),
    "boto_so": ("So", "Sonido", "Sound"),
    "boto_avis": ("Notificació", "Notificación", "Notification"),
    "avisos_nota": ("Verd = activat. Val per a la pesca i el clicker. Cada avís pot parar, fer so i enviar notificació "
                    "(l'últim és per quan ja ha parat sol). «Girar-me» fa mitja volta. Un jugador compta quan apareix "
                    "el seu nom (blanc o gris) a la vista; els que ja hi eren en engegar, no. La casella on canviar "
                    "en «Si em mouen» es tria a General.",
                    "Verde = activado. Vale para la pesca y el clicker. Cada aviso puede parar, hacer sonido y enviar "
                    "notificación (el último es para cuando ya ha parado solo). «Girarme» da media vuelta. Un jugador "
                    "cuenta cuando aparece su nombre (blanco o gris) a la vista; los que ya estaban al activar, no. "
                    "La casilla a la que cambiar en «Si me mueven» se elige en General.",
                    "Green = on. Works for fishing and the clicker. Each alert can stop, play a sound and notify "
                    "(the last one is for when it has already stopped). «Turn» turns 180°. A player counts when "
                    "their name (white or grey) shows up in view; those already there when starting don't. The slot "
                    "to switch to on «If I get moved» is chosen in General."),
    "jugador": ("Ha aparegut un jugador a la vista.", "Ha aparecido un jugador a la vista.", "A player showed up in view."),
    "limit_fet": ("El clicker ha arribat al límit ({n} clics).", "El clicker ha llegado al límite ({n} clics).",
                  "The clicker reached the limit ({n} clicks)."),
    "pegat": ("T'han pegat (t'han baixat els cors).", "Te han pegado (han bajado los corazones).",
              "You got hit (your hearts went down)."),
    "i_aturat": (" He aturat.", " He parado.", " Stopped."),
    "pegat_girat": (" He fet mitja volta: ara manes tu.", " He dado media vuelta: ahora mandas tú.",
                    " Turned around: you're in control now."),
    "menjar": ("Menjar sol (amb 4 cuixetes o menys)", "Comer solo (con 4 muslos o menos)",
               "Eat automatically (at 4 drumsticks or less)"),
    "casella_menjar": ("Casella del menjar", "Casilla de la comida", "Food slot"),
    "menjat": ("He menjat: {a} → {d} cuixetes.", "He comido: {a} → {d} muslos.", "Ate: {a} → {d} drumsticks."),
    "gana_no_la_veig": ("No veig la barra de gana: no puc menjar sol (menú obert, HUD amagada, a cavall o "
                        "escala de la interfície mal posada).",
                        "No veo la barra de hambre: no puedo comer solo (menú abierto, HUD oculta, a caballo o "
                        "escala de interfaz mal puesta).",
                        "Can't see the hunger bar: can't eat automatically (menu open, HUD hidden, riding or "
                        "wrong GUI scale)."),
    "menjar_acabat": ("He provat de menjar i la gana no ha pujat: s'ha acabat el menjar de la casella {n}?",
                      "He intentado comer y el hambre no ha subido: ¿se ha acabado la comida de la casilla {n}?",
                      "Tried to eat but hunger didn't go up: has the food in slot {n} run out?"),
    "per_defecte": ("Per defecte", "Por defecto", "Defaults"),
    "desa": ("Desa", "Guardar", "Save"),

    # ajustos generals
    "idioma": ("Idioma", "Idioma", "Language"),
    "escala": ("Escala de la interfície del joc", "Escala de interfaz del juego", "Game GUI scale"),
    "davant": ("Sempre al davant", "Siempre delante", "Always on top"),
    "no": ("No", "No", "No"),
    "si": ("Sí", "Sí", "Yes"),
    "registre": ("Registre (per si alguna cosa falla)", "Registro (por si algo falla)",
                 "Log (in case something goes wrong)"),
    "copiar_registre": ("📋 Copiar", "📋 Copiar", "📋 Copy"),
    "copiat": ("✔ Copiat", "✔ Copiado", "✔ Copied"),
    "desar_registre": ("💾 Desar", "💾 Guardar", "💾 Save"),
    "a_escriptori": ("✔ A l'escriptori", "✔ En el escritorio", "✔ On the desktop"),
    "no_ha_pogut": ("✘ No s'ha pogut", "✘ No se ha podido", "✘ Failed"),
    "reobrir": ("Per canviar l'idioma, l'app es torna a obrir (la pesca i el clicker s'aturen). Endavant?",
                "Para cambiar el idioma, la app se vuelve a abrir (la pesca y el clicker se detienen). ¿Seguimos?",
                "The app restarts to change the language (fishing and the clicker stop). Continue?"),
    "versio": ("Versió {v}", "Versión {v}", "Version {v}"),
    "cerca_act": ("Cerca actualitzacions", "Buscar actualizaciones", "Check for updates"),
    "cercant": ("Cercant…", "Buscando…", "Checking…"),
    "ultima_versio": ("Ja tens l'última versió (v{v}).", "Ya tienes la última versión (v{v}).",
                      "You have the latest version (v{v})."),
    "actualitzacio": ("Actualització", "Actualización", "Update"),
    "la_poso": ("Hi ha la v{n} (tens la v{v}). La poso ara? Els teus ajustos no es toquen.",
                "Está la v{n} (tienes la v{v}). ¿La instalo ahora? Tus ajustes no se tocan.",
                "v{n} is out (you have v{v}). Install it now? Your settings are kept."),
    "baixant": ("Baixant la v{n}…", "Descargando la v{n}…", "Downloading v{n}…"),
    "disponible": ("Hi ha la v{n} disponible.", "Está disponible la v{n}.", "v{n} is available."),
    "sense_connexio": ("No hi ha connexió amb GitHub.", "No hay conexión con GitHub.", "Can't connect to GitHub."),
    "sense_exe": ("La release v{v} no porta {exe}.", "La release v{v} no incluye {exe}.",
                  "Release v{v} has no {exe}."),
    "adreca": ("L'adreça de la baixada no és de la release del projecte.",
               "La dirección de descarga no es de la release del proyecto.",
               "The download address is not from the project's release."),
    "sha": ("L'exe baixat no coincideix amb el de GitHub (SHA-256): no l'instal·lo.",
            "El exe descargado no coincide con el de GitHub (SHA-256): no lo instalo.",
            "The downloaded exe doesn't match GitHub's (SHA-256): not installed."),
    "nomes_exe": ("Només l'exe es pot actualitzar sol: baixa'l de la pàgina de GitHub.",
                  "Solo el exe se puede actualizar solo: descárgalo de la página de GitHub.",
                  "Only the exe can update itself: download it from the GitHub page."),

    # clicker
    "clics": ("Clics", "Clics", "Clicks"),
    "cps_ara": ("Clics per segon ara", "Clics por segundo ahora", "Clicks per second now"),
    "tecla_act": ("Tecla d'activació", "Tecla de activación", "Hotkey"),
    "mode": ("Mode", "Modo", "Mode"),
    "perfil": ("Perfil", "Perfil", "Profile"),
    "perfil_minar": ("⛏ Minar", "⛏ Minar", "⛏ Mine"),
    "perfil_pegar": ("⚔ Pegar", "⚔ Pegar", "⚔ Attack"),
    "propera_venda": ("Propera venda", "Próxima venta", "Next sale"),
    "mantenir": ("Mantenir", "Mantener", "Hold"),
    "toggle": ("Toggle", "Toggle", "Toggle"),
    "premut": ("● Premut (minant)", "● Pulsado (minando)", "● Held (mining)"),
    "clicant": ("● Clicant", "● Clicando", "● Clicking"),
    "aturat": ("○ Aturat", "○ Detenido", "○ Stopped"),
    "prem": ("prem…", "pulsa…", "press…"),
    "ajuda": ("? Ajuda", "? Ayuda", "? Help"),
    "ajuda_titol": ("Ajuda", "Ayuda", "Help"),
    "prem_nova": ("Prem la tecla o el botó del ratolí nou (Esc per cancel·lar).",
                  "Pulsa la tecla o el botón del ratón nuevo (Esc para cancelar).",
                  "Press the new key or mouse button (Esc to cancel)."),
    "mateixa": ("Compte: la tecla d'activació és la mateixa que clica; tria'n una altra.",
                "Cuidado: la tecla de activación es la misma que pulsa; elige otra.",
                "Careful: the hotkey is the one it clicks; pick another."),
    "mante_mantingut": ("Mantén {k} premuda: el botó es manté premut (minar) fins que la deixis.",
                        "Mantén {k} pulsada: el botón se mantiene pulsado (minar) hasta que la sueltes.",
                        "Hold {k}: the button stays held (mining) until you release it."),
    "toggle_mantingut": ("Prem {k} per engegar o aturar: el botó es manté premut (minar).",
                         "Pulsa {k} para activar o detener: el botón se mantiene pulsado (minar).",
                         "Press {k} to start or stop: the button stays held (mining)."),
    "mante_joc": ("Mantén {k} premuda per clicar dins del joc.", "Mantén {k} pulsada para clicar dentro del juego.",
                  "Hold {k} to click inside the game."),
    "mante_cursor": ("Mantén {k} premuda per clicar on hi ha el cursor.",
                     "Mantén {k} pulsada para clicar donde está el cursor.", "Hold {k} to click at the cursor."),
    "toggle_clics": ("Prem {k} per engegar o aturar.", "Pulsa {k} para activar o detener.",
                     "Press {k} to start or stop."),
    "vigilant_eina": ("Vigilant l'eina de la casella {n}. ", "Vigilando la herramienta de la casilla {n}. ",
                      "Watching the tool in slot {n}. "),
    "eina_vermella": ("Aturat: l'eina és a punt de trencar-se (la barra de durabilitat és vermella).",
                      "Detenido: la herramienta está a punto de romperse (la barra de durabilidad es roja).",
                      "Stopped: the tool is about to break (the durability bar is red)."),
    "eina_no_la_veig": ("Aturat per no trencar l'eina: no la veig. ",
                        "Detenido para no romper la herramienta: no la veo. ",
                        "Stopped to avoid breaking the tool: it can't be seen. "),
    "obre_joc": ("No trobo el joc: obre el Minecraft.", "No encuentro el juego: abre Minecraft.",
                 "Can't find the game: open Minecraft."),
    "joc_en_menu": ("No engegat: tanca menús, inventari i xat (no es veu la barra d'objectes).",
                    "No activado: cierra menús, inventario y chat (no se ve la barra de objetos).",
                    "Not started: close menus, inventory and chat (hotbar not visible)."),
    "atura_pesca_abans": ("Atura la pesca abans d'engegar el clicker.", "Detén la pesca antes de activar el clicker.",
                          "Stop fishing before starting the clicker."),

    # ajustos del clicker
    "cps": ("Clics per segon", "Clics por segundo", "Clicks per second"),
    "limit": ("Aturar a (0 = mai)", "Parar a los (0 = nunca)", "Stop after (0 = never)"),
    "que_clica": ("Què clica", "Qué pulsa", "What it clicks"),
    "esquerre": ("Esquerre", "Izquierdo", "Left"),
    "mig": ("Mig", "Medio", "Middle"),
    "dret": ("Dret", "Derecho", "Right"),
    "tecla": ("Tecla", "Tecla", "Key"),
    "tecla_prem": ("Tecla que prem", "Tecla que pulsa", "Key it presses"),
    "on_clica": ("On clica", "Dónde clica", "Where it clicks"),
    "tot": ("A tot arreu", "En todas partes", "Anywhere"),
    "joc": ("Només al joc", "Solo en el juego", "Game only"),
    "com_clica": ("Com clica", "Cómo clica", "How it clicks"),
    "mantingut": ("Mantingut (minar)", "Mantenido (minar)", "Held (mining)"),
    "r_esq": ("Clic esq.", "Clic izq.", "Left click"),
    "r_dret": ("Clic dret", "Clic der.", "Right click"),
    "r_mig": ("Clic mig", "Clic central", "Middle click"),
    "r_4": ("Ratolí 4", "Ratón 4", "Mouse 4"),
    "r_5": ("Ratolí 5", "Ratón 5", "Mouse 5"),
    "casella": ("Casella de l'eina", "Casilla de la herramienta", "Tool slot"),
    "shop_toggle": ("Venda automàtica (/shop)", "Venta automática (/shop)", "Auto sell (/shop)"),
    "shop_rang": ("Venda /shop (minar)", "Venta /shop (minar)", "Auto sell /shop (mining)"),
    "shop_fet": ("Venut al /shop.", "Vendido en /shop.", "Sold via /shop."),
    "shop_fallat": ("No s'ha pogut vendre al /shop (lag o menú tancat).",
                    "No se pudo vender en /shop (lag o menú cerrado).",
                    "Could not sell via /shop (lag or menu closed)."),
    "vert_toggle": ("Moviment vertical", "Movimiento vertical", "Vertical sweep"),
    "vert_graus": ("Recorregut vertical (minar)", "Recorrido vertical (minar)", "Vertical range (mining)"),
    "vert_vel": ("Velocitat vertical", "Velocidad vertical", "Vertical speed"),
    "cicles_s": ("cicles/s", "ciclos/s", "cycles/s"),
    "vert_lenta": ("Ronda lenta (cada / dura)", "Ronda lenta (cada / dura)", "Slow pass (every / len)"),
    "tecla_shop": ("Tecla vendre (/shop)", "Tecla vender (/shop)", "Sell hotkey (/shop)"),
    "vendre_ara": ("💰 Vendre ara (/shop) ({k})", "💰 Vender ahora (/shop) ({k})", "💰 Sell now (/shop) ({k})"),
    "enc_toggle": ("Comprar llibres XP", "Comprar libros XP", "Auto buy XP books"),
    "enc_nivell": ("Nivell llibre (pegar)", "Nivel libro (pegar)", "Book level (attacking)"),
    "enc_tipus": ("Tipus de llibre", "Tipo de libro", "Book type"),
    "enc_fet": ("Comprat llibre {tipus} (nivell {n}).", "Comprado libro {tipus} (nivel {n}).",
                "Bought {tipus} book (level {n})."),
    "enc_fallat": ("No s'ha pogut comprar el llibre (inventari ple o falta taula?).",
                   "No se pudo comprar el libro (¿inventario lleno o falta mesa?).",
                   "Could not buy the book (inventory full or missing table?)."),
    "llibre_pico": ("Pico", "Pico", "Pickaxe"),
    "llibre_espada": ("Espada", "Espada", "Sword"),
    "llibre_pala": ("Pala", "Pala", "Shovel"),
    "llibre_hacha": ("Hacha", "Hacha", "Axe"),
    "llibre_arco": ("Arco", "Arco", "Bow"),
    "llibre_azada": ("Azada", "Azada", "Hoe"),
    "llibre_cana": ("Caña", "Caña", "Rod"),
    "llibre_armadura": ("Armadura", "Armadura", "Armor"),

    "ajuda_text": (
        """Com funciona el Clicker

• Posa el cursor on vulguis clicar i prem la tecla d'activació (per defecte 6). Pot ser una tecla o un botó del ratolí (dret, del mig o els laterals). Funciona encara que la finestra activa sigui una altra, com el joc.
• La mateixa tecla engega i atura la pesca quan ets a la pestanya Pesca. La pesca i el clicker no poden anar alhora.
• Mode «Mantenir»: clica mentre tens la tecla premuda. Mode «Toggle»: prem un cop per engegar i un altre per aturar.
• «Com clica» és a la pestanya, sota el mode; la resta es tria a ⚙ Ajustos > Clicker:
• «Aturar a»: s'atura sol després de N clics (0 = sense límit). El comptador torna a 0 cada vegada que engega.
• On clica: «a tot arreu» és un clic de veritat on hi ha el cursor, a qualsevol finestra. «Només al joc» clica dins de Minecraft encara que tinguis una altra finestra al davant, sense tocar el ratolí (cal F3 + P al joc i que la finestra no estigui minimitzada).
• Què clica: botó esquerre, del mig o dret del ratolí, o una tecla del teclat.
• Per canviar una tecla, prem el seu botó i després la tecla o el botó del ratolí nou (Esc cancel·la).
• «Com clica»: «Clics» fa clics repetits; «Mantingut (minar)» deixa el botó (o la tecla) premut tota l'estona, com per minar, i el deixa anar en aturar. En mode «Toggle», a més, el deixa anar i el torna a prémer cada minut (només amb el joc al davant) per si el joc l'ha perdut.
• Cercle de càmera (⚙ Ajustos > Anti-AFK, val per a la pesca i el clicker): cada 30-60 s fa un cercle petit amb la càmera i la deixa on era, perquè el servidor no et vegi AFK. Mentre clica, només ho fa amb el joc al davant, i durant ~1 s va amb el ratolí.
• «Parar abans que l'eina es trenqui» (⚙ Ajustos > General, val per a la pesca i el clicker): mira la barra de durabilitat de l'eina i para quan és ben vermella (~10 % o menys). Al clicker, la casella és «auto» (la que tens a la mà) o un número 1-9. Cal posar l'«Escala de la interfície» del joc a General. Si no pot veure l'eina (joc minimitzat, menú obert, HUD amagada o escala mal posada), també para i diu què fer.
• ⚙ Ajustos > Avisos (val per a la pesca i el clicker): per a cada cosa que passa, tries per separat si s'atura, si fa un so i si mostra una notificació a l'escriptori (verd = activat). «Si em peguen» (els cors baixen; qualsevol mal compta) també pot fer mitja volta, i et deixa el joc al davant. «Si apareix un jugador» (surt el nom d'algú a la vista; tu, sense nom, no comptes, ni els que ja hi eren en engegar) també pot parar.
• «Menjar sol» (⚙ Ajustos > General, val per a la pesca i el clicker): quan queden 4 cuixetes o menys, passa a la casella del menjar, menja (~2 s amb el joc al davant) i torna a la casella d'abans.
• «Venda automàtica (/shop)» (activable a la pestanya en mode Mantingut; rang a ⚙ Ajustos > Clicker): cada X minuts pausa el picat, ven Recursos i Tierra y piedra a /shop, tanca el menú i torna a minar.
• «Moviment vertical» (activable a la pestanya en mode Mantingut; recorregut, velocitat i ronda lenta a ⚙ Ajustos > Clicker): puja i baixa la càmera mentre mines amb Minecraft al davant, es pausa en altres finestres i torna al centre en aturar. Cada X segons (0 = mai) i després de cada /shop fa una passada lenta per trencar els blocs que no s'instaminen.
• Botó «Vendre ara (/shop)»: fa la venda encara que no estiguis minant (tecla global per defecte «/» del teclat numèric, canviable a ⚙ Ajustos > Clicker); torna-la a prémer per cancel·lar.
• «Comprar llibres XP» (activable a la pestanya en mode Clics; nivell 30/60/90 i tipus a ⚙ Ajustos > Clicker): quan la barra d'XP arriba al nivell triat, obre /encantamientos, compra un llibre i segueix clicant.
• STOP l'atura de seguida.

Alguns servidors no permeten els autoclickers: comprova'n les normes.""",
        """Cómo funciona el Clicker

• Pon el cursor donde quieras clicar y pulsa la tecla de activación (por defecto 6). Puede ser una tecla o un botón del ratón (derecho, central o laterales). Funciona aunque la ventana activa sea otra, como el juego.
• La misma tecla activa y detiene la pesca cuando estás en la pestaña Pesca. La pesca y el clicker no pueden ir a la vez.
• Modo «Mantener»: clica mientras tienes la tecla pulsada. Modo «Toggle»: pulsa una vez para activar y otra para detener.
• «Cómo clica» está en la pestaña, debajo del modo; el resto se elige en ⚙ Ajustes > Clicker:
• «Parar a los»: se detiene solo después de N clics (0 = sin límite). El contador vuelve a 0 cada vez que se activa.
• Dónde clica: «en todas partes» es un clic de verdad donde está el cursor, en cualquier ventana. «Solo en el juego» clica dentro de Minecraft aunque tengas otra ventana delante, sin tocar el ratón (hace falta F3 + P en el juego y que la ventana no esté minimizada).
• Qué pulsa: botón izquierdo, central o derecho del ratón, o una tecla del teclado.
• Para cambiar una tecla, pulsa su botón y después la tecla o el botón del ratón nuevo (Esc cancela).
• «Cómo clica»: «Clics» hace clics repetidos; «Mantenido (minar)» deja el botón (o la tecla) pulsado todo el rato, como para minar, y lo suelta al detenerse. En modo «Toggle», además, lo suelta y lo vuelve a pulsar cada minuto (solo con el juego delante) por si el juego lo ha perdido.
• Círculo de cámara (⚙ Ajustes > Anti-AFK, vale para la pesca y el clicker): cada 30-60 s hace un círculo pequeño con la cámara y la deja donde estaba, para que el servidor no te vea AFK. Mientras clica, solo lo hace con el juego delante, y durante ~1 s usa el ratón.
• «Parar antes de que la herramienta se rompa» (⚙ Ajustes > General, vale para la pesca y el clicker): mira la barra de durabilidad de la herramienta y para cuando es bien roja (~10 % o menos). En el clicker, la casilla es «auto» (la que tienes en la mano) o un número 1-9. Hay que poner la «Escala de interfaz» del juego en General. Si no puede ver la herramienta (juego minimizado, menú abierto, HUD oculta o escala mal puesta), también para y dice qué hacer.
• ⚙ Ajustes > Avisos (vale para la pesca y el clicker): para cada cosa que pasa, eliges por separado si se detiene, si hace un sonido y si muestra una notificación en el escritorio (verde = activado). «Si me pegan» (bajan los corazones; cuenta cualquier daño) también puede dar media vuelta, y te deja el juego delante. «Si aparece un jugador» (sale el nombre de alguien a la vista; tú, sin nombre, no cuentas, ni los que ya estaban al activar) también puede parar.
• «Comer solo» (⚙ Ajustes > General, vale para la pesca y el clicker): cuando quedan 4 muslos o menos, pasa a la casilla de la comida, come (~2 s con el juego delante) y vuelve a la casilla de antes.
• «Venta automática (/shop)» (activable en la pestaña en modo Mantenido; rango en ⚙ Ajustes > Clicker): cada X minutos pausa el picado, vende Recursos y Tierra y piedra en /shop, cierra el menú y vuelve a minar.
• «Movimiento vertical» (activable en la pestaña en modo Mantenido; recorrido, velocidad y ronda lenta en ⚙ Ajustes > Clicker): sube y baja la cámara mientras minas con Minecraft delante, se pausa en otras ventanas y vuelve al centro al detener. Cada X segundos (0 = nunca) y tras cada /shop hace una pasada lenta para romper los bloques que no se instaminan.
• Botón «Vender ahora (/shop)»: ejecuta la venta aunque no estés minando (tecla global por defecto «/» del teclado numérico, cambiable en ⚙ Ajustes > Clicker); vuelve a pulsarla para cancelar.
• «Comprar libros XP» (activable en la pestaña en modo Clics; nivel 30/60/90 y tipo en ⚙ Ajustes > Clicker): cuando la barra de XP llega al nivel elegido, abre /encantamientos, compra un libro y sigue clicando.
• STOP lo detiene enseguida.

Algunos servidores no permiten los autoclickers: comprueba sus normas.""",
        """How the Clicker works

• Put the cursor where you want to click and press the hotkey (6 by default). It can be a key or a mouse button (right, middle or side buttons). It works even when another window, like the game, is active.
• The same key starts and stops fishing while you are on the Fishing tab. Fishing and the clicker can't run at the same time.
• «Hold» mode: clicks while the key is held. «Toggle» mode: press once to start and again to stop.
• «How it clicks» is on the tab, under the mode; everything else is in ⚙ Settings > Clicker:
• «Stop after»: stops by itself after N clicks (0 = no limit). The counter goes back to 0 every time it starts.
• Where it clicks: «anywhere» is a real click at the cursor, in any window. «Game only» clicks inside Minecraft even with another window in front, without touching the mouse (needs F3 + P in game and the window not minimised).
• What it clicks: left, middle or right mouse button, or a keyboard key.
• To change a key, press its button and then the new key or mouse button (Esc cancels).
• «How it clicks»: «Clicks» makes repeated clicks; «Held (mining)» keeps the button (or key) pressed the whole time, as for mining, and releases it when stopped. In «Toggle» mode it also releases and presses it again every minute (only with the game in front) in case the game lost it.
• Camera circle (⚙ Settings > Anti-AFK, for both fishing and the clicker): every 30-60 s makes a small camera circle and returns it where it was, so the server doesn't see you AFK. While clicking, only with the game in front; for ~1 s it uses the mouse.
• «Stop before the tool breaks» (⚙ Settings > General, for both fishing and the clicker): watches the tool's durability bar and stops when it is deep red (~10 % or less). In the clicker, the slot is «auto» (the one in your hand) or a number 1-9. Set the game's «GUI Scale» in General. If it can't see the tool (game minimised, a menu open, HUD hidden or wrong scale), it also stops and says what to do.
• ⚙ Settings > Alerts (for both fishing and the clicker): for each thing that happens, choose separately whether it stops, plays a sound and shows a desktop notification (green = on). «If I get hit» (your hearts go down; any damage counts) can also turn 180°, leaving the game in front. «If a player shows up» (someone's name appears in view; you have no name and don't count, nor do those already there when starting) can also stop.
• «Eat automatically» (⚙ Settings > General, for both fishing and the clicker): at 4 drumsticks or less it switches to the food slot, eats (~2 s with the game in front) and switches back.
• «Auto sell (/shop)» (toggled on the tab in Held mode; range in ⚙ Settings > Clicker): every X minutes pauses mining, sells Recursos and Tierra y piedra in /shop, closes the menu and resumes mining.
• «Vertical sweep» (toggled on the tab in Held mode; range, speed and slow pass in ⚙ Settings > Clicker): moves the camera up and down while mining with Minecraft in front, pauses in other windows and returns to center when stopped. Every X seconds (0 = off) and after each /shop it runs a slow pass to break non-instamine blocks.
• «Sell now (/shop)» button: runs the sell macro even when not mining (global hotkey defaults to numpad «/», changeable in ⚙ Settings > Clicker); press again to cancel.
• «Auto buy XP books» (toggled on the tab in Clicks mode; level 30/60/90 and type in ⚙ Settings > Clicker): when the XP bar reaches the chosen level, opens /encantamientos, buys a book and resumes clicking.
• STOP stops it at once.

Some servers don't allow autoclickers: check their rules."""),
}
