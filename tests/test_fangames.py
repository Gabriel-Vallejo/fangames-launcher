#!/usr/bin/env python3
"""Pruebas del launcher (catálogo, validación, motores y partidas) con juegos y motores falsos, sin ventana.
  python3 tests/test_fangames.py"""
import importlib.machinery, importlib.util, json, os, stat, subprocess, sys, tempfile, time, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "fangames.py"
TMP = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(TMP), FANGAMES_DIR=str(TMP / "Juegos"), XDG_CONFIG_HOME=str(TMP / ".config"),
                  XDG_STATE_HOME=str(TMP / ".local/state"), APPDATA=str(TMP / "AppData/Roaming"),
                  LOCALAPPDATA=str(TMP / "AppData/Local"))
loader = importlib.machinery.SourceFileLoader("fg", str(SCRIPT))
spec = importlib.util.spec_from_loader("fg", loader)
fg = importlib.util.module_from_spec(spec)
loader.exec_module(fg)
fg.buscar_caratula = lambda *a, **k: False   # sin red en los tests

fallos = 0


def comprobar(nombre, cond):
    global fallos
    print(("ok   " if cond else "FALLO") + " " + nombre)
    fallos += 0 if cond else 1


def escribir(ruta, texto, ejecutable=False):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto)
    if ejecutable:
        ruta.chmod(ruta.stat().st_mode | stat.S_IXUSR)


# catálogo de serie (copiado del repo) y juegos propios en ~/.config
fg.CATALOGOS[0] = TMP / "serie"   # que las pruebas no escriban en juegos/ del repo
serie, propios = fg.CATALOGOS
for toml in (REPO / "juegos").glob("*.toml"):
    escribir(serie / toml.name, toml.read_text())
escribir(propios / "mio.toml", 'id = "mio"\nnombre = "Mi Fangame"\nmotor = "mkxp-z"\ncarpeta = "mio"\nlogo = "logo.png"\n')
escribir(propios / "malo.toml", 'id = "malo"\nnombre = "Malo"\nmotor = "mkxp-z"\ncarpeta = "x"\nlogo = "../../etc/passwd"\n')
escribir(propios / "roto.toml", 'id = "roto"\nnombre = = "x"\n')
escribir(propios / "sinexe.toml", 'id = "sinexe"\nnombre = "Sin exe"\nmotor = "opengmk"\ncarpeta = "y"\n')

# ── validación ──
bueno = {"id": "a", "nombre": "A", "motor": "mkxp-z", "carpeta": "a"}
comprobar("manifiesto bueno no tiene errores", fg.validar(bueno) == [])
comprobar("faltan campos obligatorios", len(fg.validar({"id": "a"})) == 3)
comprobar("motor desconocido", any("motor desconocido" in e for e in fg.validar({**bueno, "motor": "dosbox"})))
comprobar("opengmk exige ejecutable", any("ejecutable" in e for e in fg.validar({**bueno, "motor": "opengmk"})))
comprobar("ruta que sale de la carpeta se rechaza", not fg.ruta_segura("../x") and not fg.ruta_segura("/etc/x"))
comprobar("id con espacios se rechaza", fg.validar({**bueno, "id": "a b"}) != [])
comprobar("estado desconocido se rechaza", fg.validar({**bueno, "estado": "terminado"}) != [])

juegos, avisos = fg.leer_catalogo()
comprobar("trae Añil y Reloaded de serie", {"anil", "reloaded"} <= set(juegos))
comprobar("lee el juego propio", "mio" in juegos)
comprobar("descarta los manifiestos malos con aviso", not {"malo", "roto", "sinexe"} & set(juegos) and len(avisos) == 3)

escribir(propios / "anil.toml", (serie / "anil.toml").read_text().replace('nombre = "Pokémon Añil"', 'nombre = "Añil mío"'))
comprobar("~/.config pisa al de serie", fg.leer_catalogo()[0]["anil"]["nombre"] == "Añil mío")
(propios / "anil.toml").unlink()

# ── estado en disco ──
mio = juegos["mio"]
comprobar("sin carpeta no está instalado", not fg.ficha(mio)["instalado"])
carpeta = TMP / "Juegos/mio"
escribir(carpeta / "Game.ini", "[Game]\n")
escribir(carpeta / "logo.png", "png")
f = fg.ficha(mio)
comprobar("con Game.ini está instalado pero falta el motor", f["instalado"] and not f["motor_listo"])
comprobar("el logo sale como file://", f["logo"].startswith((carpeta / "logo.png").as_uri() + "?v="))
comprobar("por_que_no explica qué falta", "falta el motor mkxp-z" in fg.por_que_no(mio))

