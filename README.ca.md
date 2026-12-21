[English](README.md) · **Català** · [Español](README.es.md)

<p align="center"><img src="docs/logo.png" width="128" alt="Logo de Minecraft Gadgets"></p>

<h1 align="center">Minecraft Gadgets</h1>

<p align="center">Eines petites per a Minecraft Java a Windows: un ajudant de pesca AFK amb tauler de guanys i un autoclicker.<br>Tot en una sola finestra redimensionable amb pestanyes i mode compacte, en català, castellà o anglès.</p>

<p align="center"><img src="docs/tauler.png" width="260" alt="Pestanya Pesca"> <img src="docs/clicker.png" width="260" alt="Pestanya Clicker"> <img src="docs/ajustos.png" width="260" alt="Ajustos"></p>

## Pestanya Pesca

- **Pesca en segon pla.** Llegeix la finestra del joc amb `PrintWindow` i llança i recull amb missatges de finestra, així que pot tenir altres finestres al damunt.
- **Picada amb el suro enfonsat del tot.** Troba el suro vermell al costat de la creu i recull només quan s'ha enfonsat del tot, amb un retard de reacció humà (uns 250 ms).
- **Anti-AFK, tot a intervals aleatoris:** un petit cercle de càmera cada 30-60 s, un pas amb A/D cada 5-10 min i `/pesca sellall` cada 7-10 min. A **⚙ Ajustos › Anti-AFK** (compartit amb el Clicker) es pot activar o desactivar cada acció, canviar-ne el rang de temps i treure l'espera de 3 s; els ajustos es recorden. Les accions amb el ratolí esperen 3 s sense que es toqui el ratolí ni el teclat, i el cursor torna on era.
- **Conservar la canya:** amb *parar abans que la canya es trenqui* marcat, abans de cada llançament es mira la barra de durabilitat de la canya que tens a la mà, i la pesca s'atura quan és vermella o si no es pot veure (diu què cal arreglar).
- **Avisos:** a ⚙ Avisos, per a cada cosa que passa (et peguen, apareix un jugador, et mouen, l'eina es trenca, falla el menjar, para per un altre motiu) tries per separat si s'atura, un so i una notificació a l'escriptori. Un jugador es veu pel nom de sobre el cap (blanc o gris; els que ja hi eren a la vista en engegar no compten).
- **Si et peguen:** a ⚙ Avisos. Si els cors baixen, la pesca o el Clicker poden parar de cop, fer mitja volta cap a qui et pega d'esquena (amb el joc al davant perquè facis tu), fer un so i mostrar una notificació a l'escriptori; cada cosa s'activa per separat. Compta qualsevol mal (caure, cremar-se, la fam).
- **Parar si et mouen:** a ⚙ General, tria una casella de la barra d'objectes. Si la vista canvia de cop (teletransport, empenta), la pesca o el Clicker s'aturen de seguida i es passa a aquella casella, de manera que la canya o l'eina ja no és a la mà. No compten els canvis de llum (pluja, vespre), els llamps, els menús oberts ni els moviments de càmera de l'anti-AFK.
- **Menjar sol:** a ⚙ General, activa *menjar sol* i tria la casella del menjar. Quan a la barra de gana queden 4 cuixetes o menys, la pesca (entre llançaments) o el Clicker (en una pausa curta) passen a aquella casella, mengen (uns 2 s amb el joc al davant) i tornen a la canya o l'eina. Avisa a la finestra si no veu la barra de gana o si s'ha acabat el menjar.
- **Tauler de guanys.** Segueix el xat a `latest.log` i mostra diners per hora, per minut i per peix, total venut, peixos pescats i venuts i l'última venda. Botons de pausa i reinici.
- **Un sol botó** per activar i aturar la pesca automàtica.

## Pestanya Clicker

- **Tecla d'activació global** (per defecte `6`): qualsevol tecla o un botó del ratolí (dret, del mig o laterals), vigilada a qualsevol finestra.
- Mode **Mantenir** (clica mentre la tecla està premuda) o **Toggle** (prem per engegar i aturar).
- **Clics per segon** (1-100), **aturar després de N clics** (0 = sense límit), comptador de clics, clics per segon en directe i botons **STOP** i **Ajuda**.
- **Què clica:** botó esquerre, del mig o dret del ratolí, o una tecla del teclat.
- **On clica:** *a tot arreu* (un clic de veritat on hi ha el cursor, a qualsevol finestra) o *només al joc* (enviat a la finestra de Minecraft en segon pla, sense tocar el ratolí).
- **Com clica:** clics repetits, o *mantingut* (deixa el botó o la tecla premuts tota l'estona, per minar, i els deixa anar en aturar).
- **Moure la càmera (anti-AFK):** opcionalment fa un petit cercle de càmera cada 30-60 s (el mateix rang que la pestanya de pesca), només amb la finestra del joc al davant.
- **Parar quan l'eina és a punt de trencar-se:** opcionalment vigila la barra de durabilitat de l'eina que tens a la mà (o d'una casella fixa; cal indicar l'escala de la interfície del joc) i atura el Clicker quan la barra és vermella (queda un 10 % o menys). També s'atura, i diu què cal arreglar, si no pot veure l'eina (joc minimitzat, un menú obert, HUD amagada o escala mal posada).
- **Venda automàtica (`/shop`):** activable directament a la pestanya Clicker en mode *mantingut* (minar). A intervals aleatoris (configurables a **⚙ Ajustos › Clicker**, amb decimals, per defecte `1.5`–`2` min; el temporitzador es conserva en parar i tornar a engegar), pausa el picat, ven *Recursos* i *Tierra y piedra* a `/shop`, tanca el menú i torna a minar. Espera que cada pantalla canviï de veritat, comprova que el cursor del menú sigui visible abans de clicar l'embut i afegeix petites pauses aleatòries entre clics.
- **Moviment vertical i ronda lenta:** activable a la pestanya Clicker en mode *mantingut* (recorregut, velocitat i interval configurables a **⚙ Ajustos › Clicker**). Oscil·la la càmera amunt i avall mentre mina amb Minecraft al davant, es pausa en altres finestres, torna al centre en aturar i fa una passada lenta a l'interval configurat i després de cada `/shop` per trencar blocs que no s'instaminen.
- **Macro `/shop` independent:** botó **Vendre ara (`/shop`)** a la pestanya Clicker amb tecla global configurable (per defecte `/` del teclat numèric), que funciona encara que no s'estigui minant i es pot cancel·lar tornant-la a prémer.
- **Tauler de guanys de mineria (`/shop`):** en mode *mantingut*, llegeix les vendes de `/shop` a `latest.log` (agrupant les línies seguides d'una mateixa venda) i mostra diners per hora, per venda, última venda, total venut i temps, amb botons de pausa i reinici.
- **Compra automàtica de llibres XP (`/encantamientos`):** activable directament a la pestanya Clicker en mode *clics*. Llegeix el nivell d'experiència sobre la barra i, en arribar al nivell triat (**30**, **60** o **90**), obre `/encantamientos`, tria el tipus de llibre (*Pico, Espada, Pala, Hacha, Arco, Azada, Caña, Armadura*), compra i confirma, comprova que l'XP ha baixat i torna a clicar.
- **Perfils ràpids (`Minar` / `Pegar`):** botons d'un sol clic a la pestanya Clicker per canviar entre la configuració de minar (*mantingut* + `/shop` + moviment vertical) i la d'atacar (*clics* + llibres XP).
- **Mode compacte i finestra redimensionable:** el botó `▲`/`▼` de la barra superior plega les pestanyes Pesca i Clicker a una targeta amb només les estadístiques, indicador d'estat actiu/aturat a Pesca, icones de proteccions actives (`🛡` eina, `🍖` menjar, `👁` avisos), compte enrere per a la propera venda (`/pesca sellall` o `/shop`) i una línia d'avís que només apareix si hi ha algun error o alerta. La finestra es pot redimensionar des de molt petita fins a mitja pantalla i adapta automàticament fonts, marges i salts de línia (recorda la mida per pestanya i mode, i desa l'estat compacte entre sessions).
- Totes les opcions del Clicker es recorden entre sessions.

## Registre

L'app apunta el que fa (engegades, aturades i per què, canvis de la finestra del joc, errors) a `%APPDATA%\MinecraftGadgets\registre.log`. Amb **Copiar** i **Desar** (a l'escriptori), a **⚙ Ajustos › General**, és fàcil adjuntar-lo quan alguna cosa falla. El xat no es desa.

## Actualitzacions

A **⚙ Ajustos › General**, **Cerca actualitzacions** busca una release més nova a GitHub i, si ho acceptes, substitueix `MinecraftGadgets.exe` i el torna a engegar. Els ajustos es conserven.

## Requisits

- Windows 10 o 11 i Minecraft Java Edition (provat amb la 26.3; compatible amb els registres de CurseForge, Prism Launcher i el launcher oficial).
- Al joc: prem **F3 + P** perquè no es posi en pausa en perdre el focus. La finestra es pot tapar però no minimitzar.
- Apunta perquè el suro caigui a prop i al mig de l'aigua. Va millor de dia.
- Per executar-lo des del codi: Python 3.13 i `pip install -r requirements.txt`.

## Ús

Obre `MinecraftGadgets.exe` (de Releases) o fes doble clic a `MinecraftGadgets.bat` (amb Python 3.13; útil si el Control Intel·ligent d'Aplicacions de Windows bloqueja l'exe sense signar). Pesca: posa't davant de l'aigua amb una canya a la mà i prem **▶ Activa la pesca** o la tecla d'activació (per defecte `6`). Clicker: obre la pestanya **Clicker**, tria les opcions a **⚙ Ajustos › Clicker** i prem la tecla d'activació. La mateixa tecla fa anar la pestanya que tens oberta; la pesca i el clicker no van mai alhora.

A **⚙ Ajustos › General** també hi ha l'idioma (català, castellà o anglès; per defecte, el de Windows), l'escala de la interfície del joc (la fan servir les dues proteccions d'eina) i *sempre al davant*.

`python pesca.py prova` fa un sol llançament de prova i diu si ha trobat el suro. `python clicker.py prova` comprova el comptador, el límit i la velocitat dels clics.

## Compilar

```powershell
./build.ps1
```

`python logo.py` torna a generar `icona.ico` i `docs/logo.png`.

## Avís

La pesca automàtica i els autoclickers poden anar contra les normes d'alguns servidors. Comprova-les abans de fer-los servir.

---

<sub>Developed by [Vlarac](https://github.com/Vlarac03)</sub>
