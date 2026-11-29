"""Un solo esquema de teclas para todos los juegos, el de mGBA por defecto:
cruceta con las flechas, X = A (confirmar), Z = B (volver), S = X, A = Y, Q = L, W = R, Intro = Start y
Retroceso = Select. mGBA ya viene así; aquí se ponen melonDS y Azahar, solo en los botones que siguen como
vienen de fábrica (o sin asignar), para no pisar lo que haya cambiado el jugador."""
import os
import re
from pathlib import Path

# códigos de tecla de Qt, que es lo que guardan los dos emuladores
QT = {"A": 65, "S": 83, "Q": 81, "W": 87, "X": 88, "Z": 90, "Intro": 16777220, "Retroceso": 16777219,
      "Izquierda": 16777234, "Arriba": 16777235, "Derecha": 16777236, "Abajo": 16777237}
ESQUEMA = {"A": "X", "B": "Z", "X": "S", "Y": "A", "L": "Q", "R": "W", "Start": "Intro", "Select": "Retroceso",
           "Up": "Arriba", "Down": "Abajo", "Left": "Izquierda", "Right": "Derecha"}


def config_melonds(runtimes):
    if os.name == "nt":   # el portable guarda la configuración junto al .exe
        return runtimes / "melonds/melonDS.toml"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "melonDS/melonDS.toml"


def config_azahar():
    if os.name == "nt":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") / "Azahar/config/qt-config.ini"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "azahar-emu/qt-config.ini"


def melonds(texto):
    """[Instance0.Keyboard] de melonDS.toml: rellena los botones sin tecla (-1) o que faltan."""
    cabecera = "[Instance0.Keyboard]"
    if cabecera not in texto:
        texto = texto.rstrip("\n") + ("\n\n" if texto.strip() else "") + cabecera + "\n"
    inicio = texto.index(cabecera) + len(cabecera)
    siguiente = re.search(r"^\[", texto[inicio:], re.M)
    fin = inicio + siguiente.start() if siguiente else len(texto)
    seccion = texto[inicio:fin].rstrip("\n") + "\n"
    hueco = texto[inicio:fin][len(texto[inicio:fin].rstrip("\n")) + 1:]   # la línea en blanco antes de la siguiente
    for boton, tecla in ESQUEMA.items():
        linea = f"{boton} = {QT[tecla]}"
        if re.search(rf"^{boton} = -1[ \t]*$", seccion, re.M):
            seccion = re.sub(rf"^{boton} = -1[ \t]*$", linea, seccion, flags=re.M)
        elif not re.search(rf"^{boton} = ", seccion, re.M):
            seccion += linea + "\n"
    return texto[:inicio] + seccion + hueco + texto[fin:]


AZAHAR = {"button_a": "A", "button_b": "B", "button_x": "X", "button_y": "Y", "button_l": "L", "button_r": "R",
          "button_start": "Start", "button_select": "Select"}


def azahar(texto):
    """qt-config.ini de Azahar: cambia los botones del perfil 1 que siguen con su tecla de fábrica."""
    for clave, boton in AZAHAR.items():
        fabrica = rf'^(profiles\\1\\{clave})="code:\d+,engine:keyboard"\n(profiles\\1\\{clave}\\default)=true$'
        texto = re.sub(fabrica, rf'\1="code:{QT[ESQUEMA[boton]]},engine:keyboard"\n\2=false', texto, flags=re.M)
    return texto


def aplicar(motor, runtimes):
    """Pone el esquema en el emulador del motor (nds, 3ds); el resto no necesita nada."""
    if motor == "nds":
        ruta, cambiar = config_melonds(runtimes), melonds
    elif motor == "3ds":
        ruta, cambiar = config_azahar(), azahar
        if not ruta.exists():   # sin configuración todavía: Azahar crea la suya la primera vez
            return
    else:
        return
    viejo = ruta.read_text(encoding="utf-8") if ruta.exists() else ""
    nuevo = cambiar(viejo)
    if nuevo != viejo:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(nuevo, encoding="utf-8")