# motor falso: apunta en qué carpeta se ejecutó y sale
marca = TMP / "ejecutado.txt"
escribir(fg.RUNTIMES / "mkxp-z/mkxp-z.x86_64", f'#!/bin/sh\npwd > "{marca}"\nsleep 0.2\n', ejecutable=True)
(fg.RUNTIMES / "mkxp-z/stdlib").mkdir()
comprobar("con el motor ya está listo", fg.ficha(mio)["listo"])

# ── jugar ──
inicio = time.time()
fg.jugar(mio).join(timeout=10)
comprobar("ejecuta el motor dentro de la carpeta del juego", marca.read_text().strip() == str(carpeta))
comprobar("enlaza mkxp-z en el juego sin copiarlo",
          (carpeta / "mkxp-z.x86_64").stat().st_ino == (fg.RUNTIMES / "mkxp-z/mkxp-z.x86_64").stat().st_ino)
comprobar("enlaza stdlib", (carpeta / "stdlib").is_symlink())
comprobar("apunta la última partida", fg.estado()["mio"]["ultima_vez"] >= int(inicio) - 1)
fg.apuntar_partida("mio", 1000, 1000 + 125 * 60)
comprobar("suma los minutos jugados", fg.estado()["mio"]["minutos"] == 125)
comprobar("guarda el log del juego", (fg.LOGS / "mio.log").exists())
comprobar("los listos y recientes van primero", fg.biblioteca()["juegos"][0]["id"] == "mio")

try:
    fg.lanzar(juegos["reloaded"])
    comprobar("no lanza un juego sin instalar", False)
except RuntimeError as e:
    comprobar("no lanza un juego sin instalar", "no encuentro el juego" in str(e))

# ── accesos y CLI ──
accesos = fg.escribir_accesos()
comprobar("crea un .desktop solo para los juegos listos", [a.name for a in accesos] == ["fangame-mio.desktop"])
comprobar("el .desktop lanza el juego", "jugar mio"  in accesos[0].read_text())

salida = subprocess.run([sys.executable, str(SCRIPT), "lista"], capture_output=True, text=True, env=os.environ)
comprobar("lista marca listos y no listos", "✔ mio" in salida.stdout and "✘ reloaded" in salida.stdout)
salida = subprocess.run([sys.executable, str(SCRIPT), "jugar", "nada"], capture_output=True, text=True, env=os.environ)
comprobar("jugar con id desconocido sale con 2", salida.returncode == 2)

# ── arte por convención ──
escribir(fg.ARTE / "mio/portada.png", "png")
comprobar("la portada sale de _arte/<id>/portada.png", fg.ficha(mio)["portada"].startswith((fg.ARTE / "mio/portada.png").as_uri()))
comprobar("sin banner no hay banner", fg.ficha(mio)["banner"] is None)
try:
    from PIL import Image
except ImportError:
    Image = None
if Image:
    fondo_prueba = TMP / "fondo.png"
    Image.new("RGB", (240, 160), (40, 120, 200)).save(fondo_prueba)
    comprobar("hacer_arte saca portada 600×900 y banner 1920×640",
              fg.hacer_arte({"id": "prueba"}, fondo_prueba)
              and Image.open(fg.ARTE / "prueba/portada.png").size == (600, 900)
              and Image.open(fg.ARTE / "prueba/banner.png").size == (1920, 640))
else:
    print("(sin Pillow: me salto el arte)")

# ── ajustes ──
comprobar("ajustes por defecto", fg.ajustes()["orden"] == "recientes")
fg.guardar_ajustes({"orden": "nombre", "minimizar_al_jugar": "sí", "inventado": 1})
a = fg.ajustes()
comprobar("guarda claves válidas e ignora tipos malos y claves raras",
          a["orden"] == "nombre" and a["minimizar_al_jugar"] is True and "inventado" not in a)
comprobar("ordenar por nombre", [j["nombre"] for j in fg.biblioteca()["juegos"]][:1] == ["Mi Fangame"])
fg.guardar_ajustes({"orden": "raro"})
comprobar("un orden desconocido vuelve a recientes", fg.ajustes()["orden"] == "recientes")
fg.guardar_ajustes({"mostrar_no_listos": False})
comprobar("ocultar juegos no listos", [j["id"] for j in fg.biblioteca()["juegos"]] == ["mio"])
fg.guardar_ajustes({"mostrar_no_listos": True})

