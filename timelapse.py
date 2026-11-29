"""Genera un timelapse de las huellas actuales de un municipio español o de Nueva York."""
import argparse
import logging
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import requests
from atlas.paletas import PALETAS, PREDETERMINADA
from atlas.formato import ORIENTACIONES
from atlas.idiomas import IDIOMAS, mensaje_error, traductor
from atlas.exportacion import FPS, FPS_MIN, FPS_MAX, progreso_terminal

from visualizaciones.edificios.cartografia import BASE_INICIAL, BASES
from visualizaciones.edificios.generar import Opciones, generar
from visualizaciones.edificios.mapa import AMBITOS
from visualizaciones.edificios.superpuesto import DISENOS, DISENO_INICIAL
from visualizaciones.edificios3d.visor import Atmosfera, TONO_INICIAL, TONOS_TERRENO


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ciudad", help="municipio español, código de cinco cifras, New York City o uno de sus cinco distritos")
    p.add_argument("--idioma", "--language", choices=IDIOMAS, default="es", help="idioma de la edición / export language (es, en)")
    p.add_argument("--mapa-base", "--basemap", choices=BASES, default=BASE_INICIAL, help="mapa base de tierra y agua")
    p.add_argument("--paleta", "--palette", choices=PALETAS, default=PREDETERMINADA, help="paleta de colores")
    p.add_argument("--orientacion", choices=ORIENTACIONES, default="vertical", help="vertical 9:16 u horizontal 16:9")
    p.add_argument("--diseno", "--layout", choices=DISENOS, help="diseño 2D de los gráficos (por defecto: superpuesto)")
    p.add_argument("--fps", type=int, default=FPS, help=f"fotogramas por segundo ({FPS_MIN}–{FPS_MAX}, por defecto {FPS})")
    p.add_argument("--3d", dest="tres_d", action="store_true", help="genera el vídeo en perspectiva y el visor 3D")
    p.add_argument("--terreno", "--terrain", action="store_true", help="incorpora relieve mundial a la escena 3D")
    p.add_argument("--luz-rasante", "--low-sun", action="store_true", help="ilumina la escena 3D con luz lateral de tarde")
    p.add_argument("--bruma", "--haze", action="store_true", help="aplica bruma suave en los planos 3D lejanos")
    p.add_argument("--reflejo-agua", "--water-glint", action="store_true", help="añade un reflejo a las superficies de agua en 3D")
    p.add_argument("--tono-terreno", "--terrain-tone", choices=TONOS_TERRENO,
                   help="activa el relieve 3D en grafito oscuro o mineral claro")
    p.add_argument("--cierre-cenital", "--cierre-general", "--overhead-ending", action="store_true",
                   help="añade cuatro segundos de alejamiento hasta la vista general del área")
    p.add_argument("--inicio-plano", nargs=3, type=float, metavar=("X", "Y", "AUMENTO"),
                   help="centro relativo en 2D (0–1 desde arriba a la izquierda) y aumento de 1 a 3")
    p.add_argument("--cierre-municipal", "--municipality-ending", action="store_true",
                   help="incluye el primer alejamiento, una pausa de 0,5 s y un segundo alejamiento al municipio completo")
    p.add_argument("--encuadre-final", "--final-framing", nargs=2, type=float, metavar=("X", "Y"),
                   help="posición relativa del centro de referencia en el último fotograma 3D, desde arriba a la izquierda")
    p.add_argument("--zoom-final", "--final-zoom", type=float,
                   help="escala del cierre 3D respecto al automático (0.25 a 32); admite encuadre libre en ambos ejes")
    p.add_argument("--zoom-camara", choices=("acercar", "alejar", "fijo"))
    p.add_argument("--barrido", choices=("oeste-este", "este-oeste", "fijo"))
    p.add_argument("--trayectoria", choices=("recorrido", "orbita-derecha", "orbita-izquierda", "fija"))
    p.add_argument("--inicio-camara", nargs=5, type=float, metavar=("ESTE", "NORTE", "AZIMUT", "ELEVACION", "AUMENTO"),
                   help="punto de mira relativo al centro en fracciones del ancho, ángulos en grados y factor de zoom")
    p.add_argument("--acumulativo", action="store_true", help="añade al gráfico de barras la curva de edificios acumulados")
    p.add_argument("--ambito", "--stats-scope", choices=AMBITOS, default="municipio",
                   help="ámbito del contador y los gráficos en 2D y 3D")
    p.add_argument("--desde", type=int, help="año inicial, incluidos los edificios anteriores")
    p.add_argument("--hasta", type=int, help="año final inclusivo")
    p.add_argument("--segundos", type=int, default=18, help="duración base del MP4 (5 a 120, por defecto 18)")
    p.add_argument("--centro", type=float, nargs=2, metavar=("LON", "LAT"), help="centro del detalle en WGS84")
    p.add_argument("--ancho-km", type=float, help="anchura del detalle en kilómetros")
    p.add_argument("--salida", type=Path, help="carpeta de exportación (por defecto salidas/municipio-código)")
    p.add_argument("--cache", type=Path, default=Path(".atlas-cache"), help="almacén local de descargas")
    args = p.parse_args()
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    try:
        atmosfera = Atmosfera(args.luz_rasante, args.bruma, args.reflejo_agua)
        if atmosfera != Atmosfera() and not args.tres_d:
            p.error("La atmósfera está disponible en Edificios 3D.")
        op = Opciones(args.ciudad, args.desde, args.hasta, args.segundos,
                      tuple(args.centro) if args.centro else None, args.ancho_km, fps=args.fps, acumulativo=args.acumulativo, idioma=args.idioma, orientacion=args.orientacion, paleta=args.paleta, mapa_base=args.mapa_base, ambito=args.ambito)
        if args.tres_d:
            from atlas.camara import EncuadreFinal
            if args.diseno:
                p.error("--diseno / --layout se utiliza en 2D")
            if args.inicio_plano:
                p.error("--inicio-plano se utiliza en 2D")
            from visualizaciones.edificios3d.camara import Camara, Posicion
            from visualizaciones.edificios3d.generar import generar as generar_3d
            final = None
            if args.encuadre_final or args.zoom_final is not None:
                x, y = args.encuadre_final or (.5, .5)
                aumento = args.zoom_final
                if aumento is None and not (.25 <= x <= .75 and .25 <= y <= .75):
                    aumento = 1
                final = EncuadreFinal(x, y, aumento)
            camara = Camara(args.zoom_camara or "acercar", args.barrido or "oeste-este",
                            args.trayectoria or "recorrido", Posicion(*args.inicio_camara) if args.inicio_camara else None,
                            cierre_cenital=args.cierre_cenital or args.cierre_municipal, cierre_municipal=args.cierre_municipal,
                            encuadre_final=final)
            salida = generar_3d(op, camara, args.salida, args.cache, al_avanzar=progreso_terminal(args.idioma),
                                con_terreno=args.terreno or args.tono_terreno is not None, tono_terreno=args.tono_terreno or TONO_INICIAL,
                                atmosfera=atmosfera)
        else:
            if args.encuadre_final or args.zoom_final is not None:
                p.error("--encuadre-final / --zoom-final requiere --3d")
            if args.terreno or args.tono_terreno is not None:
                p.error("--terreno / --terrain requiere --3d")
            from atlas.camara import CamaraPlana, InicioPlano
            if args.inicio_camara:
                p.error("Usa --inicio-plano para la vista inicial en 2D")
            movimiento = args.trayectoria or ("recorrido" if args.zoom_camara or args.barrido else "fija")
            camara = CamaraPlana(args.zoom_camara or "acercar", args.barrido or "oeste-este", movimiento,
                                 InicioPlano(*args.inicio_plano) if args.inicio_plano else None,
                                 args.cierre_cenital or args.cierre_municipal, args.cierre_municipal)
            salida = generar(op, args.salida, args.cache, camara=camara, diseno=args.diseno or DISENO_INICIAL,
                             al_avanzar=progreso_terminal(args.idioma))
    except (ValueError, OSError, RuntimeError, requests.RequestException, sqlite3.Error, ET.ParseError, zipfile.BadZipFile) as exc:
        p.exit(1, traductor(args.idioma)("No se pudo generar el timelapse.") + " " + mensaje_error(str(exc), args.idioma) + "\n")
    logging.info(traductor(args.idioma)("100 % · Vídeo listo."))
    print(salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
