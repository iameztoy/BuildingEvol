"""Genera la huella térmica de un municipio de España."""

import argparse
import logging
from pathlib import Path

import requests
from atlas.formato import ORIENTACIONES
from atlas.idiomas import IDIOMAS, mensaje_error, traductor
from atlas.exportacion import FPS, FPS_MIN, FPS_MAX, progreso_terminal
from .paletas import PALETAS_TERMICAS, PREDETERMINADA
from .generar import ESTILO_INICIAL, ESTILOS, generar


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ciudad")
    p.add_argument("--estilo", choices=ESTILOS, default=ESTILO_INICIAL, help="estilo de la visualización climática")
    p.add_argument("--idioma", "--language", choices=IDIOMAS, default="es", help="idioma de la edición / export language (es, en)")
    p.add_argument("--paleta", "--palette", choices=PALETAS_TERMICAS, default=PREDETERMINADA, help="escala de anomalías de temperatura")
    p.add_argument("--orientacion", choices=ORIENTACIONES, default="vertical", help="vertical 9:16 u horizontal 16:9")
    p.add_argument("--fps", type=int, default=FPS, help=f"fotogramas por segundo ({FPS_MIN}–{FPS_MAX}, por defecto {FPS})")
    p.add_argument("--desde", type=int)
    p.add_argument("--hasta", type=int)
    p.add_argument("--segundos", type=int, default=18, choices=range(5, 121), metavar="5–120")
    p.add_argument("--salida", type=Path)
    a = p.parse_args()
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    try:
        salida = generar(a.ciudad, a.desde, a.hasta, estilo=a.estilo, idioma=a.idioma, segundos=a.segundos,
                         fps=a.fps, orientacion=a.orientacion, paleta=a.paleta, salida=a.salida,
                         al_avanzar=progreso_terminal(a.idioma))
    except (ValueError, RuntimeError, OSError, requests.RequestException) as exc:
        p.exit(1, traductor(a.idioma)("No se pudo generar el calendario.") + " " + mensaje_error(str(exc), a.idioma) + "\n")
    logging.info(traductor(a.idioma)("100 % · Vídeo listo."))
    print(salida)


if __name__ == "__main__":
    main()
