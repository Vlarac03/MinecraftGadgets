[English](README.md) · [Català](README.ca.md) · **Español**

<p align="center"><img src="docs/logo.png" width="128" alt="Logo de Minecraft Gadgets"></p>

<h1 align="center">Minecraft Gadgets</h1>

<p align="center">Pequeñas herramientas para Minecraft Java en Windows: un ayudante de pesca AFK con panel de ganancias y un autoclicker.<br>Todo en una sola ventana redimensionable con pestañas y modo compacto, en castellano, catalán o inglés.</p>

<p align="center"><img src="docs/tauler.png" width="260" alt="Pestaña Pesca"> <img src="docs/clicker.png" width="260" alt="Pestaña Clicker"> <img src="docs/ajustos.png" width="260" alt="Ajustes"></p>

## Pestaña Pesca

- **Pesca en segundo plano.** Lee la ventana del juego con `PrintWindow` y lanza y recoge con mensajes de ventana, así que puede tener otras ventanas encima.
- **Picada con el corcho hundido del todo.** Encuentra el corcho rojo junto a la cruz y recoge solo cuando se ha hundido del todo, con un retraso de reacción humano (unos 250 ms).
- **Anti-AFK, todo a intervalos aleatorios:** un pequeño círculo de cámara cada 30-60 s, un paso con A/D cada 5-10 min y `/pesca sellall` cada 7-10 min. En **⚙ Ajustes › Anti-AFK** (compartido con el Clicker) se puede activar o desactivar cada acción, cambiar su rango de tiempo y quitar la espera de 3 s; los ajustes se recuerdan. Las acciones con el ratón esperan 3 s sin que se toque el ratón ni el teclado, y el cursor vuelve a donde estaba.
- **Conservar la caña:** con *parar antes de que se rompa la caña* marcado, antes de cada lanzamiento se mira la barra de durabilidad de la caña que tienes en la mano, y la pesca se detiene cuando está roja o si no se puede ver (dice qué arreglar).
- **Avisos:** en ⚙ Avisos, para cada cosa que pasa (te pegan, aparece un jugador, te mueven, la herramienta se rompe, falla la comida, para por otro motivo) eliges por separado si se detiene, un sonido y una notificación en el escritorio. Un jugador se ve por el nombre de encima de la cabeza (blanco o gris; los que ya estaban a la vista al activar no cuentan).
- **Si te pegan:** en ⚙ Avisos. Si bajan los corazones, la pesca o el Clicker pueden detenerse de golpe, dar media vuelta hacia quien te pega por la espalda (con el juego delante para que actúes tú), hacer un sonido y mostrar una notificación en el escritorio; cada cosa se activa por separado. Cuenta cualquier daño (caer, quemarse, el hambre).
- **Parar si te mueven:** en ⚙ General, elige una casilla de la barra de objetos. Si la vista cambia de golpe (teletransporte, empujón), la pesca o el Clicker se detienen enseguida y se pasa a esa casilla, de modo que la caña o la herramienta ya no está en la mano. No cuentan los cambios de luz (lluvia, atardecer), los rayos, los menús abiertos ni los movimientos de cámara del anti-AFK.
- **Comer solo:** en ⚙ General, activa *comer solo* y elige la casilla de la comida. Cuando en la barra de hambre quedan 4 muslos o menos, la pesca (entre lanzamientos) o el Clicker (en una pausa corta) pasan a esa casilla, comen (unos 2 s con el juego delante) y vuelven a la caña o la herramienta. Avisa en la ventana si no ve la barra de hambre o si se ha acabado la comida.
- **Panel de ganancias.** Sigue el chat en `latest.log` y muestra dinero por hora, por minuto y por pez, total vendido, peces pescados y vendidos y la última venta. Botones de pausa y reinicio.
- **Un solo botón** para activar y detener la pesca automática.

## Pestaña Clicker

