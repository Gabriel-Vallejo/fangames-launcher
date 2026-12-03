"""ROMs de los juegos oficiales de Pokémon para el launcher: qué juego es, parches y Nuzlocke.

Sin dependencias: lo usa trucha-fangames (importar, parchear, ficha) y se prueba en tests/fangames.test.py."""
import json
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

# extensión de la ROM → motor de trucha-fangames
EXTENSIONES = {
    "gba": (".gb", ".gbc", ".gba"),
    "nds": (".nds",),
    "3ds": (".3ds", ".cci", ".cia", ".cxi"),
    "gamecube": (".iso", ".gcm", ".rvz", ".ciso", ".gcz", ".wia", ".wbfs"),
    "switch": (".nsp", ".xci"),
}

# GB por título; GBA/NDS por los 3 primeros caracteres del código (el 4.º es la región);
# 3DS por el código de producto y GameCube por el ID del disco.
JUEGOS_GB = {"POKEMON RED": ("Pokémon Rojo", 1), "POKEMON BLUE": ("Pokémon Azul", 1),
             "POKEMON GREEN": ("Pokémon Verde", 1), "POKEMON YELLOW": ("Pokémon Amarillo", 1),
             "POKEMON_GLD": ("Pokémon Oro", 2), "POKEMON_SLV": ("Pokémon Plata", 2),
             "PM_CRYSTAL": ("Pokémon Cristal", 2)}
