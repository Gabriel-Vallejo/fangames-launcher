# Guía de Linux

La versión de Linux corre los fangames **de forma nativa**, sin Wine. Los de RPG Maker y Essentials van con mkxp-z, que reimplementa el motor de RPG Maker, y Pokémon Reloaded va con OpenGMK. Por eso es la «versión de compatibilidad»: el launcher trae parches para que juegos hechos para Windows funcionen aquí.

Está probada en CachyOS y Arch. El instalador también sabe instalar en Ubuntu, Debian, Mint, Fedora y openSUSE.

## 1. Instalar

Abre una terminal y pega esto:

```bash
curl -fsSL https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.sh | bash
```

El instalador hace cinco cosas:

1. Instala con `sudo` los paquetes que falten: Python con GTK y WebKit, Pillow, bsdtar, Java y FUSE 2.
2. Descarga el launcher en `~/.local/share/fangames-launcher/app`.
3. Instala pywebview en un entorno propio, sin tocar el Python del sistema.
4. Crea la orden `fangames` y la entrada «Fangames» en el menú de aplicaciones.
5. Baja los motores: mkxp-z, OpenGMK, mGBA, melonDS, Azahar y el randomizer.

Para actualizar, vuelve a ejecutar la misma línea.

**Dolphin y Ryujinx** (GameCube y Switch) no se bajan solos. Instálalos desde tu distro si los quieres:

```bash
sudo pacman -S --needed dolphin-emu    # Arch y CachyOS (Ryujinx está en AUR: paru -S ryujinx)
flatpak install flathub org.DolphinEmu.dolphin-emu io.github.ryubing.Ryujinx    # cualquier otra
```

> Con Flatpak, la orden no se llama `dolphin-emu`. Crea un enlace `~/.local/bin/dolphin-emu` que ejecute `flatpak run org.DolphinEmu.dolphin-emu "$@"`, y haz lo mismo con `ryujinx`.

## 2. Añadir los juegos

1. Elige un fangame en la biblioteca y pulsa **⬇ Descargar**. Se abre su web oficial.
2. Bájate la versión **de Windows** (o la de Linux, si el juego la tiene, como Reborn, Rejuvenation, Desolation, Insurgence o Tectonic).
3. Vuelve al launcher y pulsa **Instalar el .zip**. Elige el archivo y el launcher lo descomprime en `~/Juegos/fangames/<juego>`, detecta su motor y le aplica los parches que necesite.
4. Dale a **▶ Jugar**.

Si un juego no está en el catálogo, usa **＋ Añadir** con su `.zip`, `.rar`, `.7z`, carpeta o ROM.

**ROMs oficiales:** añade la ROM de un cartucho tuyo con **＋ Añadir**. El launcher la reconoce y le pone la carátula. Los juegos de 3DS tienen que estar descifrados, y los de Switch necesitan tus `prod.keys` y el firmware en Ryujinx.

**Hacks de ROM** (Unbound, Odyssey…): en la ficha de tu ROM base (Rojo Fuego, Esmeralda…), pulsa **🩹 Aplicar parche** y elige el parche que te bajaste del autor.

**Hacks con parche oficial** (Boundless Black 2): en su ficha pulsa **🩹 Instalar con parche**. El launcher baja el `.xdelta` de la web de su autor, busca tu ROM de Pokémon Negro 2 (USA/Europa, sin parchear) en tus juegos y en Descargas (si no la encuentra, te la pide), comprueba que es la buena y deja el juego listo con melonDS. Necesitas `xdelta3` (lo pone el instalador).

## 3. Configurar

En **Ajustes**:

| Ajuste | Para qué |
|---|---|
| Carpeta de juegos | Dónde viven los juegos. Por defecto es `~/Juegos/fangames` |
| Tu nombre | El nombre que ve tu compañero en un Duallocke o Soul Link |
| Las mismas teclas en todos los juegos | X confirma, Z vuelve, S y A son X e Y, Q y W son L y R, Intro es Start y Retroceso es Select. Vale para los fangames (mkxp-z), mGBA, melonDS y Azahar. En los emuladores solo cambia las teclas que siguen de fábrica. Si escribes un nombre con el teclado en un Essentials antiguo, la X y la Z salen cruzadas: desactívalo para eso |
| Pantalla completa | Hace que RPG Maker se adapte al monitor sin deformarse, y abre los emuladores a pantalla completa |
| Escalado | Nítido (píxeles tal cual), suave o xBRZ, para los juegos de RPG Maker |
| Minimizar mientras juegas | Oculta el launcher hasta que cierras el juego |
| ⬇ Bajar los motores que faltan | Vuelve a intentar las descargas que fallaron |
| Crear accesos en el lanzador | Pone cada juego en el menú de aplicaciones |

Las rutas que usa el launcher:

| Qué | Dónde |
|---|---|
| Juegos, motores (`_runtimes`) y arte (`_arte`) | `~/Juegos/fangames` |
| Ajustes y manifiestos tuyos | `~/.config/fangames-launcher` |
| Partidas, seguimientos de Nuzlocke y logs | `~/.local/state/fangames-launcher` |
| Partidas guardadas del juego | Dentro de la carpeta de cada juego (o la que use su motor) |

**Mando:** con las flechas o la cruceta eliges juego, y con Intro o A juegas.

## 4. Problemas comunes

- **«Falta el motor…»:** pulsa *Bajar los motores que faltan* en Ajustes.
- **Las AppImage (melonDS, Azahar, mGBA) no abren:** falta FUSE 2 (`fuse2` en Arch, `libfuse2` o `libfuse2t64` en Ubuntu).
- **OpenGMK no arranca en una distro antigua:** el binario se compila en Ubuntu 22.04, así que necesita glibc 2.35 o más nuevo.
- **Un juego se cierra al empezar:** abre **Log** en su ficha. Si es un error de Ruby, pásalo en un *issue* del repo con el nombre del juego y su versión.
- **Desde la terminal:** `fangames lista` dice qué juegos están listos y por qué no lo están los demás. `fangames jugar <id>` abre uno sin pasar por la ventana.
