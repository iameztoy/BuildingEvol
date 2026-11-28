import base64
from io import BytesIO
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from shapely import box

from estudio import REFERENCIAS, zona_solicitada
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.mapa import MAP_H, W, encuadrar
from visualizaciones.edificios.referencia import Referencia, miniatura, vista_zona


class Encuadre(unittest.TestCase):
    def setUp(self):
        # En esta cuadrícula cada píxel de la referencia representa un metro.
        self.limites = (500000, 4780000, 501080, 4780850)
        self.ref = Referencia("Prueba", None, self.limites, 25830)
        self.inv = Inventario(np.array(["s", "a", "b", "c"]), np.array([0, 1890, 1945, 2010]), np.array([
            box(500700, 4780600, 500710, 4780610), box(500700, 4780680, 500720, 4780690),
            box(500810, 4780490, 500840, 4780510), box(500100, 4780050, 500130, 4780090),
        ]), 25830, {})

    def test_ventana_y_recuentos_previos_coinciden_con_exportacion(self):
        zona = self.ref.zona({"x": 0.75, "y": 0.25, "zoom": 4})
        with patch("visualizaciones.edificios.referencia.inventario", return_value=self.inv):
            previa = vista_zona(zona)
        exportacion = encuadrar(self.inv, zona.centro, zona.ancho_km)
        np.testing.assert_allclose(previa.limites, [500675, 4780531.25, 500945, 4780743.75], rtol=0, atol=1e-6)
        self.assertEqual(previa.limites, exportacion.limites)
        self.assertEqual(previa.anios.tolist(), [1890])
        self.assertEqual(previa.sin_fecha, 1)
        png = miniatura(previa)
        self.assertEqual(png["fechados"], len(exportacion.anios))
        archivo = BytesIO(base64.b64decode(png["imagen"].split(",")[1]))
        with Image.open(archivo) as imagen:
            self.assertEqual(imagen.size, (W, MAP_H))

    def test_zona_vacia_es_navegable(self):
        zona = self.ref.zona({"x": 0.2, "y": 0.2, "zoom": 4})
        with patch("visualizaciones.edificios.referencia.inventario", return_value=self.inv):
            self.assertEqual(miniatura(vista_zona(zona))["fechados"], 0)
        with self.assertRaisesRegex(ValueError, "edificios fechados"):
            encuadrar(self.inv, zona.centro, zona.ancho_km)

    def test_extremos_y_coordenadas_invalidas(self):
        for valores in [(0.5, 0.5, 0), (0.5, 0.5, 22), (-0.1, 0.5, 2),
                        (0.7, 0.5, 1), (True, 0.5, 2), (0.5, 0.5, float("nan"))]:
            with self.subTest(valores=valores), self.assertRaises(ValueError):
                self.ref.zona(dict(zip(("x", "y", "zoom"), valores)))
        self.assertAlmostEqual(self.ref.zona({"x": 0.5, "y": 0.5, "zoom": 21.6}).ancho_km, 0.05)

    def test_referencia_ligada_al_municipio(self):
        with patch.dict(REFERENCIAS, {"abc": self.ref}, clear=True):
            seleccion = {"referencia": "abc", "x": 0.5, "y": 0.5, "zoom": 2}
            self.assertAlmostEqual(zona_solicitada("Prueba", seleccion).ancho_km, 0.54)
            with self.assertRaisesRegex(ValueError, "referencia"):
                zona_solicitada("Otra ciudad", seleccion)
            with self.assertRaisesRegex(ValueError, "referencia"):
                zona_solicitada("Prueba", {**seleccion, "referencia": "caducada"})
