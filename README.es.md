[English](README.md) · [Català](README.ca.md) · **Español**

<p align="center"><img src="docs/logo.png" width="128" alt="Logo de Pesca"></p>

<h1 align="center">Pesca</h1>

<p align="center">Ayudante de pesca AFK y panel de ganancias para Minecraft Java en Windows.<br>Sigue pescando aunque la ventana del juego quede tapada por otras ventanas.</p>

<p align="center"><img src="docs/tauler.png" width="314" alt="Panel"></p>

## Funciones

- **Pesca en segundo plano.** Lee la ventana del juego con `PrintWindow` y lanza y recoge con mensajes de ventana, así que puede tener otras ventanas encima.
- **Picada con el corcho hundido del todo.** Encuentra el corcho rojo junto a la cruz y recoge solo cuando se ha hundido del todo, con un retraso de reacción humano (unos 250 ms).
- **Anti-AFK, todo a intervalos aleatorios:** un pequeño círculo de cámara cada 30-60 s, un paso con A/D cada 5-10 min y `/pesca sellall` cada 7-10 min. Las acciones con el ratón esperan 3 s sin que se toque el ratón ni el teclado, y el cursor vuelve a donde estaba.
- **Panel de ganancias.** Sigue el chat en `latest.log` y muestra dinero por hora, por minuto y por pez, total vendido, peces pescados y vendidos y la última venta. Botones de pausa y reinicio.
- **Un solo botón** para activar y detener la pesca automática.

## Requisitos

- Windows 10 u 11 y Minecraft Java Edition (probado con la 26.3, CurseForge y el launcher oficial).
- En el juego: pulsa **F3 + P** para que no se pause al perder el foco. La ventana se puede tapar pero no minimizar.
- Apunta para que el corcho caiga cerca y en medio del agua. Funciona mejor de día.
- Para ejecutarlo desde el código: Python 3.13 y `pip install -r requirements.txt`.

## Uso

Abre `Pesca.exe` (de Releases) o `python diners.py`, ponte delante del agua con una caña en la mano y pulsa **▶ Activa la pesca**.

`python pesca.py prova` hace un solo lanzamiento de prueba y dice si ha encontrado el corcho.

## Compilar

```powershell
./build.ps1
```

`python logo.py` vuelve a generar `icona.ico` y `docs/logo.png`.

## Aviso

La pesca automática puede ir contra las normas de algunos servidores. Compruébalas antes de usarla.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