# ── detectar motor e importar ──
fuente = TMP / "fuentes"
escribir(fuente / "rmxp/Mi Juego RMXP/Game.ini", "[Game]\n")
escribir(fuente / "rmxp/Mi Juego RMXP/Data/Scripts.rxdata", "x")
escribir(fuente / "gm8/juego.exe", "MZ" + "\\Software\\Game Maker\\" + "TRunnerForm")
escribir(fuente / "otro/Juego.exe", "MZ nada")
escribir(fuente / "otro/unins000.exe", "MZ")
comprobar("detecta RPG Maker → mkxp-z", fg.detectar_motor(fuente / "rmxp/Mi Juego RMXP")["motor"] == "mkxp-z")
d = fg.detectar_motor(fuente / "gm8")
comprobar("detecta Game Maker 8 → opengmk", d["motor"] == "opengmk" and d["ejecutable"] == "juego.exe")
d = fg.detectar_motor(fuente / "otro")
comprobar("un .exe desconocido queda con wine y salta el desinstalador", d["motor"] == "wine" and d["ejecutable"] == "Juego.exe")
comprobar("slug sin tildes ni espacios", fg.slug("Pokémon Añil: Edición ¡Final!") == "pokemon-anil-edicion-final")

zip_bueno = TMP / "Mi Juego RMXP.zip"
with zipfile.ZipFile(zip_bueno, "w") as z:
    for p in (fuente / "rmxp").rglob("*"):
        if p.is_file():
            z.write(p, p.relative_to(fuente / "rmxp"))
lineas = []
nuevo_id = fg.importar(zip_bueno, avisar=lineas.append)
comprobar("importa el zip con id sacado del nombre", nuevo_id == "mi-juego-rmxp")
comprobar("aplana la carpeta única del zip", (fg.JUEGOS / nuevo_id / "Game.ini").exists())
creado = fg.leer_catalogo()[0].get(nuevo_id, {})
comprobar("deja un manifiesto válido en ~/.config en pruebas",
          creado.get("motor") == "mkxp-z" and creado.get("estado") == "en pruebas")
comprobar("importar dos veces no pisa: añade sufijo", fg.importar(zip_bueno, avisar=lineas.append) == "mi-juego-rmxp-2")
zip_malo = TMP / "malo.zip"
with zipfile.ZipFile(zip_malo, "w") as z:
    z.writestr("../../fuera.txt", "x")
try:
    fg.importar(zip_malo, avisar=lineas.append)
    comprobar("rechaza un zip que escribe fuera (zip slip)", False)
except ValueError:
    comprobar("rechaza un zip que escribe fuera (zip slip)", not (TMP / "fuera.txt").exists()
              and not list(fg.JUEGOS.glob(".importando-*")))


# ── parches de compatibilidad para mkxp-z ──
import zlib as _zlib
scripts_viejos = TMP / "viejo/Data/Scripts.rxdata"
escribir(scripts_viejos, "")
scripts_viejos.write_bytes(b"\x04\x08[" + _zlib.compress(b"x = Win32API.new('kernel32', 'GetTickCount', '', 'l')\nThread.critical = true\n"))
comprobar("detecta Win32API y Ruby 1.8 en los scripts", fg.compat_necesaria(scripts_viejos) == ["win32", "ruby18"])
scripts_nuevos = TMP / "nuevo/Data/Scripts.rxdata"
escribir(scripts_nuevos, "")
scripts_nuevos.write_bytes(b"\x04\x08[" + _zlib.compress(b"puts 'hola'\n"))
comprobar("un Essentials moderno no necesita parches", fg.compat_necesaria(scripts_nuevos) == [])
comprobar("compat desconocido se rechaza", fg.validar({**bueno, "compat": ["dos"]}) != [])
escribir(carpeta / "mkxp.json", '{\n  // del autor\n  "windowTitle": "Mio",\n  "smoothScaling": 3,\n}\n')
fg._mkxp_json({**mio, "compat": ["win32"]}, carpeta)
generado = (carpeta / "mkxp.json").read_text()
comprobar("con compat, mkxp.json lleva las precargas y conserva lo del autor",
          "win32_wrap.rb" in generado and "win32_ventana.rb" in generado and '"windowTitle": "Mio"' in generado
          and (carpeta / "mkxp.json.original").exists())
fg.guardar_ajustes({"teclas_unificadas": False})
fg._mkxp_json(mio, carpeta)
generado = (carpeta / "mkxp.json").read_text()
comprobar("sin compat no hay precargas pero sí pantalla completa y escalado de los ajustes",
          "preloadScript" not in generado and '"fullscreen": true' in generado and '"smoothScaling": 0' in generado
          and '"fixedAspectRatio": true' in generado)
