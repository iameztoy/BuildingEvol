"""Comprueba el color de cada época tras el sombreado WebGL y la compresión H.264."""

import unittest
from bisect import bisect_right
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter
from shapely import box

from atlas.paletas import PALETAS
from atlas.exportacion import secuencia
from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.mapa import LIMITES, encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.lamina import capturar, chrome_local
from visualizaciones.edificios3d.visor import guardar_visor


class ColorDelVideo(unittest.TestCase):
    @unittest.skipUnless(
        chrome_local(), "La prueba WebGL necesita Chrome o Chromium local"
    )
    def test_el_encuadre_de_barrio_no_dibuja_un_marco_sobre_el_suelo(self):
        inventario = Inventario(
            np.array(["casa"]),
            np.array([2000]),
            np.array([box(500000, 4700000, 500015, 4700015)]),
            25830,
            {},
        )
        vista = encuadrar(inventario, None, 0.1)
        escena = crear(vista, Volumenes({"casa": 12}), 2000)
        datos = Descarga(
            Municipio("12345", "Barrio", "", ""), "", "2025", Path("."), "", "", DGC
        )
        camara = Camara(trayectoria="fija", inicio=Posicion(0, 0, 25, 45, 0.45))
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            guardar_visor(
                carpeta,
                escena,
                vista,
                "Barrio",
                datos,
                1999,
                2000,
                "es",
                str,
                "",
                camara,
            )
            visor = carpeta / "escena.html"
            visor.write_text(
                visor.read_text(encoding="utf-8").replace(
                    "</head>",
                    "<style>main{visibility:hidden}#mapa{visibility:visible}</style></head>",
                ),
                encoding="utf-8",
            )
            with capturar(visor, str, (640, 480)) as dibujar:
                # El encuadre completo cabe en la cámara. Antes de 2000 sólo se ve el suelo oscuro.
                inicio = np.asarray(dibujar(0))
                final = np.asarray(dibujar(1))
        self.assertFalse(
            np.any(inicio.min(axis=2) > 140), "Aparece un trazo claro en el suelo vacío"
        )
        self.assertGreater(np.count_nonzero(final.max(axis=2) > 140), 100)

    @unittest.skipUnless(
        chrome_local(), "La prueba WebGL necesita Chrome o Chromium local"
    )
    def test_huellas_cubiertas_y_fachadas_de_las_cinco_epocas(self):
        for nombre, paleta in PALETAS.items():
            with self.subTest(paleta=nombre):
                self.comprobar_colores(paleta)

    def comprobar_colores(self, paleta):
        # En cada época aparece primero una huella plana y luego un volumen aislado.
        anios = [1898, 1899, 1900, 1901, 1940, 1941, 1970, 1971, 2000, 2001]
        ids = np.array([str(a) for a in anios])
        huellas = []
        for i in range(len(ids)):
            x, y = 500000 + i // 2 * 20, 4700000 + i % 2 * 24
            huellas.append(box(x, y, x + 11, y + 10))
        vista = encuadrar(
            Inventario(ids, np.array(anios), np.array(huellas), 25830, {}), None, None
        )
        escena = crear(vista, Volumenes(dict.fromkeys(ids[1::2], 9)), anios[-1])
        datos = Descarga(
            Municipio("12345", "Prueba", "", ""), "", "2025", Path("."), "", "", DGC
        )
        camara = Camara(trayectoria="fija", inicio=Posicion(0, 0, 0, 45, 1))
        primero, ultimo = anios[0] - 1, anios[-1]
        anos_video = [primero, *anios]
        tam = (640, 480)
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            guardar_visor(
                carpeta,
                escena,
                vista,
                "Prueba",
                datos,
                primero,
                ultimo,
                "es",
                str,
                "",
                camara,
                paleta=paleta,
            )
            visor = carpeta / "escena.html"
            # Sólo ocultamos las anotaciones para aislar cada superficie por diferencia temporal.
            visor.write_text(
                visor.read_text().replace(
                    "</head>",
                    "<style>main{visibility:hidden}#mapa{visibility:visible}</style></head>",
                )
            )
            with (
                capturar(visor, str, tam) as dibujar,
                patch("atlas.exportacion.TAM", tam),
            ):

                def cuadro(i):
                    return dibujar((anos_video[i] - primero) / (ultimo - primero))

                # A 2 fps y 8 s hay exactamente 11 posiciones entre la pausa y el cierre.
                secuencia(carpeta, cuadro(10), cuadro, 0, 10, 8, 2, intro_portada=False)
            video = imageio_ffmpeg.read_frames(str(carpeta / "timelapse.mp4"))
            try:
                self.assertEqual(next(video)["size"], tam)
                next(video)
                next(video)

                def fotograma():
                    return np.frombuffer(next(video), dtype=np.uint8).reshape(
                        tam[1], tam[0], 3
                    )

                anterior = fotograma()
                for i, anio in enumerate(anios):
                    actual = fotograma()
                    cambio = actual.max(axis=2).astype(int) - anterior.max(axis=2) > 30
                    mascara = (
                        np.asarray(
                            Image.fromarray(cambio)
                            .convert("L")
                            .filter(ImageFilter.MinFilter(5))
                        )
                        > 0
                    )
                    hsv = np.asarray(Image.fromarray(actual).convert("HSV"))[mascara]
                    muestra = paleta.epocas[bisect_right(LIMITES, anio)]
                    tono = (
                        Image.new("RGB", (1, 1), muestra)
                        .convert("HSV")
                        .getpixel((0, 0))[0]
                    )
                    with self.subTest(
                        anio=anio, superficie="volumen" if i % 2 else "huella"
                    ):
                        self.assertGreater(len(hsv), 100)
                        distancia = np.abs(
                            (hsv[:, 0].astype(int) - tono + 128) % 256 - 128
                        )
                        # El 95 % del interior debe mantener el tono (±11°) y una saturación visible.
                        self.assertGreater(
                            np.mean((distancia <= 8) & (hsv[:, 1] >= 65)), 0.95
                        )
                    anterior = actual
            finally:
                video.close()
