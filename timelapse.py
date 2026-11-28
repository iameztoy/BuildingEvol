"""Genera un timelapse de las huellas actuales de un municipio español."""
import argparse
import logging
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import requests
from atlas.idiomas import IDIOMAS, mensaje_error, traductor
from atlas.exportacion import FPS, FPS_MIN, FPS_MAX

from visualizaciones.edificios.generar import Opciones, generar


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ciudad", help="municipio o código de cinco cifras (INE en Bizkaia y Gipuzkoa, catastral en la DGC)")
    p.add_argument("--idioma", "--language", choices=IDIOMAS, default="es", help="idioma de la edición / export language (es, en)")
    p.add_argument("--fps", type=int, default=FPS, help=f"fotogramas por segundo ({FPS_MIN}–{FPS_MAX}, por defecto {FPS})")
    p.add_argument("--3d", dest="tres_d", action="store_true", help="genera el vídeo en perspectiva y el visor 3D")
    p.add_argument("--zoom-camara", choices=("acercar", "alejar", "fijo"))
    p.add_argument("--barrido", choices=("oeste-este", "este-oeste", "fijo"))
    p.add_argument("--acumulativo", action="store_true", help="añade al gráfico de barras la curva de edificios acumulados")
    p.add_argument("--desde", type=int, help="año inicial, incluidos los edificios anteriores")
    p.add_argument("--hasta", type=int, help="año final inclusivo")
    p.add_argument("--segundos", type=int, default=18, help="duración del MP4 (5 a 120, por defecto 18)")
    p.add_argument("--centro", type=float, nargs=2, metavar=("LON", "LAT"), help="centro del detalle en WGS84")
    p.add_argument("--ancho-km", type=float, help="anchura del detalle en kilómetros")
    p.add_argument("--salida", type=Path, help="carpeta de exportación (por defecto salidas/municipio-código)")
    p.add_argument("--cache", type=Path, default=Path(".atlas-cache"), help="almacén local de descargas")
    args = p.parse_args()
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    try:
        op = Opciones(args.ciudad, args.desde, args.hasta, args.segundos,
                      tuple(args.centro) if args.centro else None, args.ancho_km, fps=args.fps, acumulativo=args.acumulativo, idioma=args.idioma)
        if args.tres_d:
            from visualizaciones.edificios3d.camara import Camara
            from visualizaciones.edificios3d.generar import generar as generar_3d
            salida = generar_3d(op, Camara(args.zoom_camara or "acercar", args.barrido or "oeste-este"), args.salida, args.cache)
        else:
            if args.zoom_camara or args.barrido:
                p.error("--zoom-camara y --barrido requieren --3d")
            salida = generar(op, args.salida, args.cache)
    except (ValueError, OSError, RuntimeError, requests.RequestException, sqlite3.Error, ET.ParseError, zipfile.BadZipFile) as exc:
        p.exit(1, traductor(args.idioma)("No se pudo generar el timelapse.") + " " + mensaje_error(str(exc), args.idioma) + "\n")
    print(salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
