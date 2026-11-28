"""Estudio local de Atlas urbano. Ejecutar con python estudio.py."""

import argparse
import secrets
import webbrowser
from collections import OrderedDict
import json
import logging
import mimetypes
import re
import sqlite3
import threading
import xml.etree.ElementTree as ET
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

import requests

from atlas.exportacion import FPS, FPS_MIN, FPS_MAX, validar_fps
from visualizaciones.edificios.generar import Opciones, generar
from visualizaciones.registro import APLICACIONES, CACHE, RAIZ, SALIDAS, Aplicacion

PUBLICABLES = {"timelapse.mp4", "portada.jpg", "datos.json", "publicacion.txt"}
OCUPADO = threading.Lock()


TRABAJOS = OrderedDict()
ESTADO = threading.Lock()


def ejecutar_trabajo(ident: str, app: Aplicacion, ciudad: str, fechas: list, fps: int) -> None:
    def actualizar(**campos):
        with ESTADO:
            TRABAJOS[ident].update(campos)

    try:
        ruta = app.ejecutar(ciudad, *fechas, lambda mensaje: actualizar(mensaje=mensaje), fps)
        actualizar(estado="listo", resultado=app.edicion(ruta))
    except Exception as exc:
        logging.exception("No se ha podido terminar la edición de %s", app.id)
        actualizar(estado="error", mensaje=str(exc) or "La generación se ha interrumpido.")
    finally:
        OCUPADO.release()


