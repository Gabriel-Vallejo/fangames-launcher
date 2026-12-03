# Fangames

Un launcher para los fangames de Pokémon y las ROMs de los juegos oficiales, en **Linux** y en **Windows**. Trae portadas, fichas, Nuzlocke y desafíos, y te deja jugar con tus amigos.

- **Linux:** los fangames de RPG Maker y Pokémon Essentials van con [mkxp-z](https://github.com/mkxp-z/mkxp-z) y los de Game Maker 8 con [OpenGMK](https://github.com/Klisee/Reloaded-OpenGMK), todo nativo y sin Wine. Además, trae parches de compatibilidad para los Essentials antiguos.
- **Windows:** cada fangame se abre con su propio `Game.exe`, igual que con doble clic, pero con la biblioteca, el arte y el seguimiento del launcher.
- **Juegos oficiales, de la 1.ª a la 9.ª generación:** el launcher reconoce la ROM por su cabecera y la abre con mGBA, melonDS, Azahar, Dolphin o Ryujinx. También le pone su carátula y su ficha.
- **Modificar:** tienes el Universal Pokémon Randomizer ZX, parches `.ips/.ups/.bps/.xdelta` y carpetas de mods. Cada versión queda como un juego más.
- **Desafíos:** Nuzlocke, Hardcore, Randomlocke, Duallocke, Soul Link, Wedlocke y Monolocke, con su seguimiento.
- **Con amigos:** el Duallocke y el Soul Link se comparten pasándoos el seguimiento, y hay intercambios y combates online con los emuladores que lo permiten. Está todo en la [guía online](docs/online.md).

## Instalar

| Sistema | Orden | Guía |
|---|---|---|
| Linux | `curl -fsSL https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.sh \| bash` | [docs/guia-linux.md](docs/guia-linux.md) |
| Windows 10/11 | `irm https://raw.githubusercontent.com/Gabriel-Vallejo/fangames-launcher/main/instalar.ps1 \| iex` (en PowerShell) | [docs/guia-windows.md](docs/guia-windows.md) |

Para actualizar, vuelve a ejecutar la misma orden.

## Juegos

El catálogo (`juegos/`) incluye 21 fangames con su ficha y la web oficial de cada uno. **El launcher no reparte juegos.** En la ficha, «Descargar» abre la página del autor; te bajas el `.zip` de tu sistema y, con «Instalar el .zip», el launcher lo descomprime, detecta el motor y lo deja listo.

Las ROMs oficiales y los hacks que se aplican sobre una ROM (Unbound, Odyssey…) necesitan **tu propia copia** del juego. Esa se añade en «＋ Añadir». Los hacks con parche oficial en el catálogo (Boundless Black 2) se instalan solos con «🩹 Instalar con parche»: el launcher baja el parche de la web del autor y lo aplica a tu ROM.

## Para desarrollar

```bash
python3 tests/test_fangames.py     # núcleo, sin ventana
python3 fangames.py lista          # el catálogo y si cada juego está listo
python3 fangames.py                # la ventana (necesita pywebview)
```

| Archivo | Qué hace |
|---|---|
| `fangames.py` | Núcleo y órdenes: catálogo, motores, importar, jugar, desafíos y seguimiento |
| `ventana.py` | Ventana con pywebview (WebKitGTK en Linux, WebView2 en Windows) |
| `fangames_roms.py` | Identifica las ROMs, aplica parches y lleva las reglas del Nuzlocke |
| `fangames_motores.py` | Descarga los motores desde sus releases oficiales |
| `fangames_arte.py` | Portadas y banners con Pillow |
| `web/` | La interfaz |
| `compat/` | Precargas de mkxp-z para los Essentials que no nacieron para él |

Para añadir un juego al catálogo, crea un `.toml` en `juegos/` copiando uno de los que hay. Los campos están en `fangames.py` (`OBLIGATORIOS`, `TEXTOS`, `LISTAS`).

La release `motores` lleva los binarios para Linux de mkxp-z (de su [CI](https://github.com/mkxp-z/mkxp-z/actions)) y de OpenGMK (compilado por `.github/workflows/motores.yml`). Los dos son GPL y su código está en esos enlaces.

Licencia MIT. Pokémon es una marca de Nintendo, Creatures y Game Freak. Este proyecto no está afiliado a ellos, y cada fangame es de sus autores.