comprobar("el valor del autor que choca queda comentado", '// (fangames-launcher) "smoothScaling": 3' in generado)
fg.guardar_ajustes({"pantalla_completa": False, "escalado": "xbrz"})
fg._mkxp_json(mio, carpeta)
generado = (carpeta / "mkxp.json").read_text()
comprobar("los ajustes de pantalla llegan a mkxp.json", '"fullscreen": false' in generado and '"smoothScaling": 4' in generado)
fg.guardar_ajustes({"escalado": "inventado"})
comprobar("un escalado desconocido vuelve a nítido", fg.ajustes()["escalado"] == "nitido")
comprobar("el original del autor sigue intacto", (carpeta / "mkxp.json.original").read_text().startswith("{\n  // del autor"))

# ── importar: subcarpetas, nombres de Windows, .rar y enlaces ──
con_enlace = TMP / "con_enlace"
escribir(con_enlace / "Game.ini", "[Game]\n")
(con_enlace / "Data").symlink_to(TMP)
try:
    fg.importar(con_enlace, avisar=lambda *_: None)
    comprobar("rechaza un juego con enlaces simbólicos", False)
except ValueError as e:
    comprobar("rechaza un juego con enlaces simbólicos", "enlaces" in str(e) and not list(fg.JUEGOS.glob(".importando-*")))
enlace_tmp = TMP / "destino.txt"
(TMP / "objetivo.txt").write_text("intacto")
(TMP / "destino.txt.tmp").symlink_to(TMP / "objetivo.txt")
fg.escribir_atomico(enlace_tmp, "nuevo")
comprobar("escribir_atomico no sigue un .tmp enlazado", (TMP / "objetivo.txt").read_text() == "intacto"
          and enlace_tmp.read_text() == "nuevo")
anidado = TMP / "anidado"
escribir(anidado / "Juego v1/Juego/Game.ini", "[Game]\n")
escribir(anidado / "Juego v1/Juego/Data/Scripts.rxdata", "x")
escribir(anidado / "Juego v1/Léeme.txt", "hola")
repetida = TMP / "repetida"
escribir(repetida / "Juego/Juego/Game.ini", "[Game]\n")
fg.aplanar(repetida)
comprobar("aplana aunque dentro haya otra carpeta con el mismo nombre", (repetida / "Juego/Game.ini").exists())
comprobar("encuentra el juego dentro de una subcarpeta", fg.raiz_del_juego(anidado) == anidado / "Juego v1/Juego")
comprobar("sin Game.ini se queda la carpeta tal cual", fg.raiz_del_juego(fuente / "gm8") == fuente / "gm8")
zip_win = TMP / "windows.zip"
_codificar = zipfile.ZipInfo._encodeFilenameFlags
zipfile.ZipInfo._encodeFilenameFlags = lambda self: (self.filename.encode("cp437"), self.flag_bits & ~0x800)  # como Windows: sin UTF-8
with zipfile.ZipFile(zip_win, "w") as z:
    info = zipfile.ZipInfo("Juego/Game.ini")
    z.writestr(info, "[Game]\n")
    info = zipfile.ZipInfo("Juego/VERSI\u03b1N.pdf")   # byte 0xE0: «α» en cp437, «Ó» en el cp850 de Windows
    z.writestr(info, "x")
zipfile.ZipInfo._encodeFilenameFlags = _codificar
destino_win = TMP / "destino_win"
destino_win.mkdir()
fg.extraer_zip(zip_win, destino_win)
comprobar("los nombres de un zip de Windows salen con sus tildes", (destino_win / "Juego/VERSIÓN.pdf").exists())
import shutil as _shutil
if _shutil.which("bsdtar"):
    rar_falso = TMP / "falso.rar"
    rar_falso.write_text("no soy un rar")
    try:
        fg.extraer_otro(rar_falso, TMP)
        comprobar("un .rar roto da un error claro", False)
    except ValueError as e:
        comprobar("un .rar roto da un error claro", "no he podido descomprimirlo" in str(e))

# ── juegos que ya traen versión para Linux ──
linux = TMP / "linux_juego"
escribir(linux / "Game.ini", "[Game]\n")
escribir(linux / "Data/Scripts.rxdata", "x")
(linux / "Juego.AppImage").write_bytes(b"\x7fELF" + b"\0" * 100)
(linux / "libalgo.so").write_bytes(b"\x7fELF")
d = fg.detectar_motor(linux)
comprobar("con AppImage del autor usa el motor nativo", d["motor"] == "nativo" and d["ejecutable"] == "Juego.AppImage")
appimage = TMP / "Suelto.AppImage"
appimage.write_bytes(b"\x7fELF" + b"\0" * 100)
id_ai = fg.importar(appimage, nombre="Juego Suelto", avisar=lambda *_: None)
comprobar("importa una AppImage suelta como juego nativo", fg.leer_catalogo()[0][id_ai]["motor"] == "nativo")
falso_nativo = {"id": "x", "ejecutable": "no-elf.sh"}
escribir(TMP / "nat/no-elf.sh", "#!/bin/sh\necho hola\n")
try:
    fg._preparar_nativo(falso_nativo, TMP / "nat")
    comprobar("el motor nativo rechaza lo que no es un ELF", False)