JUEGOS_CODIGO = {
    "AXV": ("Pokémon Rubí", 3), "AXP": ("Pokémon Zafiro", 3), "BPE": ("Pokémon Esmeralda", 3),
    "BPR": ("Pokémon Rojo Fuego", 3), "BPG": ("Pokémon Verde Hoja", 3),
    "ADA": ("Pokémon Diamante", 4), "APA": ("Pokémon Perla", 4), "CPU": ("Pokémon Platino", 4),
    "IPK": ("Pokémon Oro HeartGold", 4), "IPG": ("Pokémon Plata SoulSilver", 4),
    "IRB": ("Pokémon Negro", 5), "IRA": ("Pokémon Blanco", 5),
    "IRE": ("Pokémon Negro 2", 5), "IRD": ("Pokémon Blanco 2", 5),
    "GC6": ("Pokémon Colosseum", 3), "GXX": ("Pokémon XD: Tempestad Oscura", 3),
    "EKJ": ("Pokémon X", 6), "EK2": ("Pokémon Y", 6), "ECR": ("Pokémon Rubí Omega", 6),
    "ECL": ("Pokémon Zafiro Alfa", 6), "BND": ("Pokémon Sol", 7), "BNE": ("Pokémon Luna", 7),
    "A2A": ("Pokémon Ultrasol", 7), "A2B": ("Pokémon Ultraluna", 7),
}
# ficha de cada juego oficial: (región, año de salida en Japón, descripción)
FICHAS = {
    "Pokémon Rojo": ("Kanto", "1996", "Donde empezó todo: sales de Pueblo Paleta para completar la Pokédex de 151 especies y vencer a la Liga."),
    "Pokémon Azul": ("Kanto", "1996", "La versión gemela de Rojo, con sus propias exclusivas para completar los 151 Pokémon de Kanto."),
    "Pokémon Amarillo": ("Kanto", "1998", "Kanto siguiendo el anime: empiezas con Pikachu, que te sigue fuera de la Poké Ball."),
    "Pokémon Oro": ("Johto y Kanto", "1999", "Johto con día y noche, crianza, Pokémon shiny y la vuelta a Kanto después de la Liga."),
    "Pokémon Plata": ("Johto y Kanto", "1999", "La versión gemela de Oro, con Lugia en su portada."),
    "Pokémon Cristal": ("Johto y Kanto", "2000", "Johto con la historia de Suicune, entrenadora elegible y combates animados."),
    "Pokémon Rubí": ("Hoenn", "2002", "Hoenn y el Equipo Magma: llegan las habilidades, las naturalezas, los combates dobles y los concursos."),
    "Pokémon Zafiro": ("Hoenn", "2002", "Hoenn y el Equipo Aqua, con Kyogre como legendario."),
    "Pokémon Esmeralda": ("Hoenn", "2004", "Hoenn con Magma y Aqua a la vez, Rayquaza y el Frente de Batalla."),
    "Pokémon Rojo Fuego": ("Kanto e islas Sete", "2004", "El remake de Rojo en GBA, con las islas Sete al terminar la Liga."),
    "Pokémon Verde Hoja": ("Kanto e islas Sete", "2004", "El remake de Verde en GBA, gemelo de Rojo Fuego."),
    "Pokémon Diamante": ("Sinnoh", "2006", "Sinnoh y el Equipo Galaxia: llegan el ataque físico/especial por movimiento y el intercambio por Wi-Fi."),
    "Pokémon Perla": ("Sinnoh", "2006", "La versión gemela de Diamante, con Palkia."),
    "Pokémon Platino": ("Sinnoh", "2008", "Sinnoh ampliado con el Mundo Distorsión y Giratina."),
    "Pokémon Oro HeartGold": ("Johto y Kanto", "2009", "El remake de Oro en DS, con el Pokéwalker y tu Pokémon siguiéndote por el mapa."),
    "Pokémon Plata SoulSilver": ("Johto y Kanto", "2009", "El remake de Plata en DS, gemelo de HeartGold."),
    "Pokémon Negro": ("Teselia", "2010", "Teselia y el Equipo Plasma: 156 Pokémon nuevos y una de las historias más trabajadas de la saga."),
    "Pokémon Blanco": ("Teselia", "2010", "La versión gemela de Negro, con Reshiram."),
    "Pokémon Negro 2": ("Teselia", "2012", "Secuela directa de Negro y Blanco: Teselia dos años después, con el Pokéwood y el Mundo Pokémon."),
    "Pokémon Blanco 2": ("Teselia", "2012", "La versión gemela de Negro 2."),
    "Pokémon X": ("Kalos", "2013", "El salto a 3D en Kalos: megaevoluciones y el tipo Hada."),
    "Pokémon Y": ("Kalos", "2013", "La versión gemela de X, con Yveltal."),
    "Pokémon Rubí Omega": ("Hoenn", "2014", "El remake de Rubí en 3DS, con el Episodio Delta y nuevas megaevoluciones."),
    "Pokémon Zafiro Alfa": ("Hoenn", "2014", "El remake de Zafiro en 3DS, gemelo de Rubí Omega."),
    "Pokémon Sol": ("Alola", "2016", "Las islas de Alola: pruebas en lugar de gimnasios, movimientos Z y formas regionales."),
    "Pokémon Luna": ("Alola", "2016", "La versión gemela de Sol, con Lunala."),
    "Pokémon Ultrasol": ("Alola", "2017", "Alola revisada, con Necrozma, los Ultraumbrales y el Equipo Rainbow Rocket."),
    "Pokémon Ultraluna": ("Alola", "2017", "La versión gemela de Ultrasol."),
}

# Switch: sin claves no se lee la cabecera; el ID del título suele venir en el nombre del archivo
JUEGOS_SWITCH = {
    "010003F003A34000": ("Pokémon Let's Go, Pikachu!", 7), "0100187003A36000": ("Pokémon Let's Go, Eevee!", 7),
    "0100ABF008968000": ("Pokémon Espada", 8), "01008DB008C2C000": ("Pokémon Escudo", 8),
    "0100000011D90000": ("Pokémon Diamante Brillante", 8), "010018E011D92000": ("Pokémon Perla Reluciente", 8),
    "01001F5010DFA000": ("Leyendas Pokémon: Arceus", 8),
    "0100A3D008C5C000": ("Pokémon Escarlata", 9), "01008F6008C5E000": ("Pokémon Púrpura", 9),
}
# carpeta de libretro-thumbnails (carátulas con nombres No-Intro) según la extensión de la ROM
SISTEMAS_CARATULA = {".gb": "Nintendo_-_Game_Boy", ".gbc": "Nintendo_-_Game_Boy_Color",
                     ".gba": "Nintendo_-_Game_Boy_Advance", ".nds": "Nintendo_-_Nintendo_DS",
                     ".3ds": "Nintendo_-_Nintendo_3DS", ".cci": "Nintendo_-_Nintendo_3DS", ".cia": "Nintendo_-_Nintendo_3DS",
                     ".iso": "Nintendo_-_GameCube", ".rvz": "Nintendo_-_GameCube", ".gcm": "Nintendo_-_GameCube"}


