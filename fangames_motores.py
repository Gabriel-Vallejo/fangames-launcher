"""Descarga de motores: los emuladores y el randomizer salen de las releases oficiales de cada proyecto en
GitHub; mkxp-z y OpenGMK para Linux, que no publican binarios, de la release «motores» de este repo
(compilados de su código, GPL; el enlace a cada fuente va en el README)."""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = "Gabriel-Vallejo/fangames-launcher"
# motor → (repo, etiqueta o None para la última, patrón del archivo, carpeta en _runtimes, archivo final si es suelto)
FUENTES = {
    "linux": {
        "mkxp-z": (REPO, "motores", r"^mkxp-z-linux-x86_64\.zip$", "mkxp-z", None),
        "opengmk": (REPO, "motores", r"^opengmk-linux-x86_64\.zip$", "opengmk", None),
        "gba": ("mgba-emu/mgba", None, r"appimage-x64\.appimage$", "mgba", "mGBA.AppImage"),
        "nds": ("melonDS-emu/melonDS", None, r"appimage-x86_64\.zip$", "melonds", None),
        "3ds": ("azahar-emu/azahar", None, r"^azahar\.AppImage$", "azahar", "azahar.AppImage"),
        "randomizer": ("Ajarmar/universal-pokemon-randomizer-zx", None, r"^PokeRandoZX.*\.zip$", "randomizer", None),
    },
    "windows": {
        "gba": ("mgba-emu/mgba", None, r"-win64\.7z$", "mgba", None),
        "nds": ("melonDS-emu/melonDS", None, r"windows-x86_64\.zip$", "melonds", None),
        "3ds": ("azahar-emu/azahar", None, r"^azahar-windows-msvc-[\d.]+\.zip$", "azahar", None),
        "randomizer": ("Ajarmar/universal-pokemon-randomizer-zx", None, r"^PokeRandoZX.*\.zip$", "randomizer", None),
        # para los parches .xdelta (hacks de NDS); en Linux viene del gestor de paquetes
        "xdelta3": ("jmacd/xdelta-gpl", "v3.1.0", r"x86_64\.exe\.zip$", "xdelta3", None),
    },
}
LIMITE = 600_000_000   # ningún motor pesa tanto; corta descargas raras


def _pedir(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fangames-launcher",
                                                                       "Accept": "application/vnd.github+json"}),
                                  timeout=60)


def buscar(repo, etiqueta, patron):
    """(nombre, url, sha256 o None) del archivo de la release que encaja con el patrón."""
    ruta = f"tags/{etiqueta}" if etiqueta else "latest"
    with _pedir(f"https://api.github.com/repos/{repo}/releases/{ruta}") as r:
        release = json.load(r)
    for a in release.get("assets", []):
        if re.search(patron, a["name"]):
            digest = a.get("digest") or ""
            return a["name"], a["browser_download_url"], digest.removeprefix("sha256:") or None
    raise ValueError(f"la release de {repo} no trae ningún archivo que encaje con {patron}")


def _bajar(url, destino, sha256):
    h = hashlib.sha256()
    with _pedir(url) as r, open(destino, "wb") as f:
        leido = 0
        while bloque := r.read(1 << 20):
            leido += len(bloque)
            if leido > LIMITE:
                raise ValueError("la descarga es demasiado grande")
            h.update(bloque)
            f.write(bloque)
    if sha256 and h.hexdigest() != sha256:
        raise ValueError("la descarga no coincide con su suma SHA-256")


def _aplanar(carpeta):
    hijos = list(carpeta.iterdir())
    if len(hijos) == 1 and hijos[0].is_dir():
        for h in list(hijos[0].iterdir()):
            h.rename(carpeta / h.name)
        hijos[0].rmdir()


def instalar(clave, fuente, runtimes, extraer_zip, avisar=print):
    repo, etiqueta, patron, carpeta, suelto = fuente
    nombre, url, sha256 = buscar(repo, etiqueta, patron)
    avisar(f"Bajando {nombre}…")
    destino = runtimes / carpeta
    runtimes.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=runtimes) as tmp:
        archivo = Path(tmp) / nombre
        _bajar(url, archivo, sha256)
        nuevo = Path(tmp) / "nuevo"
        nuevo.mkdir()
        if suelto:
            shutil.move(archivo, nuevo / suelto)
        elif nombre.endswith(".zip"):
            extraer_zip(archivo, nuevo)
        else:   # .7z: con el tar del sistema (bsdtar en Linux y en Windows 10/11)
            tar = shutil.which("bsdtar") or shutil.which("tar")
            r = subprocess.run([tar, "-xf", str(archivo), "-C", str(nuevo)], capture_output=True, text=True)
            if r.returncode:
                raise ValueError(f"no he podido descomprimir {nombre}: {r.stderr.strip()[:200]}")
        _aplanar(nuevo)
        for f in nuevo.rglob("*"):
            if f.is_file() and (f.suffix.lower() == ".appimage" or f.suffix in ("", ".x86_64")):
                f.chmod(f.stat().st_mode | stat.S_IXUSR)
        if destino.exists():
            shutil.rmtree(destino)
        nuevo.rename(destino)
    avisar(f"✔ {clave} instalado en {destino}")


def bajar_faltan(motores, runtimes, extraer_zip, avisar=print):
    """Baja los motores de este sistema que no estén ya; devuelve los que han fallado."""
    sistema = "windows" if os.name == "nt" else "linux"
    fallos = []
    for clave, fuente in FUENTES[sistema].items():
        if clave == "randomizer":
            listo = (runtimes / "randomizer/PokeRandoZX.jar").exists()
        elif clave == "xdelta3":
            listo = any((runtimes / "xdelta3").glob("xdelta3*.exe"))
        else:
            listo = motores[clave]["runtime"]().exists()
        if listo:
            continue
        try:
            instalar(clave, fuente, runtimes, extraer_zip, avisar)
        except (OSError, ValueError) as e:
            avisar(f"✘ {clave}: {e}")
            fallos.append(clave)
    return fallos
