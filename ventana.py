"""Ventana del launcher con pywebview: WebKitGTK en Linux y WebView2 (Edge) en Windows, la misma interfaz web."""
import json
import threading
import webbrowser
import zipfile
from pathlib import Path

import webview

import fangames as fg

EXTENSIONES_JUEGO = ("*.zip", "*.rar", "*.7z", *(f"*{e}" for exts in fg.roms.EXTENSIONES.values() for e in exts),
                     "*.AppImage")


class Puente:
    """Lo que la página puede pedir (window.pywebview.api.mensaje). Todo llega de la web: se valida aquí.
    Lo demás va con _ para que pywebview no lo exponga a la página."""

    def __init__(self):
        self._ventana = None
        self._en_juego = set()
        self._importando = False

    # ── hacia la página ──
    def _js(self, fn, *args):
        if self._ventana:
            # todo en ASCII (\uXXXX): el backend GTK de pywebview pasa la longitud en caracteres y no en bytes,
            # y con tildes cortaría el script
            self._ventana.run_js(f"{fn}({', '.join(json.dumps(a) for a in args)})")

    def _aviso(self, texto):
        self._js("Fangames.aviso", texto)

    def _refrescar(self):
        self._js("Fangames.cargar", {**fg.biblioteca(), "tema": fg.theme(), "en_juego": sorted(self._en_juego),
                                    "ajustes": fg.ajustes(), "motores": fg.estado_motores(),
                                    "importando": self._importando, "windows": fg.WINDOWS,
                                    "rutas": {"juegos": str(fg.JUEGOS), "catalogo": str(fg.PROPIOS)}})

    # ── diálogos ──
    def _elegir(self, titulo, patrones=None, carpeta=False):
        tipo = webview.FileDialog.FOLDER if carpeta else webview.FileDialog.OPEN
        tipos = (f"{titulo} ({';'.join(patrones)})", "Todos los archivos (*.*)") if patrones else ()
        r = self._ventana.create_file_dialog(tipo, file_types=tipos)
        return r[0] if r else None

    def _guardar_como(self, nombre):
        r = self._ventana.create_file_dialog(webview.FileDialog.SAVE, save_filename=nombre,
                                            file_types=("Seguimiento (*.json)",))
        return (r[0] if isinstance(r, (list, tuple)) else r) if r else None

    # ── trabajos largos en un hilo, con su progreso en la página ──
    def _trabajo(self, funcion):
        self._importando = True
        self._refrescar()

        def correr():
            try:
                resultado = funcion(lambda texto: self._js("Fangames.progreso", {"linea": texto}))
                fin = {"fin": True, "ok": resultado is not False, "id": resultado if isinstance(resultado, str) else None}
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as e:
                fin = {"fin": True, "ok": False, "linea": f"✘ {e}"}
            self._importando = False
            self._refrescar()
            self._js("Fangames.progreso", fin)

        threading.Thread(target=correr, daemon=True).start()

    def _terminado(self, id_juego, codigo):
        self._en_juego.discard(id_juego)
        if fg.ajustes()["minimizar_al_jugar"]:
            self._ventana.restore()
        if codigo not in (0, None):
            self._aviso(f"El juego se cerró con código {codigo}. Tienes el log en la ficha.")
        self._refrescar()

    # ── órdenes ──
    def mensaje(self, msg):
        if not isinstance(msg, dict):
            return
        cmd = msg.get("cmd")
        juegos, _ = fg.leer_catalogo()
        juego = juegos.get(str(msg.get("id", "")))
        try:
            self._orden(cmd, msg, juego)
        except (OSError, ValueError, RuntimeError) as e:
            self._aviso(str(e))

    def _orden(self, cmd, msg, juego):
        if cmd in ("ready", "recargar"):
            self._refrescar()
        elif cmd == "jugar" and juego and juego["id"] not in self._en_juego:
            fg.jugar(juego, self._terminado)
            self._en_juego.add(juego["id"])
            if fg.ajustes()["minimizar_al_jugar"]:
                self._ventana.minimize()
            self._refrescar()
        elif cmd == "carpeta" and juego:
            fg.carpeta_de(juego).mkdir(parents=True, exist_ok=True)
            fg.abrir_fuera(fg.carpeta_de(juego))
        elif cmd == "log" and juego and (fg.LOGS / f"{juego['id']}.log").exists():
            fg.abrir_fuera(fg.LOGS / f"{juego['id']}.log")
        elif cmd == "abrir" and msg.get("que") in ("juegos", "catalogo"):
            destino = fg.JUEGOS if msg["que"] == "juegos" else fg.PROPIOS
            destino.mkdir(parents=True, exist_ok=True)
            fg.abrir_fuera(destino)
        elif cmd == "web" and str(msg.get("url", "")).startswith(("https://", "http://")):
            webbrowser.open(msg["url"])
        elif cmd == "guardar_ajustes" and isinstance(msg.get("ajustes"), dict):
            fg.guardar_ajustes(msg["ajustes"])
            self._aviso("Ajustes guardados.")
            self._refrescar()
        elif cmd == "accesos":
            self._aviso(f"{len(fg.escribir_accesos())} accesos en el menú de aplicaciones.")
        elif cmd == "motores" and not self._importando:
            self._trabajo(lambda avisar: not fg.bajar_motores(avisar))
        elif cmd == "elegir_origen":
            ruta = self._elegir("Juego", None if msg.get("tipo") == "carpeta" else EXTENSIONES_JUEGO,
                               carpeta=msg.get("tipo") == "carpeta")
            if ruta:
                self._js("Fangames.origen", ruta)
        elif cmd == "importar" and not self._importando and msg.get("origen"):
            nombre = str(msg.get("nombre") or "").strip() or None
            self._trabajo(lambda avisar: fg.importar(msg["origen"], nombre, avisar))
        elif cmd == "instalar" and juego and juego.get("parche") and not self._importando:
            def con_parche(avisar):   # busca tu ROM base y, si no la encuentra, te la pide
                rom = fg.buscar_base(juego, avisar) or self._elegir(
                    f"Tu ROM base para {juego['nombre']}",
                    tuple(f"*{e}" for e in fg.roms.EXTENSIONES[juego["motor"]]) + ("*.zip",))
                return fg.instalar_parche(juego, rom, avisar) if rom else False
            self._trabajo(con_parche)
        elif cmd == "instalar" and juego and not self._importando:
            ruta = self._elegir(f"El .zip de {juego['nombre']}", ("*.zip", "*.rar", "*.7z"))
            if ruta:
                self._trabajo(lambda avisar: fg.importar(ruta, avisar=avisar, base=juego))
        elif cmd == "nuzlocke" and juego:
            fg.guardar_nuzlocke(juego["id"], msg.get("datos"))
        elif cmd == "exportar_nuzlocke" and juego:
            ruta = self._guardar_como(f"{juego['id']}-seguimiento.json")
            if ruta:
                Path(ruta).write_text(json.dumps(fg.exportar_nuzlocke(juego), ensure_ascii=False, indent=2),
                                      encoding="utf-8")
                self._aviso("Seguimiento exportado: pásaselo a tu compañero.")
        elif cmd == "importar_companero" and juego:
            ruta = self._elegir("El seguimiento de tu compañero", ("*.json",))
            if ruta:
                datos = fg.importar_companero(juego, ruta)
                self._aviso(f"Unido el seguimiento de {datos['companero']['nombre']}.")
                self._refrescar()
        elif cmd == "randomizar" and juego:
            fg.randomizar(juego)
            self._aviso("Abro el randomizer: carga la ROM, elige opciones y guarda la nueva. Luego añádela en «＋ Añadir».")
        elif cmd == "desafio" and juego and not self._importando:
            tipo = msg.get("tipo")
            self._trabajo(lambda avisar: fg.crear_desafio(juego, tipo, avisar))
        elif cmd == "mods" and juego:
            destino = fg.CARPETAS_MODS.get(juego["motor"], fg.carpeta_de(juego))
            destino.mkdir(parents=True, exist_ok=True)
            fg.abrir_fuera(destino)
        elif cmd == "parchear" and juego and not self._importando:
            parche = self._elegir("Parche", ("*.ips", "*.ups", "*.bps", "*.xdelta", "*.zip"))
            if parche:
                rom = fg.carpeta_de(juego) / juego["ejecutable"]
                self._trabajo(lambda avisar: fg.parchear(parche, rom, f"{juego['nombre']} ({Path(parche).stem})", avisar))


def abrir(vista="biblioteca"):
    puente = Puente()
    puente._ventana = webview.create_window("Fangames", url=f"{(fg.WEB / 'index.html').as_uri()}#{vista}",
                                           js_api=puente, width=1240, height=780, min_size=(900, 600),
                                           background_color=fg.theme()["surface"], text_select=False)
    webview.start(private_mode=False, storage_path=str(fg.DATOS / "web"))
    return 0