except RuntimeError:
    comprobar("el motor nativo rechaza lo que no es un ELF", not os.access(TMP / "nat/no-elf.sh", os.X_OK))
(TMP / "nat/fuera").symlink_to(appimage)
try:
    fg._preparar_nativo({"id": "x", "ejecutable": "fuera"}, TMP / "nat")
    comprobar("el motor nativo no sigue un enlace fuera del juego", False)
except RuntimeError:
    comprobar("el motor nativo no sigue un enlace fuera del juego", True)
rom = TMP / "Hack v1.gba"
rom.write_bytes(b"\0" * 192)
id_gba = fg.importar(rom, nombre="Hack GBA", avisar=lambda *_: None)
juego_gba = fg.leer_catalogo()[0][id_gba]
comprobar("una ROM .gba suelta se importa con mGBA", juego_gba["motor"] == "gba" and juego_gba["ejecutable"] == "Hack v1.gba")
comprobar("el motor gba exige una ROM .gba", fg.validar({**bueno, "motor": "gba", "ejecutable": "x.exe"}) != [])
comprobar("descendientes de un proceso", os.getpid() in fg.descendientes(os.getppid()))

# ── parches UPS ──
import struct as _struct, zlib as _z


def _num(v):
    out = bytearray()
    while True:
        x = v & 0x7F
        v >>= 7
        if v == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        v -= 1


def crear_ups(base, final):
    cuerpo, i, anterior = bytearray(b"UPS1" + _num(len(base)) + _num(len(final))), 0, 0
    while i < len(final):
        b = base[i] if i < len(base) else 0
        if final[i] == b:
            i += 1
            continue
        cuerpo += _num(i - anterior)
        while i < len(final) and final[i] != (base[i] if i < len(base) else 0):
            cuerpo.append(final[i] ^ (base[i] if i < len(base) else 0))
            i += 1
        cuerpo.append(0)
        i += 1
        anterior = i
    cuerpo += _struct.pack("<II", _z.crc32(base), _z.crc32(final))
    return bytes(cuerpo + _struct.pack("<I", _z.crc32(cuerpo)))


base_rom = bytes(range(256)) * 4
final_rom = bytearray(base_rom)
final_rom[10:14] = b"HACK"
final_rom[700] = 0
final_rom += b"extra"
ups = crear_ups(base_rom, bytes(final_rom))
comprobar("aplica un parche UPS", fg.roms.aplicar_ups(ups, base_rom) == bytes(final_rom))
try:
    fg.roms.aplicar_ups(ups, base_rom[:-1] + b"x")
    comprobar("rechaza una ROM base distinta", False)
except ValueError as e:
    comprobar("rechaza una ROM base distinta", "no es la base" in str(e))
(TMP / "hack.ups").write_bytes(ups)
with zipfile.ZipFile(TMP / "rom.zip", "w") as z:
    z.writestr("Juego (USA).gba", base_rom)
id_hack = fg.parchear(TMP / "hack.ups", TMP / "rom.zip", "Mi Hack", avisar=lambda *_: None)
juego_hack = fg.leer_catalogo()[0][id_hack]
comprobar("parchear importa el resultado con mGBA", juego_hack["motor"] == "gba"
          and (fg.carpeta_de(juego_hack) / juego_hack["ejecutable"]).read_bytes() == bytes(final_rom))

# ── ROMs oficiales: identificar, BPS, IPS y Nuzlocke ──
R = fg.roms


def rom_con(ruta, desplazamiento, datos, tam=0x1200):
    b = bytearray(tam)
    b[desplazamiento:desplazamiento + len(datos)] = datos
    ruta.write_bytes(bytes(b))
    return ruta


