"""El mapa, su referencia y la leyenda de las épocas comparten paleta."""

import base64
from io import BytesIO
import unittest

import numpy as np
from PIL import Image, ImageColor
from shapely import box

from atlas.paletas import PALETAS, obtener_paleta
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.generar import Opciones, validar
from visualizaciones.edificios.mapa import (
    ETIQUETAS,
    Lamina,
    MAP_H,
    MAP_Y,
    Plano,
    W,
    encuadrar,
)
from visualizaciones.edificios.referencia import miniatura


class Paletas(unittest.TestCase):
    def test_leyenda_y_edificios_en_mapa_y_referencia(self):
        anios = np.array([1899, 1900, 1940, 1970, 2000])
        xs = 500000 + np.arange(5) * 100
        geometrias = np.array([box(x, 4700000, x + 60, 4700060) for x in xs])
        vista = encuadrar(
            Inventario(np.arange(5), anios, geometrias, 25830, {}), None, None
        )
        oeste, sur, este, norte = vista.limites
        y = round((norte - 4700030) * MAP_H / (norte - sur))
        for nombre, paleta in PALETAS.items():
            with self.subTest(paleta=nombre):
                plano = Plano(vista, paleta).avanzar(2000)
                lamina = Lamina(vista, "Bilbao", "2025", 1899, 2000, paleta=paleta)
                imagen = lamina.componer(plano, 2000)
                referencia = miniatura(vista, paleta)
                self.assertEqual(
                    referencia["leyenda"], dict(zip(ETIQUETAS, paleta.epocas))
                )
                with Image.open(
                    BytesIO(base64.b64decode(referencia["imagen"].split(",")[1]))
                ) as previa:
                    for i, tono in enumerate(paleta.epocas):
                        x = round((xs[i] + 30 - oeste) * W / (este - oeste))
                        rgb = ImageColor.getrgb(tono)
                        self.assertEqual(previa.getpixel((x, y)), rgb)
                        self.assertEqual(imagen.getpixel((x, MAP_Y + y)), rgb)
                        self.assertEqual(imagen.getpixel((110 + 190 * i, 1722)), rgb)

    def test_ediciones_anteriores_y_opciones_invalidas(self):
        self.assertEqual(Opciones("Bilbao").paleta, "atlas")
        for valor in (None, [], {}, "", "desconocida"):
            with (
                self.subTest(valor=valor),
                self.assertRaisesRegex(ValueError, "paleta"),
            ):
                obtener_paleta(valor)
        with self.assertRaisesRegex(ValueError, "paleta"):
            validar(Opciones("Bilbao", paleta="desconocida"))
