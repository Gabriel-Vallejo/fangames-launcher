# Guía de Windows

En Windows, los fangames se abren con su propio `Game.exe`, como harías con doble clic, pero desde el launcher, con portadas, fichas, desafíos y el seguimiento compartido. Funciona en Windows 10 y 11 de 64 bits y no necesita permisos de administrador.

## 1. Instalar

1. Abre **PowerShell**: pulsa Inicio, escribe `PowerShell` y ábrelo. No hace falta como administrador.
2. Pega esto y pulsa Intro:

   ```powershell
   irm https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.ps1 | iex
   ```

3. El instalador baja la última versión a `%LOCALAPPDATA%\FangamesLauncher\app` y comprueba su SHA-256. Después crea los accesos **Fangames** en el menú Inicio y en el escritorio. Si no tienes Java, te pregunta si lo instala, porque solo lo usa el randomizer.

Para actualizar, vuelve a ejecutar la misma línea.

> Si PowerShell dice que la ejecución de scripts está deshabilitada, ejecuta antes `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
>
> Si al abrir Fangames sale una ventana en blanco, te falta el **WebView2 Runtime** de Microsoft. Windows 11 lo trae de serie. En Windows 10, bájalo de la web de Microsoft («Microsoft Edge WebView2 Runtime», instalador Evergreen).

**Manual, sin PowerShell:** en [Releases](https://github.com/Gabriel-Vallejo/fangames-launcher/releases/latest), bájate `Fangames-windows-vX.zip`, descomprímelo donde quieras y abre `Fangames.exe`.

> Windows SmartScreen puede avisar porque el `.exe` no está firmado. Pulsa «Más información» y luego «Ejecutar de todas formas». El `.exe` lo compila GitHub Actions a partir del código del repo; puedes ver cómo en `.github/workflows/ci.yml`.

## 2. Motores

Abre Fangames, ve a **Ajustes › Motores** y pulsa **⬇ Bajar los motores que faltan**. Se bajan las versiones portables de **mGBA** (GB, GBC y GBA), **melonDS** (DS), **Azahar** (3DS) y el **randomizer**, todas a `Juegos\fangames\_runtimes`.

Los fangames de RPG Maker y Game Maker no necesitan motor en Windows.

**Dolphin y Ryujinx** se instalan a mano, solo si los vas a usar:

- **Dolphin:** baja la versión portable de dolphin-emu.org y descomprime la carpeta `Dolphin-x64` en `Juegos\fangames\_runtimes\dolphin`, de forma que quede `_runtimes\dolphin\Dolphin.exe`.
- **Ryujinx:** baja la versión de Windows de ryujinx.app y descomprímela para que quede `_runtimes\ryujinx\Ryujinx.exe`. Necesita tus `prod.keys` y el firmware de tu consola.

## 3. Añadir los juegos

1. Elige un fangame en la biblioteca y pulsa **⬇ Descargar**. Se abre su web oficial.
2. Bájate la versión **de Windows**.
3. Pulsa **Instalar el .zip** y elige el archivo. El launcher lo descomprime en `Juegos\fangames\<juego>` y lo deja listo. Los `.rar` y `.7z` también valen, porque los abre el `tar` que trae Windows.
4. Dale a **▶ Jugar**.

**ROMs oficiales:** añade la ROM de un cartucho tuyo con **＋ Añadir**. El launcher la reconoce y le pone su carátula.

**Hacks de ROM** (Unbound, Odyssey…): en la ficha de tu ROM base, pulsa **🩹 Aplicar parche**.

**Hacks con parche oficial** (Boundless Black 2): en su ficha pulsa **🩹 Instalar con parche**. El launcher baja el `.xdelta` de la web de su autor, busca tu ROM de Pokémon Negro 2 (USA/Europa, sin parchear) en tus juegos y en Descargas (si no la encuentra, te la pide), comprueba que es la buena y deja el juego listo con melonDS. El `xdelta3` lo baja **Ajustes → Motores**.

> El antivirus a veces pone en cuarentena el `Game.exe` de algún fangame (es un falso positivo típico de RPG Maker). Si un juego no arranca, mira la cuarentena y añade la carpeta `Juegos\fangames` a las exclusiones.

## 4. Configurar

En **Ajustes**:

| Ajuste | Para qué |
|---|---|
| Carpeta de juegos | Por defecto es `C:\Users\<tú>\Juegos\fangames` |
| Tu nombre | El nombre que ve tu compañero en un Duallocke o Soul Link |
| Las mismas teclas en todos los juegos | En Windows solo cambia los emuladores (melonDS y Azahar pasan a las teclas de mGBA: X confirma, Z vuelve, Intro es Start). Los fangames se quedan con las de RPG Maker (C confirma, X vuelve), porque se abren con su propio Game.exe |
| Pantalla completa | Abre los emuladores a pantalla completa. En los fangames, la pantalla completa la pone cada juego, normalmente con Alt+Intro |
| Minimizar mientras juegas | Oculta el launcher hasta que cierras el juego |

Las rutas que usa el launcher:

| Qué | Dónde |
|---|---|
| Juegos, motores y arte | `%USERPROFILE%\Juegos\fangames` |
| Ajustes y manifiestos tuyos | `%APPDATA%\FangamesLauncher` |
| Partidas, seguimientos de Nuzlocke y logs | `%LOCALAPPDATA%\FangamesLauncher` |
| El propio launcher | `%LOCALAPPDATA%\FangamesLauncher\app` |

## 5. Problemas comunes

- **«Es la versión de Linux del juego»:** te bajaste la de Linux. Borra su carpeta, bájate la de Windows y vuelve a pulsar *Instalar el .zip*.
- **«Falta el motor…»:** baja los motores en Ajustes, o pon Dolphin o Ryujinx donde dice el punto 2.
- **El randomizer no abre:** falta Java. Instálalo con `winget install EclipseAdoptium.Temurin.21.JRE`.
- **Un juego se cierra solo:** abre **Log** en su ficha.