comprobar("identifica Pokémon Rojo (GB)", R.identificar(rom_con(TMP / "a.gb", 0x134, b"POKEMON RED"))["generacion"] == 1)
comprobar("identifica Cristal (GBC)", R.identificar(rom_con(TMP / "a.gbc", 0x134, b"PM_CRYSTAL"))["nombre"] == "Pokémon Cristal")
comprobar("identifica Esmeralda (GBA)", R.identificar(rom_con(TMP / "e.gba", 0xAC, b"BPES"))["nombre"] == "Pokémon Esmeralda")
comprobar("identifica Platino (NDS)", R.identificar(rom_con(TMP / "p.nds", 0x0C, b"CPUS"))["generacion"] == 4)
comprobar("identifica Ultrasol (3DS)", R.identificar(rom_con(TMP / "u.3ds", 0x1150, b"CTR-P-A2AA"))["nombre"] == "Pokémon Ultrasol")
comprobar("identifica Colosseum (GameCube)", R.identificar(rom_con(TMP / "c.iso", 0, b"GC6E"))["nombre"] == "Pokémon Colosseum")
(TMP / "Escarlata [0100A3D008C5C000].nsp").write_bytes(b"PFS0")
comprobar("identifica Escarlata (Switch) por su ID", R.identificar(TMP / "Escarlata [0100A3D008C5C000].nsp")["generacion"] == 9)
comprobar("una ROM desconocida no se inventa", R.identificar(rom_con(TMP / "x.gba", 0xAC, b"ZZZZ")) is None)
oficial_rom = rom_con(TMP / "Rojo.gb", 0x134, b"POKEMON RED")
id_of = fg.importar(oficial_rom, avisar=lambda *_: None)
comprobar("una ROM oficial se importa como juego oficial y con su nombre",
          fg.leer_catalogo()[0][id_of]["oficial"] is True and fg.leer_catalogo()[0][id_of]["nombre"] == "Pokémon Rojo")
comprobar("un hack parcheado no cuenta como oficial", fg.leer_catalogo()[0][id_hack]["oficial"] is False)
comprobar("«oficial» tiene que ser booleano", fg.validar({**bueno, "oficial": "sí"}) != [])
comprobar("cada extensión va a su motor", [R.motor_de(f"j{e}") for e in (".gb", ".nds", ".cia", ".rvz", ".xci", ".txt")]
          == ["gba", "nds", "3ds", "gamecube", "switch", None])

d_bps = R.aplicar_bps
base_b = bytes(range(200))
final_b = b"HOLA" + base_b[4:] + b"!"
cuerpo = bytearray(b"BPS1" + _num(len(base_b)) + _num(len(final_b)) + _num(0))
cuerpo += _num(((4 - 1) << 2) | 1) + b"HOLA"                       # TargetRead de 4
cuerpo += _num(((len(base_b) - 4 - 1) << 2) | 0)                    # SourceRead del resto
cuerpo += _num(((1 - 1) << 2) | 1) + b"!"
cuerpo += _struct.pack("<II", _z.crc32(base_b), _z.crc32(final_b))
bps = bytes(cuerpo + _struct.pack("<I", _z.crc32(cuerpo)))
comprobar("aplica un parche BPS", R.aplicar_parche(bps, base_b) == final_b)
ips = b"PATCH" + (10).to_bytes(3, "big") + (3).to_bytes(2, "big") + b"abc" \
      + (300).to_bytes(3, "big") + (0).to_bytes(2, "big") + (4).to_bytes(2, "big") + b"Z" + b"EOF"
salida_ips = R.aplicar_parche(ips, base_b)
comprobar("aplica un parche IPS (con RLE y creciendo la ROM)", salida_ips[10:13] == b"abc" and salida_ips[300:304] == b"ZZZZ")
try:
    R.aplicar_parche(b"basura", base_b)
    comprobar("rechaza un parche desconocido", False)
except ValueError:
    comprobar("rechaza un parche desconocido", True)

# ── hacks con parche oficial (Boundless Black 2 y compañía) ──
import hashlib as _h
bb2 = fg.leer_catalogo()[0].get("pokemon-boundless-black-2")
comprobar("Boundless Black 2 está en el catálogo con su parche oficial", bb2 and bb2["motor"] == "nds"
          and bb2["parche"].startswith("https://magickappy.github.io/") and fg.ficha(bb2)["parche"])
comprobar("«parche» sin CRC de la base se rechaza",
          any("parche_base" in e for e in fg.validar({**bb2, "parche_base": ""})))
comprobar("«parche» que no es https se rechaza", fg.validar({**bb2, "parche": "http://x/p.xdelta"}) != [])
rom_b2 = bytearray(4096)
rom_b2[0x0C:0x10] = b"IREO"                                    # cabecera de Negro 2
parche_ips = b"PATCH" + (0x200).to_bytes(3, "big") + (2).to_bytes(2, "big") + b"BB" + b"EOF"
hack = dict(bb2, id="hack-prueba", carpeta="hack-prueba", parche_base=f"{_z.crc32(bytes(rom_b2)):08X}",
            parche_sha256=_h.sha256(R.aplicar_parche(parche_ips, bytes(rom_b2))).hexdigest())
escribir(TMP / "Descargas/ROMS/b2.nds", "")
(TMP / "Descargas/ROMS/b2.nds").write_bytes(bytes(rom_b2))
fg.HOME = TMP
bajar_real, fg.bajar_parche = fg.bajar_parche, lambda juego, avisar=print: parche_ips
comprobar("encuentra la ROM base por su CRC32 en Descargas",
          fg.buscar_base(hack, lambda *_: None) == TMP / "Descargas/ROMS/b2.nds")