def nombres_caratula(rom):
    """Nombres No-Intro con los que buscar la carátula: el del archivo sin numeración de release ni [etiquetas]."""
    base = re.sub(r"^[a-z]?\d+ - ", "", Path(rom).stem)          # «1248 - Pokemon - …» de los packs numerados
    base = re.sub(r"\s*\[[^\]]*\]", "", base).strip()
    sin_rev = re.sub(r"\s*\((Rev|v)\s*[\d.]+\)", "", base).strip()
    extra = [f"{base} (GB Compatible)"] if Path(rom).suffix.lower() == ".gbc" else []   # No-Intro marca así los GBC duales
    return list(dict.fromkeys([base, sin_rev, *extra]))


# lo que el Universal Pokemon Randomizer ZX sabe modificar (1.ª a 7.ª generación, sin Colosseum/XD ni Switch)
RANDOMIZABLES = {"gba", "nds", "3ds"}


def motor_de(ruta):
    ext = Path(ruta).suffix.lower()
    return next((m for m, exts in EXTENSIONES.items() if ext in exts), None)


def identificar(ruta):
    """{"nombre", "generacion"} si la ROM es de un juego oficial de Pokémon que conozco; si no, None."""
    ruta = Path(ruta)
    motor = motor_de(ruta)
    try:
        with open(ruta, "rb") as f:
            cabecera = f.read(0x1200)
    except OSError:
        return None
    juego = None
    if motor == "gba" and ruta.suffix.lower() in (".gb", ".gbc"):
        titulo = cabecera[0x134:0x144].split(b"\0")[0].decode("ascii", "replace").strip()
        juego = next((v for k, v in JUEGOS_GB.items() if titulo.startswith(k)), None)
    elif motor == "gba":
        juego = JUEGOS_CODIGO.get(cabecera[0xAC:0xAF].decode("ascii", "replace"))
    elif motor == "nds":
        juego = JUEGOS_CODIGO.get(cabecera[0x0C:0x0F].decode("ascii", "replace"))
    elif motor == "3ds":
        producto = cabecera[0x1150:0x1160].split(b"\0")[0].decode("ascii", "replace")   # CTR-P-EKJA
        juego = JUEGOS_CODIGO.get(producto[6:9]) if producto.startswith("CTR-") else None
    elif motor == "gamecube":
        juego = JUEGOS_CODIGO.get(cabecera[0:3].decode("ascii", "replace"))
    elif motor == "switch":
        titulo = re.search(r"0100[0-9A-F]{12}", ruta.name.upper())
        juego = JUEGOS_SWITCH.get(titulo.group(0)) if titulo else None
    return {"nombre": juego[0], "generacion": juego[1]} if juego else None


# ── parches ────────────────────────────────────────────────────────────────
def _numero(datos, pos):
    """Entero de longitud variable de UPS/BPS; devuelve (valor, nueva posición)."""
    valor, desplazamiento = 0, 1
    while True:
        byte = datos[pos]
        pos += 1
        valor += (byte & 0x7F) * desplazamiento
        if byte & 0x80:
            return valor, pos
        desplazamiento <<= 7
        valor += desplazamiento


def _comprobar_crc(parche, rom, formato):
    crc_base, crc_final, crc_parche = struct.unpack("<III", parche[-12:])
    if zlib.crc32(parche[:-4]) != crc_parche:
        raise ValueError(f"el parche {formato} está dañado")
    if zlib.crc32(rom) != crc_base:
        raise ValueError("esta ROM no es la base que pide el parche (versión o idioma distintos)")
    return crc_final


