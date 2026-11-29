import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from shapely import box

from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.generar import Opciones, generar, validar
from visualizaciones.edificios.mapa import (
    ACENTO, MAP_H, W, Lamina, anio_parcial, encuadrar, limites_acumulados, serie_acumulada,
)


class Acumulativo(unittest.TestCase):
    def setUp(self):
        self.anios = np.array([0, 1980, 2001, 2001, 2002, 2003, 2006])
        # El edificio de 2002 queda fuera de la zona céntrica.
        geom = [box(501200, 4780000, 501220, 4780020) if a == 2002
                else box(500000, 4780000, 500020, 4780020) for a in self.anios]
        self.inv = Inventario(np.arange(len(geom)), self.anios, np.array(geom), 25830, {})
        self.vista = encuadrar(self.inv, None, None)

    def test_total_anterior_anios_vacios_y_limite_del_periodo(self):
        self.assertEqual(serie_acumulada(self.vista.anios, 2000, 2005), [1, 3, 4, 5, 5, 5])
        self.assertEqual(serie_acumulada(self.vista.anios, 1979, 1980), [0, 1])
        self.assertEqual(serie_acumulada(self.vista.anios, 2001, 2001), [3])
        for n in (0, 1, 100):
            inferior, superior = limites_acumulados(n, n)
            self.assertTrue(0 <= inferior <= n <= superior and superior > inferior)
        self.assertTrue(anio_parcial(2026, "2026-11-01T00:00:00Z"))
        self.assertFalse(anio_parcial(2026, "2026-12-31"))
        self.assertFalse(anio_parcial(2025, "2026-11-01"))

    def test_linea_sin_adelantar_anios_y_marcador_en_portada(self):
        totales = serie_acumulada(self.vista.anios, 2000, 2005)
        grafico = Lamina(self.vista, "Prueba", "2026-11-01", 2000, 2005, acumulados=totales)
        mapa = Image.new("RGB", (W, MAP_H))
        inicio = grafico.componer(mapa, 2000)
        portada = grafico.componer(mapa, 2005, portada=True)
        # La curva utiliza el mismo eje horizontal en el primer y el último fotograma.
        tono = tuple(bytes.fromhex(ACENTO[1:]))
        def columnas(im):
            pixeles = np.asarray(im)[1529:1641, 298:1014]
            return np.where((pixeles == tono).all(axis=2).any(axis=0))[0]
        inicial, final = columnas(inicio), columnas(portada)
        self.assertGreater(len(inicial), 0)
        self.assertGreater(max(final), max(inicial) + 400)
        sola = Lamina(self.vista, "Prueba", "2001-11-01", 2001, 2001, acumulados=[3])
        self.assertGreater(len(columnas(sola.componer(mapa, 2001))), 0)

    def test_exportacion_del_recorte_y_opcion_desactivada(self):
        from pyproj import Transformer
        centro = Transformer.from_crs(25830, 4326, always_xy=True).transform(500010, 4780010)
        fuente = Descarga(Municipio("12345", "Prueba", "Oficina", ""), "fuente", "2026-11-01",
                          Path("muestra.zip"), "abc", "2026-11-02")
        with tempfile.TemporaryDirectory() as tmp, patch("visualizaciones.edificios.generar.exportar_video"):
            for activo, opciones in ((True, {}), (True, {"ambito": "encuadre"}), (False, {})):
                op = Opciones("Prueba", 2000, 2005, centro=centro, ancho_km=0.2, acumulativo=activo, mapa_base="clasico", **opciones)
                salida = generar(op, directorio_base=Path(tmp), preparado=(fuente, self.inv), progreso=lambda _: None)
                meta = json.loads((salida / "datos.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["encuadre_sin_anio"], 1)
                self.assertNotIn("2002", meta["encuadre_por_anio"])
                self.assertEqual(meta["ambito_recuento"], "municipio_completo" if op.ambito == "municipio" else "seleccion")
                self.assertEqual(meta["opciones"]["acumulativo"], activo)
                if activo:
                    totales = meta["acumulado_por_anio"]
                    anterior = meta["recuento_anterior_al_periodo"]
                    self.assertEqual(anterior, 1)
                    for anio, total in totales.items():
                        self.assertEqual(total - anterior, meta["recuento_por_anio"].get(anio, 0))
                        anterior = total
                    esperado = [1, 3, 4, 5, 5, 5] if op.ambito == "municipio" else [1, 3, 3, 4, 4, 4]
                    self.assertEqual(list(totales.values()), esperado)
                    self.assertEqual(anterior, meta["recuento_al_final"])
                else:
                    self.assertNotIn("acumulado_por_anio", meta)

    def test_casilla_booleana(self):
        self.assertFalse(Opciones("Bilbao").acumulativo)
        with self.assertRaisesRegex(ValueError, "verdadera o falsa"):
            validar(Opciones("Bilbao", acumulativo="false"))
