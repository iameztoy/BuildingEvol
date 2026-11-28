import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from shapely import box

from atlas.formato import dimensiones
from atlas.paletas import ATLAS
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.generar import exportar_video
from visualizaciones.edificios.mapa import PAPEL, Plano, encuadrar, serie_acumulada
from visualizaciones.edificios.superpuesto import Superposicion


class GraficosSuperpuestos(unittest.TestCase):
    def setUp(self):
        formas = [box(500000 + dx, 4700000 + dy, 500008 + dx, 4700008 + dy)
                  for dx, dy in [(0, -65), (0, 0), (0, 65), (56, 0), (-56, 0)]]
        self.inv = Inventario(np.arange(5), np.arange(2000, 2005), np.array(formas), 25830, {})
        self.vista = encuadrar(self.inv, None, .1)

    def test_panel_translucido_y_diseno_predeterminado(self):
        for orientacion, idioma, acumulados in (("vertical", "es", [0, 1]), ("horizontal", "en", None)):
            with self.subTest(orientacion=orientacion):
                capa = Superposicion(self.vista, "Bilbao", "2001-08-01", 2000, 2001, DGC,
                                     acumulados, idioma, ATLAS, orientacion)
                x, y = capa.izq, capa.datos_y + capa.px(158)
                pos = x + 6, y
                def muestra(fondo):
                    mapa = Image.new("RGB", dimensiones(orientacion), (fondo,) * 3)
                    return capa.componer(mapa, 2001, metros_pixel=1)
                negro, blanco = muestra(0), muestra(255)
                self.assertTrue(all(0 < b - n < 255 for n, b in zip(negro.getpixel(pos), blanco.getpixel(pos))))
                # El velo continúa a ambos lados de la lectura y no forma una tarjeta.
                self.assertEqual(blanco.getpixel((x-8, y)), blanco.getpixel((x+8, y)))
                tramo = [blanco.getpixel((x-8, fila))[0] for fila in range(capa.datos_y-8, y)]
                self.assertLessEqual(max(abs(np.diff(tramo))), 2)
                self.assertLess(tramo[-1], tramo[0])
                if orientacion == "horizontal":
                    self.assertGreater(blanco.getpixel((blanco.width-20, y))[0], blanco.getpixel(pos)[0])
                with patch("visualizaciones.edificios.generar.secuencia") as video:
                    for opciones in ({}, {"diseno": "clasico"}):
                        exportar_video(Path("."), self.vista, "Bilbao", "2001-08-01", 2000, 2001, 5,
                                       orientacion=orientacion, acumulados=acumulados, idioma=idioma, **opciones)
                        portada = video.call_args.args[1]
                        self.assertEqual(portada.size, dimensiones(orientacion))
                        papel = Image.new("RGB", (1, 1), PAPEL).getpixel((0, 0))
                        self.assertEqual(portada.getpixel((portada.width - 1, 0)) == papel, bool(opciones))

    def test_contexto_se_dibuja_sin_entrar_en_la_serie(self):
        for orientacion in ("vertical", "horizontal"):
            plano = Plano(self.vista, ATLAS, dimensiones(orientacion), censo=self.vista)
            self.assertTrue(np.any(plano.contexto))
            np.testing.assert_array_equal(plano.anios[~plano.contexto], self.vista.anios)
            self.assertEqual(serie_acumulada(self.vista.anios, 2000, 2004), [0, 1, 1, 1, 1])
            # El centro de cámara en metros coincide con el que el usuario señaló.
            a, b, c, d = self.vista.limites
            x0, y0, x1, y1 = plano.limites
            izq, sup, der, inf = plano.ventana_imagen((.1, .2, .7, .8))
            self.assertAlmostEqual(x0 + (izq + der) / 2 * (x1 - x0), a + .4 * (c - a))
            self.assertAlmostEqual(y1 - (sup + inf) / 2 * (y1 - y0), d - .5 * (d - b))
