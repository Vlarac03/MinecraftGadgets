[English](README.md) · **Català** · [Español](README.es.md)

<p align="center"><img src="docs/logo.png" width="128" alt="Logo de Pesca"></p>

<h1 align="center">Pesca</h1>

<p align="center">Ajudant de pesca AFK i tauler de guanys per a Minecraft Java a Windows.<br>Continua pescant encara que la finestra del joc quedi tapada per altres finestres.</p>

<p align="center"><img src="docs/tauler.png" width="314" alt="Tauler"></p>

## Funcions

- **Pesca en segon pla.** Llegeix la finestra del joc amb `PrintWindow` i llança i recull amb missatges de finestra, així que pot tenir altres finestres al damunt.
- **Picada amb el suro enfonsat del tot.** Troba el suro vermell al costat de la creu i recull només quan s'ha enfonsat del tot, amb un retard de reacció humà (uns 250 ms).
- **Anti-AFK, tot a intervals aleatoris:** un petit cercle de càmera cada 30-60 s, un pas amb A/D cada 5-10 min i `/pesca sellall` cada 7-10 min. Les accions amb el ratolí esperen 3 s sense que es toqui el ratolí ni el teclat, i el cursor torna on era.
- **Tauler de guanys.** Segueix el xat a `latest.log` i mostra diners per hora, per minut i per peix, total venut, peixos pescats i venuts i l'última venda. Botons de pausa i reinici.
- **Un sol botó** per activar i aturar la pesca automàtica.

## Requisits

- Windows 10 o 11 i Minecraft Java Edition (provat amb la 26.3, CurseForge i el launcher oficial).
- Al joc: prem **F3 + P** perquè no es posi en pausa en perdre el focus. La finestra es pot tapar però no minimitzar.
- Apunta perquè el suro caigui a prop i al mig de l'aigua. Va millor de dia.
- Per executar-lo des del codi: Python 3.13 i `pip install -r requirements.txt`.

## Ús

Obre `Pesca.exe` (de Releases) o `python diners.py`, posa't davant de l'aigua amb una canya a la mà i prem **▶ Activa la pesca**.

`python pesca.py prova` fa un sol llançament de prova i diu si ha trobat el suro.

## Compilar

```powershell
./build.ps1
```

`python logo.py` torna a generar `icona.ico` i `docs/logo.png`.

## Avís

La pesca automàtica pot anar contra les normes d'alguns servidors. Comprova-les abans de fer-la servir.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
