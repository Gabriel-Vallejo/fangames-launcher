#!/usr/bin/env python3
"""fangames — launcher de fangames y juegos de Pokémon para Linux y Windows.

  fangames [anadir|ajustes]          abre el launcher, en esa pestaña si se pide
  fangames lista                     juegos del catálogo y si están listos para jugar
  fangames jugar <id>                arranca un juego sin abrir la ventana
  fangames probar <id> [seg]         (Linux con niri) lo arranca unos segundos, saca captura y dice si funciona
  fangames importar <zip|carpeta|rom> [--nombre N]
                                     lo descomprime, detecta el motor y crea su manifiesto
  fangames instalar <id> <zip|carpeta>
                                     instala un juego del catálogo desde el .zip que te has bajado de su web
  fangames instalar <id> [rom]       los hacks con parche oficial: lo baja y lo aplica a tu ROM (si no la
                                     das, la busca en tus juegos y en Descargas)
  fangames parchear <parche> <rom> <nombre>
                                     aplica un parche (.ips, .ups, .bps, .xdelta) a tu ROM y lo añade
  fangames caratula <id>             descarga la carátula oficial de una ROM (libretro-thumbnails)
  fangames motores [--bajar]         qué motores hay y, con --bajar, descarga los que falten
  fangames accesos                   (Linux) crea un acceso en el menú de aplicaciones para cada juego listo

Cada juego es un .toml: los de serie van en juegos/ junto al launcher y los tuyos (importados o
retocados) en la carpeta de configuración; con el mismo id, el tuyo gana. Los juegos viven en
~/Juegos/fangames/<carpeta>, los motores en _runtimes/ y el arte en _arte/<id>/ (portada, banner, captura).
En Linux los juegos de RPG Maker van con mkxp-z y los de Game Maker 8 con OpenGMK, sin Wine; en Windows
se ejecutan tal cual. Las ROMs oficiales van con su emulador en los dos sistemas."""
import hashlib
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from pathlib import Path

# web/, compat/ y juegos/ van junto al launcher (o dentro del .exe de Windows, que los saca a _MEIPASS)
APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fangames_roms as roms  # noqa: E402

WINDOWS = os.name == "nt"
HOME = Path.home()
if WINDOWS:
    CONFIG = Path(os.environ.get("APPDATA") or HOME / "AppData/Roaming") / "FangamesLauncher"
    DATOS = Path(os.environ.get("LOCALAPPDATA") or HOME / "AppData/Local") / "FangamesLauncher"
    CARPETAS_MODS = {"3ds": CONFIG.parent / "Azahar/load/mods", "switch": CONFIG.parent / "Ryujinx/mods/contents"}
else:
    CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "fangames-launcher"
    DATOS = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "fangames-launcher"
    # carpetas de mods (LayeredFS) que leen los emuladores de 3DS y Switch
    CARPETAS_MODS = {"3ds": HOME / ".local/share/azahar-emu/load/mods", "switch": HOME / ".config/Ryujinx/mods/contents"}
PROPIOS = CONFIG / "juegos"
CATALOGOS = [APP / "juegos", PROPIOS]
AJUSTES = CONFIG / "ajustes.json"
ESTADO = DATOS / "partidas.json"
NUZLOCKE = DATOS / "nuzlocke"
LOGS = DATOS / "logs"
WEB = APP / "web"
ACCESOS = HOME / ".local/share/applications"
LANZADOR = shutil.which("fangames") or "fangames"   # lo que pone en PATH el instalador
DEFAULT_THEME = {"accent": "#e5383b", "accentBright": "#ff5a5f", "accentDark": "#a32a2c", "bone": "#ece8e4",
                 "ash": "#8a8580", "surface": "#0c0c0e", "card": "#1c1c20", "track": "#2a2a30", "kanji": "鱒"}
AJUSTES_POR_DEFECTO = {"carpeta_juegos": str(HOME / "Juegos/fangames"), "minimizar_al_jugar": True,
                       "orden": "recientes", "mostrar_no_listos": True,
                       "pantalla_completa": True, "escalado": "nitido", "jugador": "",
                       "teclas_unificadas": True}
ESCALADOS = {"nitido": 0, "suave": 2, "xbrz": 4}   # smoothScaling de mkxp-z: vecino, bicúbico, xBRZ (pixel art)

OBLIGATORIOS = ("id", "nombre", "motor", "carpeta")
TEXTOS = ("nombre", "motor", "carpeta", "ejecutable", "autor", "version", "descripcion", "color", "logo",
          "fondo", "estado", "web", "descarga", "genero", "idioma", "region", "lanzamiento", "notas", "desafio", "base",
          "parche", "parche_base", "parche_sha256")
LISTAS = ("etiquetas", "caracteristicas", "compat")
RUTAS_DEL_JUEGO = ("ejecutable", "logo", "fondo")   # relativas a la carpeta del juego
ESTADOS = ("jugable", "beta", "en pruebas")
ARTE_FIJO = ("portada", "banner", "captura")         # _arte/<id>/<nombre>.png, por convención
COLORES = ["#3b6fe0", "#e0663b", "#4ac982", "#b45be0", "#e0b43b", "#3bc4e0", "#e03b7a"]


# ── ajustes y carpetas ─────────────────────────────────────────────────────
def ajustes():
    try:
        guardados = json.loads(AJUSTES.read_text())
    except (OSError, ValueError):
        guardados = {}
    return {**AJUSTES_POR_DEFECTO, **{k: v for k, v in guardados.items() if k in AJUSTES_POR_DEFECTO}}


def guardar_ajustes(nuevos):
    """Guarda solo claves conocidas y del tipo correcto; devuelve los ajustes resultantes."""
    actuales = ajustes()
    for clave, valor in nuevos.items():
        if clave in AJUSTES_POR_DEFECTO and type(valor) is type(AJUSTES_POR_DEFECTO[clave]):
            actuales[clave] = valor
    if actuales["orden"] not in ("recientes", "nombre"):
        actuales["orden"] = "recientes"
    if actuales["escalado"] not in ESCALADOS:
        actuales["escalado"] = "nitido"
    AJUSTES.parent.mkdir(parents=True, exist_ok=True)
    escribir_atomico(AJUSTES, json.dumps(actuales, ensure_ascii=False, indent=2))
    configurar()
    return actuales


def configurar():
    """Carpeta de juegos: la variable de entorno manda, luego los ajustes."""
    global JUEGOS, RUNTIMES, ARTE
    JUEGOS = Path(os.environ.get("FANGAMES_DIR") or ajustes()["carpeta_juegos"]).expanduser()
    RUNTIMES = JUEGOS / "_runtimes"
    ARTE = JUEGOS / "_arte"


def escribir_atomico(ruta, texto):
    """Escribe en un temporal nuevo (mkstemp: nunca sigue un enlace que ya estuviera ahí) y lo renombra."""
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


configurar()


# ── motores ────────────────────────────────────────────────────────────────
COMPAT = {   # parches de precarga de mkxp-z para juegos de RPG Maker que no nacieron para él
    "win32": ["scripts/preload/win32_wrap.rb", "@win32_ventana.rb"],   # llamadas a la API de Windows
    "ruby18": ["scripts/preload/ruby_classic_wrap.rb", "@ruby18.rb"],  # Essentials antiguos, de Ruby 1.8
    "discord": ["@discord.rb"],                                         # plugin de Discord sin rescue
}