MAX_ROM = 512 * 1024 * 1024   # ninguna ROM de GB a 3DS pasa de aquí: un parche que pida más es basura u hostil


def _tamano_valido(tamano):
    if tamano > MAX_ROM:
        raise ValueError("el parche pide una ROM de más de 512 MB")
    return tamano


def aplicar_ups(parche, rom):
    """UPS: comprueba con sus CRC que la ROM es la base que pide y que el resultado es bueno."""
    if parche[:4] != b"UPS1" or len(parche) < 18:
        raise ValueError("no es un parche UPS")
    crc_final = _comprobar_crc(parche, rom, "UPS")
    _, pos = _numero(parche, 4)
    tamano, pos = _numero(parche, pos)
    salida = bytearray(rom[:_tamano_valido(tamano)].ljust(tamano, b"\0"))
    i, fin = 0, len(parche) - 12
    while pos < fin:
        salto, pos = _numero(parche, pos)
        i += salto
        while pos < fin and parche[pos] != 0:
            if i < tamano:
                salida[i] ^= parche[pos]
            i += 1
            pos += 1
        pos += 1
        i += 1
    if zlib.crc32(salida) != crc_final:
        raise ValueError("el resultado no cuadra con el parche")
    return bytes(salida)


def aplicar_bps(parche, rom):
    """BPS (el formato de Flips), con las mismas comprobaciones de CRC que UPS."""
    if parche[:4] != b"BPS1" or len(parche) < 19:
        raise ValueError("no es un parche BPS")
    crc_final = _comprobar_crc(parche, rom, "BPS")
    _, pos = _numero(parche, 4)
    tamano, pos = _numero(parche, pos)
    largo_meta, pos = _numero(parche, pos)
    pos += largo_meta
    salida = bytearray(_tamano_valido(tamano))
    escrito = origen_rel = destino_rel = 0
    fin = len(parche) - 12
    while pos < fin:
        dato, pos = _numero(parche, pos)
        accion, largo = dato & 3, (dato >> 2) + 1
        if escrito + largo > tamano:
            raise ValueError("el parche BPS se sale del tamaño de la ROM")
        if accion == 0:                                  # SourceRead
            salida[escrito:escrito + largo] = rom[escrito:escrito + largo]
        elif accion == 1:                                # TargetRead
            salida[escrito:escrito + largo] = parche[pos:pos + largo]
            pos += largo
        else:
            desplazamiento, pos = _numero(parche, pos)
            desplazamiento = (-1 if desplazamiento & 1 else 1) * (desplazamiento >> 1)
            if accion == 2:                              # SourceCopy
                origen_rel += desplazamiento
                salida[escrito:escrito + largo] = rom[origen_rel:origen_rel + largo]
                origen_rel += largo
            else:                                        # TargetCopy: puede solaparse, va byte a byte
                destino_rel += desplazamiento
                for k in range(largo):
                    salida[escrito + k] = salida[destino_rel + k]
                destino_rel += largo
        escrito += largo
    if zlib.crc32(salida) != crc_final:
        raise ValueError("el resultado no cuadra con el parche")
    return bytes(salida)


def aplicar_ips(parche, rom):
    """IPS: no trae CRC, así que no puede comprobar la base; solo que el parche está bien formado."""
    if parche[:5] != b"PATCH":
        raise ValueError("no es un parche IPS")
    salida, pos = bytearray(rom), 5
    while parche[pos:pos + 3] != b"EOF":
        if pos + 5 > len(parche):
            raise ValueError("el parche IPS está cortado")
        destino = int.from_bytes(parche[pos:pos + 3], "big")
        largo = int.from_bytes(parche[pos + 3:pos + 5], "big")
        pos += 5
        if largo == 0:                                   # RLE: un byte repetido
            largo = int.from_bytes(parche[pos:pos + 2], "big")
            bloque, pos = parche[pos + 2:pos + 3] * largo, pos + 3
        else:
            bloque, pos = parche[pos:pos + largo], pos + largo
        if destino + largo > MAX_ROM:
            raise ValueError("el parche IPS escribe fuera de cualquier ROM razonable")
        if destino + largo > len(salida):
            salida.extend(b"\0" * (destino + largo - len(salida)))
        salida[destino:destino + largo] = bloque
    if len(parche) >= pos + 6:                           # truncado opcional tras EOF
        salida = salida[:int.from_bytes(parche[pos + 3:pos + 6], "big")]
    return bytes(salida)