- **Tecla de activación global** (por defecto `6`): cualquier tecla o un botón del ratón (derecho, central o laterales), vigilada en cualquier ventana.
- Modo **Mantener** (clica mientras la tecla está pulsada) o **Toggle** (pulsa para iniciar y detener).
- **Clics por segundo** (1-100), **detener tras N clics** (0 = sin límite), contador de clics, clics por segundo en directo y botones **STOP** y **Ayuda**.
- **Qué clica:** botón izquierdo, central o derecho del ratón, o una tecla del teclado.
- **Dónde clica:** *en todas partes* (un clic real donde está el cursor, en cualquier ventana) o *solo en el juego* (enviado a la ventana de Minecraft en segundo plano, sin tocar el ratón).
- **Cómo clica:** clics repetidos, o *mantenido* (deja el botón o la tecla pulsados todo el rato, para minar, y los suelta al detenerse).
- **Mover la cámara (anti-AFK):** opcionalmente hace un pequeño círculo de cámara cada 30-60 s (el mismo rango que la pestaña de pesca), solo con la ventana del juego delante.
- **Parar cuando la herramienta está a punto de romperse:** opcionalmente vigila la barra de durabilidad de la herramienta que tienes en la mano (o de una casilla fija; hay que indicar la escala de la interfaz del juego) y detiene el Clicker cuando la barra está roja (queda un 10 % o menos). También se detiene, y dice qué arreglar, si no puede ver la herramienta (juego minimizado, un menú abierto, HUD oculta o escala mal puesta).
- **Venta automática (`/shop`):** activable directamente en la pestaña Clicker en modo *mantenido* (minar). A intervalos aleatorios (configurables en **⚙ Ajustes › Clicker**, con decimales, por defecto `1.5`–`2` min; el temporizador se conserva al parar y volver a activar), pausa el picado, vende *Recursos* y *Tierra y piedra* en `/shop`, cierra el menú y vuelve a minar. Espera a que cada pantalla cambie de verdad, comprueba que el cursor del menú sea visible antes de clicar el embudo y añade pequeñas pausas aleatorias entre clics.
- **Movimiento vertical y ronda lenta:** activable en la pestaña Clicker en modo *mantenido* (recorrido, velocidad e intervalo configurables en **⚙ Ajustes › Clicker**). Oscila la cámara arriba y abajo mientras mina con Minecraft delante, se pausa en otras ventanas, vuelve al centro al detener y hace una pasada lenta en el intervalo configurado y tras cada `/shop` para romper bloques que no se instaminan.
- **Macro `/shop` independiente:** botón **Vender ahora (`/shop`)** en la pestaña Clicker con tecla global configurable (por defecto `/` del teclado numérico), ejecutable aunque no se esté minando y cancelable volviendo a pulsarla.
- **Panel de ganancias de minería (`/shop`):** en modo *mantenido*, lee las ventas de `/shop` en `latest.log` (agrupando las líneas seguidas de una misma venta) y muestra dinero por hora, por venta, última venta, total vendido y tiempo, con botones de pausa y reinicio.
- **Compra automática de libros XP (`/encantamientos`):** activable directamente en la pestaña Clicker en modo *clics*. Lee el nivel de experiencia sobre la barra y, al llegar al nivel elegido (**30**, **60** o **90**), abre `/encantamientos`, elige el tipo de libro (*Pico, Espada, Pala, Hacha, Arco, Azada, Caña, Armadura*), compra y confirma, comprueba que la XP ha bajado y vuelve a clicar.
- **Perfiles rápidos (`Minar` / `Pegar`):** botones de un solo clic en la pestaña Clicker para cambiar entre la configuración de minar (*mantenido* + `/shop` + movimiento vertical) y la de atacar (*clics* + libros XP).
- **Modo compacto y ventana redimensionable:** el botón `▲`/`▼` de la barra superior pliega las pestañas Pesca y Clicker a una tarjeta con solo las estadísticas, indicador de estado activo/detenido en Pesca, iconos de protecciones activas (`🛡` herramienta, `🍖` comida, `👁` avisos), cuenta atrás para la próxima venta (`/pesca sellall` o `/shop`) y una línea de aviso que solo aparece si hay algún error o alerta. La ventana se puede redimensionar desde muy pequeña hasta media pantalla y adapta automáticamente fuentes, márgenes y saltos de línea (recuerda el tamaño por pestaña y modo, y guarda el estado compacto entre sesiones).
- Todas las opciones del Clicker se recuerdan entre sesiones.

## Registro

La app anota lo que hace (arranques, paradas y por qué, cambios de la ventana del juego, errores) en `%APPDATA%\MinecraftGadgets\registre.log`. Con **Copiar** y **Guardar** (en el escritorio), en **⚙ Ajustes › General**, es fácil adjuntarlo cuando algo falla. El chat no se guarda.

## Actualizaciones

En **⚙ Ajustes › General**, **Buscar actualizaciones** busca una release más nueva en GitHub y, si lo aceptas, sustituye `MinecraftGadgets.exe` y lo vuelve a iniciar. Los ajustes se conservan.

## Requisitos

- Windows 10 u 11 y Minecraft Java Edition (probado con la 26.3; compatible con los registros de CurseForge, Prism Launcher y el launcher oficial).
- En el juego: pulsa **F3 + P** para que no se pause al perder el foco. La ventana se puede tapar pero no minimizar.
- Apunta para que el corcho caiga cerca y en medio del agua. Funciona mejor de día.
- Para ejecutarlo desde el código: Python 3.13 y `pip install -r requirements.txt`.

## Uso

Abre `MinecraftGadgets.exe` (de Releases) o haz doble clic en `MinecraftGadgets.bat` (con Python 3.13; útil si el Control Inteligente de Aplicaciones de Windows bloquea el exe sin firmar). Pesca: ponte delante del agua con una caña en la mano y pulsa **▶ Activar la pesca** o la tecla de activación (por defecto `6`). Clicker: abre la pestaña **Clicker**, elige las opciones en **⚙ Ajustes › Clicker** y pulsa la tecla de activación. La misma tecla controla la pestaña que tienes abierta; la pesca y el clicker nunca van a la vez.

En **⚙ Ajustes › General** también están el idioma (castellano, catalán o inglés; por defecto, el de Windows), la escala de interfaz del juego (la usan las dos protecciones de herramienta) y *siempre delante*.

`python pesca.py prova` hace un solo lanzamiento de prueba y dice si ha encontrado el corcho. `python clicker.py prova` comprueba el contador, el límite y la velocidad de los clics.

## Compilar

```powershell
./build.ps1
```

`python logo.py` vuelve a generar `icona.ico` y `docs/logo.png`.

## Aviso

La pesca automática y los autoclickers pueden ir contra las normas de algunos servidores. Compruébalas antes de usarlos.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
