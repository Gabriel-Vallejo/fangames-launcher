"""Comprobaciones del launcher en Windows (las corre la CI en windows-latest): rutas, motores y catálogo.
  python tests/test_windows.py"""
import os
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp())
os.environ.update(APPDATA=str(TMP / "Roaming"), LOCALAPPDATA=str(TMP / "Local"), FANGAMES_DIR=str(TMP / "Juegos"))
sys.path.insert(0, str(REPO))
import fangames as fg  # noqa: E402

fg.buscar_caratula = lambda *a, **k: False
fallos = 0


def comprobar(nombre, cond):
    global fallos
    print(("ok   " if cond else "FALLO") + " " + nombre)
    fallos += 0 if cond else 1


comprobar("detecta Windows", fg.WINDOWS)
comprobar("configuración en %APPDATA%", fg.PROPIOS.is_relative_to(TMP / "Roaming"))
comprobar("partidas en %LOCALAPPDATA%", fg.ESTADO.is_relative_to(TMP / "Local"))
juegos, avisos = fg.leer_catalogo()
comprobar("lee el catálogo de serie sin avisos", len(juegos) >= 20 and not avisos)
comprobar("RPG Maker se juega con su Game.exe", fg.MOTORES["mkxp-z"]["orden"]({}, Path("C:/J/anil")) == [str(Path("C:/J/anil/Game.exe"))])
comprobar("Game Maker se juega con su .exe", fg.MOTORES["opengmk"]["orden"](juegos["reloaded"], Path("C:/J/r"))[0].endswith(".exe"))
comprobar("los juegos de PC no necesitan motor", fg.MOTORES["mkxp-z"]["runtime"]().exists())
comprobar("mGBA portable en _runtimes", fg.MOTORES["gba"]["orden"]({"ejecutable": "r.gba"}, Path("C:/J/r"))[0]
          .endswith(str(Path("mgba/mGBA.exe"))))
comprobar("la versión de Linux no se lanza", fg.por_que_no({**juegos["anil"], "motor": "nativo", "ejecutable": "x"}) is not None)

# instalar Reloaded desde su .zip, como lo haría un amigo
zip_reloaded = TMP / "Reloaded.zip"
with zipfile.ZipFile(zip_reloaded, "w") as z:
    z.writestr("Reloaded/Reloaded.exe", b"MZ" + b"\\Software\\Game Maker\\ TRunnerForm" + b"0" * 64)
fg.importar(zip_reloaded, base=juegos["reloaded"], avisar=lambda *_: None)
nuevo = fg.leer_catalogo()[0]["reloaded"]
comprobar("instala Reloaded y queda listo para jugar", fg.ficha(nuevo)["listo"] and nuevo["ejecutable"] == "Reloaded.exe")

print(f"\n{'Todo bien' if not fallos else f'{fallos} fallos'}")
sys.exit(1 if fallos else 0)