class Estudio(BaseHTTPRequestHandler):
    def respuesta_json(self, codigo: int, objeto: dict) -> None:
        cuerpo = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_POST(self) -> None:
        if self.path not in ("/generar", "/api/trabajos"):
            self.send_error(404)
            return
        puerto = self.server.server_port
        locales = {f"{nombre}:{puerto}" for nombre in ("localhost", "127.0.0.1")}
        if self.headers.get("Host") not in locales or self.headers.get("Origin") not in {
            None,
            *(f"http://{h}" for h in locales),
        }:
            self.send_error(403)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        delegado = False
        if not OCUPADO.acquire(blocking=False):
            self.respuesta_json(409, {"error": "Ya hay una exportación en curso en este estudio."})
            return
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            if not 0 < longitud <= 2048:
                raise ValueError("Solicitud de municipio inválida.")
            valores = json.loads(self.rfile.read(longitud))
            if not isinstance(valores, dict) or not isinstance(valores.get("ciudad"), str):
                raise ValueError("Escribe un municipio.")
            fps = validar_fps(valores.get("fps", FPS))
            ciudad = valores["ciudad"].strip()
            if len(ciudad) > 100:
                raise ValueError("El nombre del municipio es demasiado largo.")
            fechas = [valores.get(k) for k in ("desde", "hasta")]
            if any(v is not None and type(v) is not int for v in fechas):
                raise ValueError("Los años deben ser números enteros.")
            if not ciudad:
                raise ValueError("Escribe un municipio.")
            if self.path == "/api/trabajos":
                app_id = valores.get("visualizacion")
                if not isinstance(app_id, str) or app_id not in APLICACIONES:
                    raise ValueError("Elige una visualización del catálogo.")
                ident = secrets.token_hex(12)
                with ESTADO:
                    if len(TRABAJOS) >= 32:
                        TRABAJOS.popitem(last=False)
                    TRABAJOS[ident] = {
                        "id": ident,
                        "visualizacion": app_id,
                        "ciudad": ciudad,
                        "estado": "activo",
                        "mensaje": "Preparando la consulta…",
                    }
                hilo = threading.Thread(
                    target=ejecutar_trabajo, args=(ident, APLICACIONES[app_id], ciudad, fechas, fps), daemon=True
                )
                hilo.start()
                delegado = True
                self.respuesta_json(202, {"id": ident})
                return
            destino = generar(Opciones(ciudad, *fechas, fps=fps), cache=CACHE, directorio_base=SALIDAS)
            meta = json.loads((destino / "datos.json").read_text(encoding="utf-8"))
            self.respuesta_json(
                200,
                {
                    "carpeta": destino.name,
                    "fps": fps,
                    "nombre": meta["municipio"]["nombre"].title(),
                    "desde": meta["desde"],
                    "hasta": meta["hasta"],
                },
            )
        except ValueError as exc:
            self.respuesta_json(400, {"error": str(exc)})
        except (
            requests.RequestException,
            OSError,
            RuntimeError,
            sqlite3.Error,
            ET.ParseError,
            zipfile.BadZipFile,
        ) as exc:
            logging.exception("Exportación interrumpida")
            self.respuesta_json(502, {"error": f"No se ha podido completar la exportación. {exc}"})
        finally:
            if not delegado:
                OCUPADO.release()

    def do_GET(self) -> None:
        ruta = unquote(urlsplit(self.path).path)
        if ruta == "/api/estudio":
            self.respuesta_json(
                200,
                {
                    "estudio": "atlas-visualizaciones",
                    "fps": {"inicial": FPS, "min": FPS_MIN, "max": FPS_MAX},
                    "aplicaciones": [app.ficha() for app in APLICACIONES.values()],
                },
            )
            return
        if ruta.startswith("/api/trabajos/"):
            with ESTADO:
                trabajo = TRABAJOS.get(ruta.rsplit("/", 1)[1], {}).copy()
            self.respuesta_json(
                200 if trabajo else 404, trabajo or {"error": "Esta tarea ya no está en el estudio."}
            )
            return
        if ruta in ("/", "/estudio.css", "/estudio.js"):
            archivo = RAIZ / "estudio" / ("index.html" if ruta == "/" else ruta[1:])
        elif re.fullmatch(r"/fuentes/[A-Za-z-]+\.ttf", ruta):
            archivo = RAIZ / "assets" / "fonts" / ruta.rsplit("/", 1)[1]
        else:
            partes = ruta.strip("/").split("/")
            if len(partes) == 3 and partes[0] == "ediciones" and partes[-1] in PUBLICABLES:
                _, carpeta, nombre = partes
                raiz, ejemplo = SALIDAS, APLICACIONES["edificios"].ejemplo
            elif len(partes) == 4 and partes[0] == "ediciones" and partes[1] in APLICACIONES:
                _, app_id, carpeta, nombre = partes
                app = APLICACIONES[app_id]
                if nombre not in app.archivos:
                    self.send_error(404)
                    return
                raiz, ejemplo = SALIDAS / app_id, app.ejemplo
            else:
                self.send_error(404)
                return
            if carpeta == "ejemplo":
                archivo = ejemplo / nombre
            elif re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", carpeta):
                archivo = raiz / carpeta / nombre
            else:
                self.send_error(404)
                return
        if not archivo.is_file():
            self.send_error(404)
            return
        tam = archivo.stat().st_size
        inicio, fin = 0, tam - 1
        rango = self.headers.get("Range")
        if rango:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rango)
            if m and m[1]:
                inicio, fin = int(m[1]), min(fin, int(m[2])) if m[2] else fin
            elif m and m[2]:
                inicio = max(0, tam - int(m[2]))
            if not m or not any(m.groups()) or inicio > fin:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{tam}")
                self.end_headers()
                return
        self.send_response(206 if rango else 200)
        self.send_header(
            "Content-Type", mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
        )
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - inicio + 1))
        if rango:
            self.send_header("Content-Range", f"bytes {inicio}-{fin}/{tam}")
        self.end_headers()
        with archivo.open("rb") as f:
            f.seek(inicio)
            restante = fin - inicio + 1
            try:
                while restante:
                    bloque = f.read(min(256 * 1024, restante))
                    if not bloque:
                        break
                    self.wfile.write(bloque)
                    restante -= len(bloque)
            except (BrokenPipeError, ConnectionResetError):
                return


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--abrir", action="store_true", help="abre el estudio en el navegador")
    args = p.parse_args()
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    with ThreadingHTTPServer(("127.0.0.1", args.puerto), Estudio) as servidor:
        print(f"Atlas urbano disponible en http://127.0.0.1:{servidor.server_port}", flush=True)
        if args.abrir:
            webbrowser.open(f"http://127.0.0.1:{servidor.server_port}")
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