def _mkxp_json(juego, carpeta):
    """Reescribe mkxp.json desde el original del autor (guardado como mkxp.json.original) con la pantalla y el
    escalado de los ajustes y, si el manifiesto pide `compat`, las precargas y el soundfont."""
    compat, prefs = juego.get("compat", []), ajustes()
    actual, original = carpeta / "mkxp.json", carpeta / "mkxp.json.original"
    if actual.exists() and not original.exists():
        shutil.copy2(actual, original)
    base = original.read_text(encoding="utf-8", errors="replace") if original.exists() else "{\n}"
    # se adapta al monitor: pantalla completa (o ventana redimensionable) sin deformar y con el filtro elegido
    extra = [f'    "fullscreen": {json.dumps(prefs["pantalla_completa"])},', '    "winResizable": true,',
             '    "fixedAspectRatio": true,', f'    "smoothScaling": {ESCALADOS[prefs["escalado"]]},']
    if compat or prefs["teclas_unificadas"]:
        precargas = ["scripts/preload/mkxp_wrap.rb"]
        for nombre in compat:
            precargas += [str(APP / "compat" / p[1:]) if p.startswith("@") else p for p in COMPAT[nombre]]
        if prefs["teclas_unificadas"]:            # la última: traduce también lo que contesta win32_wrap
            precargas.append(str(APP / "compat/teclas.rb"))
        extra.append(f'    "preloadScript": {json.dumps(list(dict.fromkeys(precargas)))},')
    soundfont = next((f for f in (RUNTIMES / "soundfont/soundfont.sf2", Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
                                  Path("/usr/share/soundfonts/default.sf2")) if f.exists()), None)
    if not re.search(r'^\s*"midiSoundFont"', base, re.M) and soundfont:
        extra.append(f'    "midiSoundFont": {json.dumps(str(soundfont))},')
    # lo del autor que choca con lo nuestro se comenta, y lo nuestro va tras la primera llave
    # (mkxp-z admite comentarios y comas sobrantes)
    for clave in re.findall(r'"(\w+)":', "\n".join(extra)):
        base = re.sub(rf'^(\s*)("{clave}"\s*:)', r"\1// (fangames-launcher) \2", base, flags=re.M)
    llave = base.index("{") + 1
    escribir_atomico(actual, "// Generado por fangames-launcher a partir de mkxp.json.original\n"
                     + base[:llave] + "\n" + "\n".join(extra) + base[llave:])


def _preparar_mkxp(juego, carpeta):
    """mkxp-z toma como juego la carpeta de su ejecutable: se enlaza dentro del juego sin copiar nada."""
    _mkxp_json(juego, carpeta)
    base = RUNTIMES / "mkxp-z"
    origen, destino = base / "mkxp-z.x86_64", carpeta / "mkxp-z.x86_64"
    if not destino.exists() or destino.stat().st_ino != origen.stat().st_ino:
        destino.unlink(missing_ok=True)
        try:
            os.link(origen, destino)          # enlace duro: /proc/self/exe apunta a la carpeta del juego
        except OSError:
            shutil.copy2(origen, destino)     # en otro disco no queda otra que copiarlo
    for sub in ("stdlib", "scripts"):
        enlace = carpeta / sub
        if not enlace.exists() and (base / sub).is_dir():
            enlace.symlink_to(base / sub)


def _preparar_nativo(juego, carpeta):
    """Solo ejecuta un ELF que esté de verdad dentro del juego (sin escapar por enlaces) y solo le añade u+x."""
    exe = (carpeta / juego["ejecutable"]).resolve()
    if not exe.is_relative_to(carpeta.resolve()) or not es_ejecutable_linux(exe) or exe.stat().st_uid != os.getuid():  # noqa
        raise RuntimeError(f"{juego['ejecutable']} no es un ejecutable de Linux tuyo dentro de la carpeta del juego")
    exe.chmod(exe.stat().st_mode | 0o100)


MOTORES = {
    "mkxp-z": {
        "nombre": "mkxp-z", "para": "RPG Maker XP/VX/VX Ace y Pokémon Essentials",
        "runtime": lambda: RUNTIMES / "mkxp-z/mkxp-z.x86_64",
        "preparar": _preparar_mkxp, "app_id": r"^mkxp-z",
        # con escala fraccionaria (1.5) el SDL de mkxp-z pinta el juego en una esquina y choca con wp_viewport:
        # sin HiDPI pinta a tamaño lógico y niri lo escala a la pantalla entera
        "entorno": {"SDL_VIDEO_HIGHDPI_DISABLED": "1"},
        "orden": lambda juego, carpeta: [str(carpeta / "mkxp-z.x86_64")],
    },
    "opengmk": {
        "nombre": "OpenGMK", "para": "Game Maker 8",
        "runtime": lambda: RUNTIMES / "opengmk/gm8emulator",
        "preparar": None, "app_id": r"(?i)opengmk|gm8emulator",
        "orden": lambda juego, carpeta: [str(RUNTIMES / "opengmk/gm8emulator"), str(carpeta / juego["ejecutable"])],
    },
    "nativo": {
        "nombre": "Linux nativo", "para": "juegos que ya traen su versión para Linux (AppImage o binario)",
        "runtime": lambda: Path("/bin/sh"),   # no hace falta motor: el juego es el ejecutable
        "app_id": r"^mkxp-z",               # para reconocer su ventana si la abre un proceso nieto
        "preparar": lambda juego, carpeta: _preparar_nativo(juego, carpeta),
        # casi todos son mkxp-z empaquetado por su autor, con el mismo choque de HiDPI en Wayland
        "entorno": {"SDL_VIDEO_HIGHDPI_DISABLED": "1"},
        "orden": lambda juego, carpeta: [str(carpeta / juego["ejecutable"])],
    },
    "gba": {
        "nombre": "mGBA", "para": "Game Boy, Game Boy Color y Game Boy Advance (1.ª a 3.ª generación)",
        # el del sistema si lo hay; si no, la AppImage que baja «fangames motores --bajar»
        "runtime": lambda: Path(shutil.which("mgba-qt") or RUNTIMES / "mgba/mGBA.AppImage"),
        "preparar": None, "app_id": r"(?i)mgba",
        "orden": lambda juego, carpeta: [str(MOTORES["gba"]["runtime"]()),
                                         *(["-f"] if ajustes()["pantalla_completa"] else []),
                                         str(carpeta / juego["ejecutable"])],
    },
    "nds": {
        "nombre": "melonDS", "para": "Nintendo DS (4.ª y 5.ª generación)",
        "runtime": lambda: RUNTIMES / "melonds/melonDS-x86_64.AppImage",
        "preparar": None, "app_id": r"(?i)melonds", "entorno": {"SDL_VIDEO_HIGHDPI_DISABLED": "1"},
        "orden": lambda juego, carpeta: [str(RUNTIMES / "melonds/melonDS-x86_64.AppImage"),
                                         *(["-f"] if ajustes()["pantalla_completa"] else []),
                                         str(carpeta / juego["ejecutable"])],
    },
    "3ds": {
        "nombre": "Azahar", "para": "Nintendo 3DS (6.ª y 7.ª generación); ROMs descifradas",
        "runtime": lambda: RUNTIMES / "azahar/azahar.AppImage",
        "preparar": None, "app_id": r"(?i)azahar",
        "orden": lambda juego, carpeta: [str(RUNTIMES / "azahar/azahar.AppImage"),
                                         *(["-f"] if ajustes()["pantalla_completa"] else []),
                                         str(carpeta / juego["ejecutable"])],
    },
    "gamecube": {
        "nombre": "Dolphin", "para": "GameCube y Wii (Colosseum, XD, Battle Revolution)",
        "runtime": lambda: Path(shutil.which("dolphin-emu") or "/usr/bin/dolphin-emu"),
        "preparar": None, "app_id": r"(?i)dolphin",
        "orden": lambda juego, carpeta: ["dolphin-emu", "-b", "-e", str(carpeta / juego["ejecutable"])],
    },
    "switch": {
        "nombre": "Ryujinx", "para": "Nintendo Switch (Let's Go a Escarlata/Púrpura); necesita tus claves y firmware",
        "runtime": lambda: Path(shutil.which("ryujinx") or "/usr/bin/ryujinx"),
        "preparar": None, "app_id": r"(?i)ryujinx",
        "orden": lambda juego, carpeta: ["ryujinx", *(["--fullscreen"] if ajustes()["pantalla_completa"] else []),
                                         str(carpeta / juego["ejecutable"])],
    },
    "wine": {
        "nombre": "Wine", "para": "último recurso, para lo que no tiene motor nativo",
        "runtime": lambda: Path(shutil.which("wine") or "/usr/bin/wine"),
        "preparar": None,
        "orden": lambda juego, carpeta: ["wine", str(carpeta / juego["ejecutable"])],
    },
}


# En Windows los juegos de PC (RPG Maker, Game Maker, lo que traiga su .exe) se ejecutan tal cual, sin capa
# de compatibilidad, y los emuladores son los portables que baja «fangames motores --bajar» a _runtimes/.
EMULADORES_WINDOWS = {"gba": "mgba/mGBA.exe", "nds": "melonds/melonDS.exe", "3ds": "azahar/azahar.exe",
                      "gamecube": "dolphin/Dolphin.exe", "switch": "ryujinx/Ryujinx.exe"}


def _orden_pc(juego, carpeta):
    return [str(carpeta / (juego.get("ejecutable") or "Game.exe"))]