def aplicar_xdelta(parche, rom, programa=None):
    """xdelta (lo habitual en hacks de NDS) con el xdelta3 que se le pase o, si no, el del sistema."""
    programa = programa or shutil.which("xdelta3")
    if not programa:
        raise ValueError("para parches xdelta hace falta xdelta3: instálalo con tu gestor de paquetes "
                         "(sudo pacman -S xdelta3, sudo apt install xdelta3) o, en Windows, desde Ajustes → Motores")
    with tempfile.TemporaryDirectory() as tmp:
        base, delta, salida = Path(tmp) / "base", Path(tmp) / "parche", Path(tmp) / "salida"
        base.write_bytes(rom)
        delta.write_bytes(parche)
        r = subprocess.run([str(programa), "-d", "-s", str(base), str(delta), str(salida)], capture_output=True, text=True)
        if r.returncode:
            raise ValueError(f"xdelta no ha podido aplicarlo: {r.stderr.strip()[:200]}")
        return salida.read_bytes()


def aplicar_parche(parche, rom, xdelta=None):
    """Elige el formato por la cabecera del parche (`xdelta`: ruta al programa xdelta3, si no está en el PATH)."""
    if parche[:4] == b"UPS1":
        return aplicar_ups(parche, rom)
    if parche[:4] == b"BPS1":
        return aplicar_bps(parche, rom)
    if parche[:5] == b"PATCH":
        return aplicar_ips(parche, rom)
    if parche[:3] == b"\xd6\xc3\xc4":
        return aplicar_xdelta(parche, rom, xdelta)
    raise ValueError("no reconozco el parche (admito .ups, .bps, .ips y .xdelta)")


EXTENSIONES_PARCHE = (".ups", ".bps", ".ips", ".xdelta", ".vcdiff")


# ── Nuzlocke ───────────────────────────────────────────────────────────────
REGLAS = {
    "una_captura": "Solo el primer Pokémon de cada zona",
    "debilitado_muerto": "Si se debilita, está muerto",
    "apodos": "Apodo a todas las capturas",
    "clausula_duplicados": "Cláusula de duplicados",
    "clausula_shiny": "Cláusula shiny",
    "sin_objetos_combate": "Sin objetos en combate",
    "limite_nivel": "No superar el nivel del siguiente líder",
    "modo_fijo": "Estilo de combate «Fijo» (sin cambios gratis)",
    "aleatorio": "Juego aleatorizado (Pokémon, tipos, entrenadores)",
    "parejas": "Capturas en pareja (Duallocke, Soul Link, Wedlocke)",
    "muere_pareja": "Si cae uno de la pareja, cae el otro",
    "monotipo": "Solo Pokémon de un tipo",
}