fg.instalar_parche(hack, avisar=lambda *_: None)
instalado = fg.carpeta_de(hack) / hack["ejecutable"]
comprobar("instala el hack parcheado en su carpeta y queda instalado",
          instalado.read_bytes()[0x200:0x202] == b"BB" and fg.ficha(hack)["instalado"])
instalado.unlink()
try:
    fg.instalar_parche(dict(hack, parche_sha256="0" * 64), avisar=lambda *_: None)
    comprobar("rechaza un resultado que no coincide con el SHA-256 del autor", False)
except ValueError:
    comprobar("rechaza un resultado que no coincide con el SHA-256 del autor", not instalado.exists())
try:
    fg.instalar_parche(dict(hack, parche_base="12345678"), TMP / "Descargas/ROMS/b2.nds", avisar=lambda *_: None)
    comprobar("rechaza una ROM base que no es la del parche", False)
except ValueError:
    comprobar("rechaza una ROM base que no es la del parche", True)
fg.bajar_parche = bajar_real

nz = fg.guardar_nuzlocke("mio", {"activo": True, "reglas": {"apodos": False, "raro": True},
                                  "capturas": [{"zona": "Ruta 1", "pokemon": "Pidgey", "estado": "zombi"}, "basura"]})
comprobar("el Nuzlocke se guarda limpio", nz["activo"] and nz["reglas"]["apodos"] is False and "raro" not in nz["reglas"]
          and nz["capturas"] == [{"zona": "Ruta 1", "pokemon": "Pidgey", "apodo": "", "pareja": "", "estado": "equipo"}])
comprobar("y se recupera en la ficha", fg.ficha(mio)["nuzlocke"]["capturas"][0]["pokemon"] == "Pidgey")
try:
    fg.guardar_nuzlocke("../fuera", {})
    comprobar("el Nuzlocke no escribe fuera de su carpeta", False)
except ValueError:
    comprobar("el Nuzlocke no escribe fuera de su carpeta", True)

comprobar("nombre No-Intro para buscar la carátula", fg.roms.nombres_caratula(
    "1248 - Pokemon - Edicion Diamante (Spain) (Rev 5) [b].nds") == ["Pokemon - Edicion Diamante (Spain) (Rev 5)",
                                                                    "Pokemon - Edicion Diamante (Spain)"])

# ── desafíos como versiones aparte ──
juego_rojo = fg.leer_catalogo()[0][id_of]
id_dual = fg.crear_desafio(juego_rojo, "duallocke", avisar=lambda *_: None)
dual = fg.leer_catalogo()[0][id_dual]
comprobar("el desafío crea su propia versión, en Fangames y con su ROM",
          dual["desafio"] == "duallocke" and dual["base"] == id_of and dual["oficial"] is False
          and (fg.carpeta_de(dual) / dual["ejecutable"]).read_bytes() == (fg.carpeta_de(juego_rojo) / juego_rojo["ejecutable"]).read_bytes())
nz_dual = fg.cargar_nuzlocke(id_dual)
comprobar("y el seguimiento empieza activo con sus reglas", nz_dual["activo"] and nz_dual["desafio"] == "duallocke"
          and nz_dual["reglas"]["parejas"] and not nz_dual["reglas"]["monotipo"])
comprobar("un segundo desafío igual no pisa al primero", fg.crear_desafio(juego_rojo, "duallocke", avisar=lambda *_: None) != id_dual)
try:
    fg.crear_desafio(juego_rojo, "inventado", avisar=lambda *_: None)
    comprobar("rechaza un desafío desconocido", False)
except ValueError:
    comprobar("rechaza un desafío desconocido", True)

# ── compartir el seguimiento con un amigo (Duallocke, Soul Link) ──
fg.guardar_nuzlocke(id_dual, {**nz_dual, "capturas": [
    {"zona": "Ruta 1", "pokemon": "Pidgey", "apodo": "Pío"}, {"zona": "Ruta 2", "pokemon": "Caterpie"}]})
exportado = fg.exportar_nuzlocke(fg.leer_catalogo()[0][id_dual])
comprobar("el seguimiento exportado lleva formato, jugador y capturas",
          exportado["formato"] == fg.FORMATO_SEGUIMIENTO and exportado["jugador"] and len(exportado["nuzlocke"]["capturas"]) == 2)
suyo = {"formato": fg.FORMATO_SEGUIMIENTO, "jugador": "Lucía", "nuzlocke": {**nz_dual, "capturas": [
    {"zona": "ruta 1 ", "pokemon": "Rattata", "apodo": "Rata", "estado": "muerto"}, {"zona": "Bosque", "pokemon": "Weedle"}]}}