def _orden_emulador_windows(clave):
    linux = MOTORES[clave]["orden"]
    return lambda juego, carpeta: [str(RUNTIMES / EMULADORES_WINDOWS[clave]), *linux(juego, carpeta)[1:]]


if WINDOWS:
    for _clave, _para in (("mkxp-z", "RPG Maker XP/VX/VX Ace y Pokémon Essentials (su Game.exe)"),
                          ("opengmk", "Game Maker 8 (su .exe)"), ("wine", "juegos de Windows (su .exe)")):
        MOTORES[_clave] = {"nombre": "Windows", "para": _para, "runtime": lambda: Path(sys.executable),
                           "preparar": None, "orden": _orden_pc}
    MOTORES["nativo"] = {**MOTORES["nativo"], "runtime": lambda: Path("versión de Linux"), "preparar": None}
    for _clave in EMULADORES_WINDOWS:
        MOTORES[_clave] = {**MOTORES[_clave], "entorno": {}, "orden": _orden_emulador_windows(_clave),
                           "runtime": (lambda c=_clave: RUNTIMES / EMULADORES_WINDOWS[c])}


GUIA_ONLINE = "https://github.com/Gabriel-Vallejo/fangames-launcher/blob/main/docs/online.md"
# cómo jugar con amigos según el motor; el seguimiento compartido (Duallocke, Soul Link) vale para todos
ONLINE = {
    "3ds": "Intercambios y combates por Internet con las salas de Azahar: uno crea la sala (Multijugador › Crear "
           "sala) y el resto se une. En el juego se usa el modo inalámbrico local, como si estuvierais juntos.",
    "nds": "Intercambios y combates con Wiimmfi, que sustituye a la Conexión Wi-Fi de Nintendo: se configura una "
           "vez el DNS en el juego. También vale el multijugador local de melonDS sobre una red tipo Tailscale.",
    "gamecube": "Netplay de Dolphin (Herramientas › Netplay): uno aloja y el otro se conecta con su código.",
    "switch": "Multijugador LDN de Ryujinx: el modo inalámbrico local del juego funciona por Internet.",
    "gba": "mGBA no tiene cable link por Internet. Podéis hacer un Duallocke o Soul Link compartiendo el seguimiento.",
}
ONLINE_PC = "Los fangames de RPG Maker y Game Maker no traen juego en red. Podéis hacer un Duallocke o Soul Link " \
            "compartiendo el seguimiento."


def estado_motores():
    return [{"id": k, "nombre": m["nombre"], "para": m["para"], "ruta": str(m["runtime"]()),
             "listo": m["runtime"]().exists()} for k, m in MOTORES.items()]


# ── catálogo ───────────────────────────────────────────────────────────────
def ruta_segura(relativa):
    """Ruta relativa que no sale de la carpeta del juego."""
    p = Path(relativa)
    return bool(relativa) and not p.is_absolute() and ".." not in p.parts


def validar(datos):
    """Errores del manifiesto, en español (lista vacía si está bien)."""
    errores = [f"falta «{c}»" for c in OBLIGATORIOS if not datos.get(c)]
    errores += [f"«{c}» tiene que ser texto" for c in TEXTOS if c in datos and not isinstance(datos[c], str)]
    errores += [f"«{c}» tiene que ser una lista de textos" for c in LISTAS
                if c in datos and not (isinstance(datos[c], list) and all(isinstance(x, str) for x in datos[c]))]
    if errores:
        return errores
    if not str(datos["id"]).replace("-", "").isalnum():
        errores.append("el id solo admite letras, números y guiones")
    if datos["motor"] not in MOTORES:
        errores.append(f"motor desconocido «{datos['motor']}» (hay {', '.join(MOTORES)})")
    elif datos["motor"] in roms.EXTENSIONES and not str(datos.get("ejecutable", "")).lower().endswith(
            roms.EXTENSIONES[datos["motor"]]):
        errores.append(f"el motor {datos['motor']} necesita «ejecutable» con una ROM "
                       f"{'/'.join(roms.EXTENSIONES[datos['motor']])}")
    elif datos["motor"] != "mkxp-z" and not datos.get("ejecutable"):
        errores.append(f"el motor {datos['motor']} necesita «ejecutable»")
    errores += [f"«{c}» tiene que ser una ruta dentro de la carpeta del juego"
                for c in RUTAS_DEL_JUEGO if datos.get(c) and not ruta_segura(datos[c])]
    if any(c not in COMPAT for c in datos.get("compat", [])):
        errores.append(f"compat desconocido (hay {', '.join(COMPAT)})")
    if "oficial" in datos and not isinstance(datos["oficial"], bool):
        errores.append("«oficial» tiene que ser true o false")
    if datos.get("parche"):   # hack que se instala parcheando una ROM tuya con el parche oficial de su autor
        if not datos["parche"].startswith("https://"):
            errores.append("«parche» tiene que ser un enlace https:// al parche oficial")
        if datos["motor"] not in roms.EXTENSIONES:
            errores.append("«parche» solo vale para juegos en ROM")
        if not re.fullmatch(r"[0-9a-fA-F]{8}", datos.get("parche_base", "")):
            errores.append("«parche» necesita «parche_base»: el CRC32 de la ROM base (8 cifras hexadecimales)")
    if datos.get("parche_sha256") and not re.fullmatch(r"[0-9a-fA-F]{64}", datos["parche_sha256"]):
        errores.append("«parche_sha256» tiene que ser un SHA-256 (64 cifras hexadecimales)")
    if datos.get("estado", "jugable") not in ESTADOS:
        errores.append(f"estado desconocido «{datos['estado']}» (hay {', '.join(ESTADOS)})")
    return errores


def carpeta_de(juego):
    p = Path(juego["carpeta"]).expanduser()
    return p if p.is_absolute() else JUEGOS / p