# desafíos que se crean como una versión aparte del juego, igual que un hack: id → (nombre, descripción, reglas)
_BASE = ["una_captura", "debilitado_muerto", "apodos", "clausula_duplicados", "clausula_shiny"]
DESAFIOS = {
    "nuzlocke": ("Nuzlocke", "El clásico: una captura por zona, apodo a todas y, si se debilita, está muerto.", _BASE),
    "hardcore": ("Nuzlocke Hardcore", "Nuzlocke sin objetos en combate, en estilo Fijo y sin superar el nivel del siguiente líder.",
                 _BASE + ["sin_objetos_combate", "modo_fijo", "limite_nivel"]),
    "randomlocke": ("Randomlocke", "Nuzlocke sobre una versión aleatoria del juego: Pokémon, tipos y entrenadores cambiados.",
                    _BASE + ["aleatorio"]),
    "duallocke": ("Duallocke", "Nuzlocke a dos (dos jugadores o dos juegos): cada captura tiene su pareja y caen juntas.",
                  _BASE + ["parejas", "muere_pareja"]),
    "soullink": ("Soul Link", "Como el Duallocke: los Pokémon de la misma zona quedan unidos por el alma.",
                 _BASE + ["parejas", "muere_pareja"]),
    "wedlocke": ("Wedlocke", "Nuzlocke en parejas de macho y hembra que solo combaten juntas.", _BASE + ["parejas"]),
    "monolocke": ("Monolocke", "Nuzlocke con Pokémon de un solo tipo.", _BASE + ["monotipo"]),
}
ESTADOS_CAPTURA = ("equipo", "caja", "muerto", "fallido")
NUZLOCKE_VACIO = {"activo": False, "desafio": None,
                  "reglas": {k: k in ("una_captura", "debilitado_muerto", "apodos") for k in REGLAS}, "capturas": [],
                  "companero": {"nombre": "", "capturas": []}}   # el seguimiento del amigo en un Duallocke o Soul Link


def nuzlocke_de_desafio(tipo):
    """Seguimiento ya en marcha con las reglas del desafío."""
    nombre, _, reglas = DESAFIOS[tipo]
    return {"activo": True, "desafio": tipo, "reglas": {k: k in reglas for k in REGLAS}, "capturas": [],
            "companero": {"nombre": "", "capturas": []}}


def limpiar_nuzlocke(datos):
    """Deja solo campos conocidos y del tipo correcto (lo manda la interfaz: no hay que fiarse)."""
    limpio = json.loads(json.dumps(NUZLOCKE_VACIO))
    if not isinstance(datos, dict):
        return limpio
    limpio["activo"] = bool(datos.get("activo"))
    limpio["desafio"] = datos.get("desafio") if datos.get("desafio") in DESAFIOS else None
    reglas = datos.get("reglas") if isinstance(datos.get("reglas"), dict) else {}
    for clave in REGLAS:
        limpio["reglas"][clave] = bool(reglas.get(clave, limpio["reglas"][clave]))
    limpio["capturas"] = _capturas(datos.get("capturas"))
    companero = datos.get("companero") if isinstance(datos.get("companero"), dict) else {}
    limpio["companero"] = {"nombre": str(companero.get("nombre", ""))[:40], "capturas": _capturas(companero.get("capturas"))}
    return limpio


def _capturas(lista):
    limpias = []
    for c in (lista if isinstance(lista, list) else [])[:500]:
        if not isinstance(c, dict):
            continue
        limpias.append({
            "zona": str(c.get("zona", ""))[:60], "pokemon": str(c.get("pokemon", ""))[:40],
            "apodo": str(c.get("apodo", ""))[:30], "pareja": str(c.get("pareja", ""))[:40],
            "estado": c.get("estado") if c.get("estado") in ESTADOS_CAPTURA else "equipo"})
    return limpias


def unir_companero(propio, ajeno, nombre):
    """Mete el seguimiento de tu compañero (Duallocke, Soul Link…) y empareja vuestras capturas por zona: su
    Pokémon pasa a ser la pareja del tuyo y, si la regla lo pide, cuando cae el suyo cae el tuyo."""
    propio, ajeno = limpiar_nuzlocke(propio), limpiar_nuzlocke(ajeno)
    propio["companero"] = {"nombre": str(nombre)[:40], "capturas": ajeno["capturas"]}
    suyas = {c["zona"].strip().lower(): c for c in ajeno["capturas"] if c["zona"].strip()}
    for c in propio["capturas"]:
        suya = suyas.get(c["zona"].strip().lower())
        if not suya:
            continue
        c["pareja"] = c["pareja"] or suya["apodo"] or suya["pokemon"]
        if propio["reglas"]["muere_pareja"] and suya["estado"] == "muerto":
            c["estado"] = "muerto"
    return propio