escribir(TMP / "suyo.json", json.dumps(suyo))
unido = fg.importar_companero(fg.leer_catalogo()[0][id_dual], TMP / "suyo.json")
comprobar("importa el seguimiento del compañero con su nombre", unido["companero"]["nombre"] == "Lucía"
          and len(unido["companero"]["capturas"]) == 2)
comprobar("empareja por zona sin mirar mayúsculas ni espacios", unido["capturas"][0]["pareja"] == "Rata"
          and unido["capturas"][1]["pareja"] == "")
comprobar("si muere su pareja, muere el tuyo (Duallocke)", unido["capturas"][0]["estado"] == "muerto"
          and unido["capturas"][1]["estado"] == "equipo")
escribir(TMP / "otro.json", json.dumps({"capturas": []}))
try:
    fg.importar_companero(fg.leer_catalogo()[0][id_dual], TMP / "otro.json")
    comprobar("rechaza un .json que no es un seguimiento", False)
except ValueError:
    comprobar("rechaza un .json que no es un seguimiento", True)

# ── instalar un juego del catálogo desde su .zip ──
catalogo = fg.leer_catalogo()[0]
base_reloaded = catalogo["reloaded"]
zip_reloaded = TMP / "Reloaded.zip"
with zipfile.ZipFile(zip_reloaded, "w") as z:
    z.writestr("Pokemon Reloaded/Reloaded.exe", b"MZ" + b"\\Software\\Game Maker\\ TRunnerForm" + b"0" * 64)
    z.writestr("Pokemon Reloaded/data/x.txt", "x")
if not fg.ficha(base_reloaded)["instalado"]:
    instalado = fg.importar(zip_reloaded, base=base_reloaded, avisar=lambda *_: None)
    nuevo = fg.leer_catalogo()[0]["reloaded"]
    comprobar("instala en el id del catálogo", instalado == "reloaded" and fg.ficha(nuevo)["instalado"])
    comprobar("conserva la ficha del catálogo y pone el ejecutable detectado", nuevo["nombre"] == base_reloaded["nombre"]
              and nuevo["motor"] == "opengmk" and nuevo["ejecutable"] == "Reloaded.exe")
    comprobar("no deja manifiestos temporales", not list(fg.PROPIOS.glob("*instalando*")))
    try:
        fg.importar(zip_reloaded, base=nuevo, avisar=lambda *_: None)
        comprobar("no reinstala encima de uno instalado", False)
    except ValueError:
        comprobar("no reinstala encima de uno instalado", True)
comprobar("la ficha trae descarga (la web si no hay otra) y texto de online",
          fg.ficha(catalogo["anil"])["descarga"] and fg.ficha(catalogo["anil"])["online"])

# ── las mismas teclas en todo ──
import fangames_teclas as teclas
melon = teclas.melonds("[Instance0.Keyboard]\nA = -1\nB = 70\nHK_VolumeUp = -1\n\n[Instance0.Window0]\nx = 1\n")
comprobar("melonDS: rellena los botones sin tecla con el esquema", "A = 88" in melon and "Start = 16777220" in melon)
comprobar("melonDS: no pisa lo que cambió el jugador ni los atajos", "B = 70" in melon and "HK_VolumeUp = -1" in melon)
comprobar("melonDS: no toca las otras secciones", melon.endswith("\n\n[Instance0.Window0]\nx = 1\n"))
aza = teclas.azahar('profiles\\1\\button_a="code:65,engine:keyboard"\nprofiles\\1\\button_a\\default=true\n'
                    'profiles\\1\\button_b="code:70,engine:keyboard"\nprofiles\\1\\button_b\\default=false\n')
comprobar("Azahar: cambia los botones de fábrica", 'button_a="code:88,engine:keyboard"' in aza and "button_a\\default=false" in aza)
comprobar("Azahar: respeta los que cambió el jugador", 'button_b="code:70,engine:keyboard"' in aza)
fg.guardar_ajustes({"teclas_unificadas": True})
fg._mkxp_json({"compat": []}, mio_carpeta := fg.carpeta_de(mio))
comprobar("con teclas unificadas, los juegos de mkxp-z llevan la precarga de teclas",
          "compat/teclas.rb" in (mio_carpeta / "mkxp.json").read_text())
fg.guardar_ajustes({"teclas_unificadas": False})
fg._mkxp_json({"compat": []}, mio_carpeta)
comprobar("y sin ellas, no", "teclas.rb" not in (mio_carpeta / "mkxp.json").read_text())

print(f"\n{'Todo bien' if not fallos else f'{fallos} fallos'}")
sys.exit(1 if fallos else 0)