def leer_catalogo():
    """Juegos válidos por id (los de ~/.config pisan a los de serie) y avisos de los que no lo son."""
    juegos, avisos = {}, []
    for directorio in CATALOGOS:
        for archivo in sorted(directorio.glob("*.toml")):
            try:
                datos = tomllib.loads(archivo.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                avisos.append(f"{archivo.name}: no se puede leer ({e})")
                continue
            errores = validar(datos)
            if errores:
                avisos.append(f"{archivo.name}: {'; '.join(errores)}")
                continue
            juegos[datos["id"]] = datos
    return juegos, avisos


def estado():
    try:
        return json.loads(ESTADO.read_text())
    except (OSError, ValueError):
        return {}


def ficha(juego, registro=None):
    """Lo que la interfaz necesita de un juego: el manifiesto más su estado real en disco."""
    carpeta = carpeta_de(juego)
    motor = MOTORES[juego["motor"]]
    instalado = carpeta.is_dir() \
        and (juego["motor"] != "mkxp-z" or (carpeta / "Game.ini").exists()) \
        and (not juego.get("ejecutable") or (carpeta / juego["ejecutable"]).is_file())
    motor_listo = motor["runtime"]().exists()
    r = (registro or {}).get(juego["id"], {})

    def uri(p):
        return f"{p.as_uri()}?v={int(p.stat().st_mtime)}" if p and p.is_file() else None   # ?v= rompe la caché

    arte = {nombre: uri(ARTE / juego["id"] / f"{nombre}.png") for nombre in ARTE_FIJO}
    return {
        **{k: v for k, v in juego.items() if k not in RUTAS_DEL_JUEGO},
        **arte,
        "estado": juego.get("estado", "jugable"),
        "etiquetas": juego.get("etiquetas", []),
        "caracteristicas": juego.get("caracteristicas", []),
        "motor_nombre": motor["nombre"],
        "ruta": str(carpeta),
        "logo": uri(carpeta / juego["logo"]) if juego.get("logo") else None,
        "fondo": uri(carpeta / juego["fondo"]) if juego.get("fondo") else None,
        "instalado": instalado,
        "motor_listo": motor_listo,
        "listo": instalado and motor_listo,
        "ultima_vez": r.get("ultima_vez"),
        "minutos": r.get("minutos", 0),
        "rom": juego["motor"] in roms.EXTENSIONES,
        "oficial": juego.get("oficial", False),
        "randomizable": juego["motor"] in roms.RANDOMIZABLES,
        "mods": juego["motor"] in CARPETAS_MODS,
        "nuzlocke": cargar_nuzlocke(juego["id"]),
        "desafios": {k: [v[0], v[1]] for k, v in roms.DESAFIOS.items()} if juego["motor"] in roms.EXTENSIONES else {},
        "online": ONLINE.get(juego["motor"], ONLINE_PC),
        "guia_online": GUIA_ONLINE,
        "descarga": juego.get("descarga") or juego.get("web"),
        "parche": bool(juego.get("parche")),
    }


def cargar_nuzlocke(id_juego):
    try:
        return roms.limpiar_nuzlocke(json.loads((NUZLOCKE / f"{id_juego}.json").read_text()))
    except (OSError, ValueError):
        return roms.limpiar_nuzlocke(None)


def guardar_nuzlocke(id_juego, datos):
    if not str(id_juego).replace("-", "").isalnum():
        raise ValueError("id de juego no válido")
    NUZLOCKE.mkdir(parents=True, exist_ok=True)
    limpio = roms.limpiar_nuzlocke(datos)
    escribir_atomico(NUZLOCKE / f"{id_juego}.json", json.dumps(limpio, ensure_ascii=False, indent=2))
    return limpio


FORMATO_SEGUIMIENTO = "fangames-seguimiento/1"


def exportar_nuzlocke(juego):
    """El seguimiento listo para mandárselo a un amigo (Duallocke, Soul Link): un .json pequeño."""
    jugador = ajustes()["jugador"].strip() or os.environ.get("USERNAME") or os.environ.get("USER") or "Jugador"
    datos = cargar_nuzlocke(juego["id"])
    datos.pop("companero")
    return {"formato": FORMATO_SEGUIMIENTO, "jugador": jugador[:40], "juego": juego["nombre"], "nuzlocke": datos}


def importar_companero(juego, ruta):
    """Lee el .json que te ha pasado tu amigo y lo une a tu seguimiento."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8")[:2_000_000])
    except (OSError, ValueError) as e:
        raise ValueError(f"no puedo leer ese archivo: {e}") from e
    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_SEGUIMIENTO:
        raise ValueError("ese archivo no es un seguimiento exportado desde el launcher")
    unido = roms.unir_companero(cargar_nuzlocke(juego["id"]), datos.get("nuzlocke"), datos.get("jugador") or "Compañero")
    return guardar_nuzlocke(juego["id"], unido)


def randomizar(juego):
    """Abre el Universal Pokemon Randomizer ZX (Java) para crear una versión aleatoria o Nuzlocke del juego."""
    jar = RUNTIMES / "randomizer/PokeRandoZX.jar"
    if juego["motor"] not in roms.RANDOMIZABLES:
        raise RuntimeError("el randomizer solo admite juegos de GB, GBA, NDS y 3DS (1.ª a 7.ª generación)")
    if not jar.exists() or not shutil.which("java"):
        raise RuntimeError(f"falta el randomizer en {jar} o Java")
    return subprocess.Popen(["java", "-Xmx4096M", "-jar", str(jar)], cwd=jar.parent, start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def hacer_arte(juego, fondo):
    """Portada y banner con fangames_arte (Pillow); sin Pillow no hay arte, pero el juego se añade igual."""
    try:
        import fangames_arte as arte
    except ImportError:
        return False
    arte.JUEGOS = JUEGOS
    return arte.main([juego["id"], "--fondo", str(fondo), "--titulo", " ", "--color", juego.get("color", "#e5383b")]) == 0


def buscar_caratula(juego, avisar=print):
    """Carátula oficial de libretro-thumbnails (por el nombre No-Intro de la ROM) como portada; el banner no se toca."""
    rom = Path(juego.get("ejecutable") or "")
    sistema = roms.SISTEMAS_CARATULA.get(rom.suffix.lower())
    if not sistema:
        return False
    for nombre in roms.nombres_caratula(rom):
        url = (f"https://raw.githubusercontent.com/libretro-thumbnails/{sistema}/master/Named_Boxarts/"
               + urllib.parse.quote(nombre + ".png"))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fangames-launcher"}), timeout=20) as r:
                imagen = r.read(20_000_000)
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
        if not imagen.startswith(b"\x89PNG"):
            continue
        arte = ARTE / juego["id"]
        arte.mkdir(parents=True, exist_ok=True)
        banner = arte / "banner.png"
        guardado = banner.read_bytes() if banner.exists() else None
        with tempfile.TemporaryDirectory() as tmp:          # en Windows un archivo abierto no se puede reabrir
            (Path(tmp) / "caja.png").write_bytes(imagen)
            hacer_arte(juego, Path(tmp) / "caja.png")
        if guardado:                                   # el banner de la pantalla de título queda mejor que la caja
            banner.write_bytes(guardado)
        avisar("Carátula oficial descargada.")
        return True
    return False


def copiar_rom(origen, destino):
    """En Linux, copia con reflink (en btrfs no ocupa el doble); en Windows, copia normal."""
    if not WINDOWS and shutil.which("cp"):
        r = subprocess.run(["cp", "--reflink=auto", str(origen), str(destino)], capture_output=True, text=True)
        if r.returncode:
            raise OSError(r.stderr.strip()[:200])
    else:
        shutil.copy2(origen, destino)


def crear_desafio(juego, tipo, avisar=print):
    """Una versión aparte del juego para un desafío (Nuzlocke, Randomlocke…), como si fuera un hack: su propia ROM
    (copia con reflink, sin ocupar el doble en btrfs), su ficha en Fangames y el seguimiento ya en marcha."""
    if tipo not in roms.DESAFIOS:
        raise ValueError("desafío desconocido")
    if juego["motor"] not in roms.EXTENSIONES:
        raise ValueError("los desafíos son para juegos en ROM")
    nombre_desafio, descripcion, reglas = roms.DESAFIOS[tipo]
    juegos, _ = leer_catalogo()
    base_id = slug(f"{juego['id']}-{tipo}")
    id_nuevo, n = base_id, 2
    while id_nuevo in juegos or (JUEGOS / id_nuevo).exists():
        id_nuevo, n = f"{base_id}-{n}", n + 1
    destino = JUEGOS / id_nuevo
    destino.mkdir(parents=True)
    avisar(f"Copiando la ROM para el {nombre_desafio}…")
    try:
        copiar_rom(carpeta_de(juego) / juego["ejecutable"], destino / juego["ejecutable"])
    except OSError as e:
        shutil.rmtree(destino, ignore_errors=True)
        raise ValueError(f"no he podido copiar la ROM: {e}") from e
    datos = {**{k: v for k, v in juego.items() if k not in ("id", "carpeta", "oficial", "notas", "logo", "fondo")},
             "id": id_nuevo, "nombre": f"{juego['nombre']} · {nombre_desafio}", "carpeta": id_nuevo,
             "descripcion": descripcion, "estado": "jugable", "oficial": False, "desafio": tipo, "base": juego["id"],
             "etiquetas": [nombre_desafio, *juego.get("etiquetas", [])]}
    escribir_manifiesto(datos, PROPIOS / f"{id_nuevo}.toml")
    for imagen in ("portada.png", "banner.png", "captura.png"):
        if (ARTE / juego["id"] / imagen).is_file():
            (ARTE / id_nuevo).mkdir(parents=True, exist_ok=True)
            shutil.copy2(ARTE / juego["id"] / imagen, ARTE / id_nuevo / imagen)
    guardar_nuzlocke(id_nuevo, roms.nuzlocke_de_desafio(tipo))
    avisar(f"Creado «{datos['nombre']}». Lo tienes en Fangames con el seguimiento en marcha.")
    if "aleatorio" in reglas:
        randomizar(datos)
        avisar(f"Abro el randomizer: carga y guarda la ROM aleatoria ENCIMA de {destino / juego['ejecutable']}")
    return id_nuevo


def biblioteca():
    juegos, avisos = leer_catalogo()
    registro, prefs = estado(), ajustes()
    fichas = [ficha(j, registro) for j in juegos.values()]
    if not prefs["mostrar_no_listos"]:
        fichas = [f for f in fichas if f["listo"]]
    if prefs["orden"] == "nombre":
        fichas.sort(key=lambda f: f["nombre"].lower())
    else:
        fichas.sort(key=lambda f: (not f["listo"], -(f["ultima_vez"] or 0), f["nombre"].lower()))
    return {"juegos": fichas, "avisos": avisos}


# ── jugar ──────────────────────────────────────────────────────────────────
def por_que_no(juego):
    f = ficha(juego)
    if not f["instalado"]:
        return f"no encuentro el juego en {f['ruta']}"
    if WINDOWS and juego["motor"] == "nativo":
        return "es la versión de Linux del juego: bájate la de Windows e instálala desde su ficha"
    if not f["motor_listo"]:
        return f"falta el motor {f['motor_nombre']} en {MOTORES[juego['motor']]['runtime']()}"
    return None


def lanzar(juego):
    """Arranca el juego en su propia sesión y devuelve el proceso; la salida va a un log por juego."""
    problema = por_que_no(juego)
    if problema:
        raise RuntimeError(problema)
    carpeta = carpeta_de(juego)
    motor = MOTORES[juego["motor"]]
    if motor["preparar"]:
        motor["preparar"](juego, carpeta)
    if ajustes()["teclas_unificadas"]:
        try:
            import fangames_teclas
            fangames_teclas.aplicar(juego["motor"], RUNTIMES)
        except (OSError, UnicodeDecodeError):
            pass   # las teclas son una comodidad: si no se puede escribir la configuración, se juega igual
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(LOGS / f"{juego['id']}.log", "w") as log:
        aparte = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
        return subprocess.Popen(motor["orden"](juego, carpeta), cwd=carpeta, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env={**os.environ, **motor.get("entorno", {})}, **aparte)


def apuntar_partida(id_juego, inicio, fin):
    registro = estado()
    r = registro.setdefault(id_juego, {})
    r["ultima_vez"] = int(inicio)
    r["minutos"] = r.get("minutos", 0) + max(0, round((fin - inicio) / 60))
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    escribir_atomico(ESTADO, json.dumps(registro, ensure_ascii=False, indent=2))


def jugar(juego, al_terminar=None):
    """Lanza y, en un hilo, espera a que acabe para apuntar el tiempo jugado."""
    inicio = time.time()
    proceso = lanzar(juego)

    def esperar():
        codigo = proceso.wait()
        apuntar_partida(juego["id"], inicio, time.time())
        if al_terminar:
            al_terminar(juego["id"], codigo)

    hilo = threading.Thread(target=esperar, daemon=al_terminar is not None)
    hilo.start()
    return hilo


def ventanas_niri():
    if WINDOWS or not shutil.which("niri"):
        return []
    try:
        return json.loads(subprocess.run(["niri", "msg", "--json", "windows"], capture_output=True,
                                         text=True, timeout=5).stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def descendientes(pid):
    """Pids de los procesos hijos, nietos… de `pid` (leyendo /proc; fuera de Linux, ninguno)."""
    hijos = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            campos = stat.read_text().rsplit(")", 1)[1].split()
            hijos.setdefault(int(campos[1]), []).append(int(stat.parent.name))
        except (OSError, IndexError, ValueError):
            continue
    vistos, pendientes = set(), [pid]
    while pendientes:
        for hijo in hijos.get(pendientes.pop(), []):
            if hijo not in vistos:
                vistos.add(hijo)
                pendientes.append(hijo)
    return vistos


def ventana_de(pid, previas=(), app_id=None):
    """Ventana de niri del juego: la de su pid o, si va por XWayland (otro pid), una nueva con el app_id del motor.
    Nunca otra ventana cualquiera: la captura no debe sacar lo que tengas abierto."""
    ventanas = ventanas_niri()
    familia = {pid} | descendientes(pid)   # una AppImage o un lanzador abren el juego como proceso hijo
    propia = next((v["id"] for v in ventanas if v.get("pid") in familia), None)
    if propia or not app_id:
        return propia
    return next((v["id"] for v in ventanas if v["id"] not in previas and re.search(app_id, v.get("app_id") or "")), None)


def cerrar(proceso):
    """Cierra el juego y lo que haya abierto (AppImage, lanzadores…)."""
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
        return
    os.killpg(proceso.pid, signal.SIGTERM)
    try:
        proceso.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(proceso.pid, signal.SIGKILL)


def probar(juego, segundos=15):
    """Arranca el juego, espera, saca captura de su ventana (si hay niri) y lo cierra. No apunta partida."""
    previas = {v["id"] for v in ventanas_niri()}
    proceso = lanzar(juego)
    limite = time.time() + segundos
    ventana = None
    while time.time() < limite and proceso.poll() is None:
        time.sleep(1)
        ventana = ventana or ventana_de(proceso.pid, previas, MOTORES[juego["motor"]].get("app_id"))
    captura = None
    if ventana and proceso.poll() is None:
        destino = ARTE / juego["id"] / "captura.png"
        destino.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["niri", "msg", "action", "screenshot-window", "--id", str(ventana), "--path", str(destino)],
                       capture_output=True, timeout=10)
        time.sleep(1.5)                                      # niri escribe la captura en segundo plano
        captura = str(destino) if destino.exists() else None
        portada = ARTE / juego["id"] / "portada.png"
        if captura and not portada.exists():
            hacer_arte(juego, Path(captura))   # sin arte propio, la pantalla de título hace de portada y de banner
    sigue_vivo = proceso.poll() is None
    if sigue_vivo:
        cerrar(proceso)
    lineas = (LOGS / f"{juego['id']}.log").read_text(errors="replace").splitlines()
    log = lineas[-25:]
    error = next((l.strip() for l in lineas if re.search(r"\((?:\w+Error|NoMethodError|NameError|Errno::\w+)\)\s*$", l)), None)
    return {"ok": sigue_vivo and not error, "error": error, "ventana": ventana is not None, "captura": captura, "log": log,
            "codigo": None if sigue_vivo else proceso.returncode}


def escribir_accesos():
    """Un .desktop por juego listo, para abrirlo desde el menú de aplicaciones (solo Linux)."""
    if WINDOWS:
        return []
    ACCESOS.mkdir(parents=True, exist_ok=True)
    juegos, _ = leer_catalogo()
    hechos = []
    for juego in juegos.values():
        f = ficha(juego)
        if not f["listo"]:
            continue
        portada = ARTE / juego["id"] / "portada.png"
        logo = carpeta_de(juego) / juego["logo"] if juego.get("logo") else None
        icono = portada if portada.is_file() else logo if logo and logo.is_file() else "applications-games"
        texto = "\n".join([
            "[Desktop Entry]", "Type=Application", f"Name={juego['nombre']}",
            f"Comment={juego.get('descripcion', 'Fangame')} · {f['motor_nombre']}",
            f"Exec={LANZADOR} jugar {juego['id']}", f"Icon={icono}",
            "Terminal=false", "Categories=Game;", f"Keywords=fangame;{juego['id']};", ""])
        destino = ACCESOS / f"fangame-{juego['id']}.desktop"
        destino.write_text(texto)
        hechos.append(destino)
    return hechos


# ── importar ───────────────────────────────────────────────────────────────
def slug(texto):
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:40] or "juego"


def extraer_zip(zip_path, destino):
    """Descomprime rechazando rutas que salgan de `destino` (zip slip)."""
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if not info.flag_bits & 0x800:   # zip de Windows sin UTF-8: los nombres van en cp850, no en cp437
                try:
                    info.filename = info.filename.encode("cp437").decode("cp850", errors="replace")
                except UnicodeEncodeError:
                    pass                     # ya vino bien (campo extra de ruta Unicode)
            nombre = info.filename
            partes = Path(nombre.replace("\\", "/")).parts
            if not nombre or nombre.startswith(("/", "\\")) or ".." in partes or ":" in (partes[0] if partes else ""):
                raise ValueError(f"el zip trae una ruta peligrosa: {nombre}")
        for info in z.infolist():
            z.extract(info, destino)


def extraer_otro(archivo, destino):
    """.rar y .7z con bsdtar (libarchive), que por defecto no escribe fuera del destino ni sigue rutas absolutas."""
    tar = shutil.which("bsdtar") or (WINDOWS and shutil.which("tar"))   # el tar de Windows 10/11 es bsdtar
    if not tar:
        raise ValueError("para .rar o .7z hace falta bsdtar (paquete libarchive)")
    lista = subprocess.run([tar, "-tvf", str(archivo)], capture_output=True, text=True)
    if any(l.startswith(("l", "h")) or " link to " in l for l in lista.stdout.splitlines()):
        raise ValueError("el archivo trae enlaces (simbólicos o duros), no lo descomprimo")
    r = subprocess.run([tar, "-xf", str(archivo), "-C", str(destino)], capture_output=True, text=True)
    if r.returncode:
        raise ValueError(f"no he podido descomprimirlo: {r.stderr.strip()[:200]}")


def aplanar(carpeta):
    """Si todo vino dentro de una única subcarpeta, sube su contenido un nivel."""
    hijos = [h for h in carpeta.iterdir() if h.name != "__MACOSX"]
    if len(hijos) == 1 and hijos[0].is_dir():
        unica = hijos[0].rename(carpeta / f".aplanando-{os.getpid()}")   # por si dentro hay otra con su mismo nombre
        for h in list(unica.iterdir()):
            h.rename(carpeta / h.name)
        unica.rmdir()


def compat_necesaria(*archivos):
    """Mira los scripts (zlib dentro de Marshal) buscando lo que en Linux/Ruby 3 rompe un juego de RPG Maker."""
    datos = b"".join(a.read_bytes() for a in archivos if a.is_file())
    texto = bytearray(datos[:64_000_000])   # los .rb sueltos van en claro; los .rxdata, comprimidos dentro
    for n, m in enumerate(re.finditer(rb"\x78[\x01\x5e\x9c\xda]", datos)):
        if n >= 5000 or len(texto) >= 64_000_000:       # tope: un archivo hostil no puede inflarse sin fin
            break
        try:
            texto += zlib.decompressobj().decompress(datos[m.start():m.start() + 4_000_000], 4_000_000)
        except zlib.error:
            continue
    compat = []
    if re.search(rb"Win32API\.new\(\s*['\"](?:kernel32|user32|gdi32)", texto, re.I):
        compat.append("win32")
    if b"Thread.critical" in texto:   # señal clara de un Essentials de la era Ruby 1.8
        compat.append("ruby18")
    if re.search(rb"MiniFFI\.new\(\s*DLL", texto) and b"DiscordAPI" in texto and b"rescue" not in texto[texto.find(b"MiniFFI.new"):texto.find(b"MiniFFI.new") + 600]:
        compat.append("discord")
    return compat


def raiz_del_juego(carpeta):
    """La carpeta con Game.ini más cercana a la raíz (hasta 3 niveles); si no hay, la propia carpeta."""
    if (carpeta / "Game.ini").exists():
        return carpeta
    candidatas = [g.parent for g in carpeta.rglob("Game.ini") if len(g.relative_to(carpeta).parts) <= 4]
    return min(candidatas, key=lambda c: len(c.parts)) if candidatas else carpeta


def es_ejecutable_linux(ruta):
    """AppImage o binario ELF (lo que trae un juego que ya tiene versión para Linux)."""
    try:
        with open(ruta, "rb") as f:
            return ruta.is_file() and f.read(4) == b"\x7fELF"
    except OSError:
        return False


def detectar_motor(carpeta):
    """Mira los archivos (sin ejecutar nada) y propone motor, ejecutable y pistas."""
    pistas = []
    encontradas = sorted(p for p in carpeta.iterdir() if p.is_file() and roms.motor_de(p))
    if encontradas:
        rom = encontradas[0]
        motor = roms.motor_de(rom)
        juego = roms.identificar(rom)
        pistas.append(f"ROM ({rom.name}): va con {MOTORES[motor]['nombre']}"
                      + (f"; es {juego['nombre']} ({juego['generacion']}.ª generación)" if juego else ""))
        return {"motor": motor, "ejecutable": rom.name, "pistas": pistas, "juego": juego}
    # si el autor ya trae versión para Linux, se usa esa (AppImage o binario en la raíz del juego)
    propio = RUNTIMES / "mkxp-z/mkxp-z.x86_64"   # el mkxp-z que enlaza el launcher no cuenta como versión del autor
    nativos = sorted((p for p in carpeta.iterdir() if p.suffix.lower() not in (".so", ".dll") and es_ejecutable_linux(p)
                      and not (propio.exists() and p.stat().st_ino == propio.stat().st_ino)),
                     key=lambda p: (p.suffix.lower() != ".appimage", -p.stat().st_size))
    if nativos and not WINDOWS:
        pistas.append(f"trae versión para Linux ({nativos[0].name}): se ejecuta tal cual")
        return {"motor": "nativo", "ejecutable": nativos[0].name, "pistas": pistas}
    rgss = [p for p in ("Data/Scripts.rxdata", "Data/Scripts.rvdata", "Data/Scripts.rvdata2",
                        "Game.rgssad", "Game.rgss2a", "Game.rgss3a") if (carpeta / p).exists()]
    if (carpeta / "Game.ini").exists() and rgss:
        pistas.append(f"RPG Maker (Game.ini + {rgss[0]})")
        if (carpeta / "mkxp.json").exists():
            pistas.append("ya trae mkxp.json (preparado para mkxp-z)")
        compat = compat_necesaria(carpeta / rgss[0], carpeta / "Data/PluginScripts.rxdata",
                                  *sorted(carpeta.glob("Data/**/*.rb"))[:2000])
        if compat:
            pistas.append(f"necesita parches de compatibilidad: {', '.join(compat)}")
        return {"motor": "mkxp-z", "ejecutable": None, "pistas": pistas, "compat": compat}
    if (carpeta / "www/js/rpg_core.js").exists() or (carpeta / "js/rmmz_core.js").exists():
        pistas.append("RPG Maker MV/MZ (HTML5): todavía no hay motor nativo en el launcher")
    exes = sorted((p for p in carpeta.rglob("*.exe") if p.stat().st_size < 400_000_000
                   and not re.search(r"unins|setup|updater|crash|redist|dxsetup", p.name, re.I)),
                  key=lambda p: (len(p.relative_to(carpeta).parts), -p.stat().st_size))
    for exe in exes[:5]:
        with open(exe, "rb") as f:
            cabeza = f.read(8_000_000)
        if b"\\Software\\Game Maker\\" in cabeza and b"TRunnerForm" in cabeza:
            pistas.append(f"Game Maker 8 ({exe.name})")
            return {"motor": "opengmk", "ejecutable": str(exe.relative_to(carpeta)), "pistas": pistas}
    if exes:
        pistas.append(f"ejecutable de Windows sin motor nativo conocido ({exes[0].name}): queda con Wine")
        return {"motor": "wine", "ejecutable": str(exes[0].relative_to(carpeta)), "pistas": pistas}
    return {"motor": None, "ejecutable": None, "pistas": pistas + ["no encuentro ni Game.ini ni ningún .exe"]}


def _instalar_en(origen, base, avisar):
    id_juego = base["id"]
    if ficha(base)["instalado"]:
        raise ValueError(f"{base['nombre']} ya está instalado en {carpeta_de(base)}")
    destino = JUEGOS / id_juego
    if destino.exists():
        raise ValueError(f"ya hay una carpeta {destino}: bórrala o muévela si quieres reinstalarlo")
    temporal = importar(origen, f"{id_juego}-instalando", lambda t: t.startswith("Añadido como") or avisar(t),
                        oficial=False)
    try:
        nuevo = tomllib.loads((PROPIOS / f"{temporal}.toml").read_text(encoding="utf-8"))
        (JUEGOS / temporal).rename(destino)
    finally:
        (PROPIOS / f"{temporal}.toml").unlink(missing_ok=True)
    carpeta = destino / Path(nuevo["carpeta"]).relative_to(temporal)
    datos = {**base, "motor": nuevo["motor"], "carpeta": str(carpeta.relative_to(JUEGOS)),
             "ejecutable": nuevo.get("ejecutable"), "compat": nuevo.get("compat", base.get("compat", [])),
             "logo": base.get("logo") or nuevo.get("logo")}
    if datos["logo"] and not (carpeta / datos["logo"]).is_file():
        datos.pop("logo")
    escribir_manifiesto(datos, PROPIOS / f"{id_juego}.toml")
    if datos.get("oficial") and not (ARTE / id_juego / "portada.png").exists():
        buscar_caratula(datos, avisar)
    avisar(f"Instalado {base['nombre']} con {MOTORES[datos['motor']]['nombre']}.")
    return id_juego


def toml_texto(valor):
    if isinstance(valor, list):
        return "[" + ", ".join(toml_texto(v) for v in valor) + "]"
    return json.dumps(valor, ensure_ascii=False)   # una cadena JSON es una cadena TOML básica válida


def escribir_manifiesto(datos, destino):
    lineas = ["# Manifiesto creado por fangames importar; edítalo a gusto."]
    lineas += [f"{k} = {toml_texto(v)}" for k, v in datos.items() if v not in (None, "", [])]
    destino.parent.mkdir(parents=True, exist_ok=True)
    escribir_atomico(destino, "\n".join(lineas) + "\n")


def importar(origen, nombre=None, avisar=print, oficial=None, base=None):
    """Copia o descomprime el juego en la biblioteca, detecta el motor y deja un manifiesto «en pruebas».
    Con `base` (un juego del catálogo) lo instala como ese juego: su id, su ficha y su arte, con el motor
    y el ejecutable que se detectan en este sistema."""
    origen = Path(origen).expanduser()
    if not origen.exists():
        raise ValueError(f"no existe {origen}")
    if base:
        return _instalar_en(origen, base, avisar)
    juego_rom = roms.identificar(origen) if origen.is_file() else None   # una ROM de un juego de Pokémon conocido
    nombre_dado = bool(nombre)
    nombre = nombre or (juego_rom["nombre"] if juego_rom else re.sub(r"[_.]+", " ", origen.stem).strip())
    id_juego = slug(nombre)
    juegos, _ = leer_catalogo()
    base, n = id_juego, 2
    while id_juego in juegos or (JUEGOS / id_juego).exists():
        id_juego, n = f"{base}-{n}", n + 1
    JUEGOS.mkdir(parents=True, exist_ok=True)
    temporal = Path(tempfile.mkdtemp(prefix=".importando-", dir=JUEGOS))
    try:
        if origen.is_dir():
            avisar(f"Copiando {origen.name}…")
            shutil.copytree(origen, temporal, dirs_exist_ok=True, symlinks=True)
        elif roms.motor_de(origen):
            avisar(f"Copiando {origen.name} (ROM)…")
            shutil.copy2(origen, temporal / origen.name)
        elif es_ejecutable_linux(origen):
            avisar(f"Copiando {origen.name} (juego para Linux)…")
            shutil.copy2(origen, temporal / origen.name)
        elif zipfile.is_zipfile(origen):
            avisar(f"Descomprimiendo {origen.name}…")
            extraer_zip(origen, temporal)
        elif origen.suffix.lower() in (".rar", ".7z"):
            avisar(f"Descomprimiendo {origen.name}…")
            extraer_otro(origen, temporal)
        else:
            raise ValueError("solo sé importar un .zip, .rar, .7z, una ROM (GB a Switch), una AppImage o una carpeta")
        enlaces = [p for p in temporal.rglob("*") if p.is_symlink()]
        if enlaces:   # un enlace dentro del juego podría hacer que luego se escriba fuera de él
            raise ValueError(f"el juego trae enlaces simbólicos, no lo importo: {enlaces[0].relative_to(temporal)}")
        aplanar(temporal)
        temporal.rename(JUEGOS / id_juego)
    except BaseException:
        shutil.rmtree(temporal, ignore_errors=True)
        raise
    carpeta = raiz_del_juego(JUEGOS / id_juego)   # hay zips que meten el juego en una subcarpeta
    deteccion = detectar_motor(carpeta)
    for pista in deteccion["pistas"]:
        avisar(f"· {pista}")
    if not deteccion["motor"]:
        raise ValueError(f"no reconozco el juego (lo he dejado en {carpeta})")
    # custom_pokelogo es la silueta de la plantilla de Essentials, no el logo del juego
    logos = sorted(l for l in carpeta.glob("Graphics/Titles/*ogo*.png") if not l.name.startswith("custom_pokelogo"))
    if not nombre_dado and deteccion.get("juego"):   # p. ej. un .zip con la ROM dentro: manda lo que dice su cabecera
        nombre = deteccion["juego"]["nombre"]
    datos = {"id": id_juego, "nombre": nombre, "motor": deteccion["motor"], "carpeta": str(carpeta.relative_to(JUEGOS)),
             "ejecutable": deteccion["ejecutable"], "logo": str(logos[0].relative_to(carpeta)) if logos else None,
             "color": COLORES[sum(map(ord, id_juego)) % len(COLORES)], "estado": "en pruebas",
             "compat": deteccion.get("compat", []),
             # juego oficial = ROM que se reconoce por su cabecera y no viene de un parche (eso es un hack)
             "oficial": bool(deteccion.get("juego")) if oficial is None else oficial,
             "etiquetas": [f"{deteccion['juego']['generacion']}.ª generación"] if deteccion.get("juego") else [],
             "genero": "RPG de Pokémon (juego oficial)" if deteccion.get("juego") else None,
             **({"region": f[0], "lanzamiento": f[1], "descripcion": f[2]}
                if deteccion.get("juego") and (f := roms.FICHAS.get(deteccion["juego"]["nombre"])) else {}),
             "notas": "; ".join(deteccion["pistas"])}
    escribir_manifiesto(datos, PROPIOS / f"{id_juego}.toml")
    if datos["oficial"]:
        buscar_caratula(datos, avisar)
    avisar(f"Añadido como «{id_juego}» con {MOTORES[deteccion['motor']]['nombre']}.")
    return id_juego


# ── parches de ROM (UPS) ───────────────────────────────────────────────────
def leer_de(ruta, extensiones):
    """Bytes de `ruta` o, si es un .zip, del primer archivo con una de esas extensiones que lleve dentro."""
    ruta = Path(ruta).expanduser()
    extensiones = (extensiones,) if isinstance(extensiones, str) else tuple(extensiones)
    if zipfile.is_zipfile(ruta) and ruta.suffix.lower() == ".zip":
        with zipfile.ZipFile(ruta) as z:
            nombre = next((n for n in z.namelist() if n.lower().endswith(extensiones)), None)
            if not nombre:
                raise ValueError(f"{ruta.name} no trae ningún {'/'.join(extensiones)}")
            return z.read(nombre)
    return ruta.read_bytes()


def leer_rom(ruta):
    """(bytes, extensión) de una ROM suelta o dentro de un .zip."""
    ruta = Path(ruta).expanduser()
    todas = tuple(e for exts in roms.EXTENSIONES.values() for e in exts)
    if zipfile.is_zipfile(ruta) and ruta.suffix.lower() == ".zip":
        with zipfile.ZipFile(ruta) as z:
            nombre = next((n for n in z.namelist() if n.lower().endswith(todas)), None)
            if not nombre:
                raise ValueError(f"{ruta.name} no trae ninguna ROM")
            return z.read(nombre), Path(nombre).suffix.lower()
    if ruta.suffix.lower() not in todas:
        raise ValueError(f"{ruta.name} no parece una ROM")
    return ruta.read_bytes(), ruta.suffix.lower()


def parchear(parche, rom, nombre, avisar=print):
    """Parchea una ROM con un .ups (sueltos o dentro de un .zip) e importa el resultado como juego de GBA."""
    rom_bytes, extension = leer_rom(rom)
    resultado = roms.aplicar_parche(leer_de(parche, roms.EXTENSIONES_PARCHE), rom_bytes, xdelta3())
    with tempfile.TemporaryDirectory() as tmp:
        destino = Path(tmp) / f"{slug(nombre)}{extension}"
        destino.write_bytes(resultado)
        avisar("Parche aplicado y comprobado.")
        return importar(destino, nombre, avisar, oficial=False)


# ── ventana ────────────────────────────────────────────────────────────────

# ── hacks que se instalan con el parche oficial de su autor ────────────────
CARPETAS_ROMS = ("Descargas", "Downloads", "Escritorio", "Desktop", "Documentos", "Documents", "ROMs", "roms")
LIMITE_PARCHE = 300_000_000


def xdelta3():
    """El xdelta3 del sistema o, en Windows, el que baja «Ajustes → Motores» (None si no hay)."""
    propio = sorted((RUNTIMES / "xdelta3").glob("xdelta3*.exe")) if WINDOWS else []
    return shutil.which("xdelta3") or (str(propio[0]) if propio else None)


def crc32_de(ruta):
    crc = 0
    with open(ruta, "rb") as f:
        while bloque := f.read(1 << 22):
            crc = zlib.crc32(bloque, crc)
    return crc


def _candidatas(raiz, extensiones, profundidad=4):
    if not raiz.is_dir():
        return
    for actual, dirs, archivos in os.walk(raiz):
        nivel = len(Path(actual).relative_to(raiz).parts)
        dirs[:] = [] if nivel >= profundidad else [d for d in dirs if not d.startswith((".", "_runtimes", "_arte"))]
        for a in archivos:
            if a.lower().endswith(extensiones + (".zip",)):
                yield Path(actual) / a


def buscar_base(juego, avisar=print):
    """La ROM base del parche (suelta o en un .zip) en tus juegos o en tus carpetas habituales, por su CRC32."""
    crc = int(juego["parche_base"], 16)
    extensiones = roms.EXTENSIONES[juego["motor"]]
    avisar("Busco tu ROM base…")
    for raiz in (JUEGOS, *(HOME / c for c in CARPETAS_ROMS)):
        for ruta in _candidatas(raiz, extensiones):
            try:
                if ruta.suffix.lower() == ".zip":
                    if zipfile.is_zipfile(ruta):
                        with zipfile.ZipFile(ruta) as z:   # el .zip ya guarda el CRC32: no hace falta descomprimir
                            if any(i.CRC == crc and i.filename.lower().endswith(extensiones) for i in z.infolist()):
                                return ruta
                elif roms.identificar(ruta) and crc32_de(ruta) == crc:   # solo ROMs oficiales, que pesan mucho
                    return ruta
            except (OSError, zipfile.BadZipFile):
                continue
    return None


def bajar_parche(juego, avisar=print):
    """El parche oficial, de su enlace (queda guardado para no bajarlo dos veces)."""
    nombre = Path(urllib.parse.urlparse(juego["parche"]).path).name or f"{juego['id']}.parche"
    destino = DATOS / "parches" / juego["id"] / nombre
    if destino.is_file():
        return destino.read_bytes()
    avisar(f"Bajo el parche oficial ({nombre})…")
    destino.parent.mkdir(parents=True, exist_ok=True)
    peticion = urllib.request.Request(juego["parche"], headers={"User-Agent": "fangames-launcher"})
    datos = bytearray()
    with urllib.request.urlopen(peticion, timeout=60) as r:
        while bloque := r.read(1 << 20):
            datos += bloque
            if len(datos) > LIMITE_PARCHE:
                raise ValueError("el parche es demasiado grande; no lo bajo")
    escribir_atomico_bytes(destino, bytes(datos))
    return bytes(datos)


def escribir_atomico_bytes(ruta, datos):
    temporal = ruta.with_name(f".{ruta.name}.tmp")
    temporal.write_bytes(datos)
    os.replace(temporal, ruta)


def instalar_parche(juego, rom=None, avisar=print):
    """Instala un hack del catálogo: baja su parche oficial y lo aplica a tu ROM (la que pases o la que encuentre)."""
    if not juego.get("parche"):
        raise ValueError(f"{juego['nombre']} no se instala con parche")
    if ficha(juego)["instalado"]:
        raise ValueError(f"{juego['nombre']} ya está instalado en {carpeta_de(juego)}")
    rom = Path(rom).expanduser() if rom else buscar_base(juego, avisar)
    if not rom:
        raise ValueError(f"no encuentro la ROM base (CRC32 {juego['parche_base'].upper()}); elígela tú")
    avisar(f"ROM base: {rom.name}")
    rom_bytes, _ = leer_rom(rom)
    if zlib.crc32(rom_bytes) != int(juego["parche_base"], 16):
        raise ValueError(f"{rom.name} no es la ROM que pide el parche (su CRC32 tiene que ser "
                         f"{juego['parche_base'].upper()}: misma versión e idioma, sin parchear)")
    parche = bajar_parche(juego, avisar)
    avisar("Aplico el parche…")
    resultado = roms.aplicar_parche(parche, rom_bytes, xdelta3())
    if juego.get("parche_sha256") and hashlib.sha256(resultado).hexdigest() != juego["parche_sha256"].lower():
        raise ValueError("el juego parcheado no coincide con el que publica su autor; no lo instalo")
    destino = carpeta_de(juego) / juego["ejecutable"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    escribir_atomico_bytes(destino, resultado)
    avisar(f"Instalado {juego['nombre']} con {MOTORES[juego['motor']]['nombre']}.")
    return juego["id"]


def theme():
    """El tema por defecto o, si existe, tema.json en la carpeta de configuración (mismas claves)."""
    try:
        return {**DEFAULT_THEME, **json.loads((CONFIG / "tema.json").read_text())}
    except (OSError, ValueError):
        return dict(DEFAULT_THEME)


def abrir_fuera(destino):
    """Abre una carpeta, un archivo o una web con el programa del sistema."""
    destino = str(destino)
    if WINDOWS:
        os.startfile(destino)   # noqa: S606 (es lo que hace doble clic en el explorador)
    else:
        subprocess.Popen(["xdg-open", destino], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


def bajar_motores(avisar=print):
    import fangames_motores
    return fangames_motores.bajar_faltan(MOTORES, RUNTIMES, extraer_zip, avisar)


def main(argv):
    orden = argv[1] if len(argv) > 1 else ""
    if orden in ("-h", "--help"):
        print(__doc__)
        return 0
    juegos, avisos = leer_catalogo()
    if orden == "lista":
        for f in biblioteca()["juegos"]:
            detalle = "" if f["listo"] else f"  ({por_que_no(juegos[f['id']])})"
            print(f"{'✔' if f['listo'] else '✘'} {f['id']:<14} {f['nombre']}  [{f['motor_nombre']}]{detalle}")
        for aviso in avisos:
            print(f"! {aviso}", file=sys.stderr)
        return 1 if avisos else 0
    if orden in ("jugar", "probar"):
        if len(argv) < 3 or argv[2] not in juegos:
            print(f"Uso: fangames {orden} <id>   (hay: {', '.join(juegos) or 'ninguno'})", file=sys.stderr)
            return 2
        try:
            if orden == "jugar":
                jugar(juegos[argv[2]]).join()
                return 0
            r = probar(juegos[argv[2]], int(argv[3]) if len(argv) > 3 and argv[3].isdigit() else 15)
        except RuntimeError as e:
            print(f"No puedo arrancarlo: {e}", file=sys.stderr)
            return 1
        print("Arranca y sigue abierto" if r["ok"] else f"Falla: {r['error']}" if r["error"] else f"Se cerró solo (código {r['codigo']})")
        print(f"Ventana: {'sí' if r['ventana'] else 'no la he visto'}" + (f" · captura en {r['captura']}" if r["captura"] else ""))
        print("Últimas líneas del log:\n  " + "\n  ".join(r["log"]))
        return 0 if r["ok"] else 1
    if orden == "importar":
        if len(argv) < 3:
            print("Uso: fangames importar <zip|carpeta|rom> [--nombre N]", file=sys.stderr)
            return 2
        nombre = argv[argv.index("--nombre") + 1] if "--nombre" in argv[:-1] else None
        try:
            importar(argv[2], nombre)
        except (ValueError, RuntimeError, OSError, zipfile.BadZipFile) as e:
            print(f"No puedo importarlo: {e}", file=sys.stderr)
            return 1
        return 0
    if orden == "parchear":
        if len(argv) < 5:
            print("Uso: fangames parchear <parche.ups|zip> <rom.gba|zip> <nombre>", file=sys.stderr)
            return 2
        try:
            parchear(argv[2], argv[3], argv[4])
        except (ValueError, OSError, zipfile.BadZipFile) as e:
            print(f"No puedo parchearlo: {e}", file=sys.stderr)
            return 1
        return 0
    if orden == "caratula":
        if len(argv) < 3 or argv[2] not in juegos:
            print("Uso: fangames caratula <id>", file=sys.stderr)
            return 2
        return 0 if buscar_caratula(juegos[argv[2]]) else 1
    if orden == "accesos":
        for destino in escribir_accesos():
            print(destino)
        return 0
    if orden == "instalar":
        con_parche = len(argv) > 2 and argv[2] in juegos and juegos[argv[2]].get("parche")
        if len(argv) < (3 if con_parche else 4) or argv[2] not in juegos:
            print("Uso: fangames instalar <id> <zip|carpeta>   (o <id> [rom] en los hacks con parche)", file=sys.stderr)
            return 2
        try:
            if con_parche:
                instalar_parche(juegos[argv[2]], argv[3] if len(argv) > 3 else None)
            else:
                importar(argv[3], base=juegos[argv[2]])
        except (ValueError, RuntimeError, OSError, zipfile.BadZipFile, urllib.error.URLError) as e:
            print(f"No puedo instalarlo: {e}", file=sys.stderr)
            return 1
        return 0
    if orden == "motores":
        if "--bajar" in argv:
            return 1 if bajar_motores() else 0
        for m in estado_motores():
            print(f"{'✔' if m['listo'] else '✘'} {m['nombre']:<14} {m['para']}  ({m['ruta']})")
        return 0
    import ventana   # la ventana solo hace falta aquí: el resto funciona sin pywebview
    return ventana.abrir(orden if orden in ("anadir", "ajustes") else "biblioteca")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
