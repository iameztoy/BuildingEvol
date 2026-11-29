"""Fuente de Nueva York, espacio en disco y conservación de la cronología por bloques."""
import base64
import gzip
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from visualizaciones.edificios import nyc
from visualizaciones.edificios.catalogo import Descarga, prever_archivo, seleccionar
from visualizaciones.edificios.edificios import cargar, indice_local
from visualizaciones.edificios.fuentes import NYC
from visualizaciones.edificios3d.alturas import leer_volumenes
from visualizaciones.edificios3d.bloques import empaquetar


class NuevaYork(unittest.TestCase):
    def test_ambito_y_alias(self):
        for i, ciudad in enumerate(nyc.BARRIOS):
            self.assertEqual(seleccionar(ciudad, None).codigo, f"nyc-{i}")
        for nombre in ("New York", "Nueva York", "NYC"):
            self.assertEqual(nyc.distrito(nombre), 0)
        self.assertEqual(nyc.distrito("The Bronx, NY"), 2)
        self.assertEqual(nyc.distrito("Brooklyn, Nueva York"), 3)
        self.assertIsNone(nyc.distrito("Brooklyn, Michigan"))
        self.assertIsNone(nyc.distrito("Bilbao"))
        self.assertNotIn("BIN", nyc.filtro(0))
        self.assertIn("BIN >= 3000000 AND BIN < 4000000", nyc.filtro(3))

    def test_pagina_incompleta_no_publica_zip(self):
        with TemporaryDirectory() as tmp:
            destino = Path(tmp) / "nyc" / "test.zip"
            with patch.object(nyc, "version", return_value=(destino, "2026-11-29")), patch.object(
                nyc, "respuesta", side_effect=[{"objectIds": [1, 2]}, {"features": [{"properties": {"OBJECTID": 1}}]}]
            ):
                with self.assertRaisesRegex(ValueError, "incompleta"):
                    nyc.descargar(None, Path(tmp), 3)
            self.assertFalse(destino.exists())

    def test_cache_area_altura_y_espacio(self):
        exterior = [[-74,40.690],[-73.999,40.690],[-73.999,40.691],[-74,40.691],[-74,40.690]]
        patio = [[-73.9998,40.6902],[-73.9998,40.6904],[-73.9996,40.6904],[-73.9996,40.6902],[-73.9998,40.6902]]
        geom = {"type": "Polygon", "coordinates": [exterior, patio]}
        rasgos = [{"geometry": geom, "properties": {"DOITT_ID": i, "HEIGHT_ROOF": h, "CONSTRUCTION_YEAR": a}}
                  for i, h, a in ((101, 50, 1900), (102, 0, 2025), (103, None, None))]
        with TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "brooklyn.zip"
            with zipfile.ZipFile(archivo, "w") as z:
                z.writestr("00001.json", json.dumps(rasgos))
            d = Descarga(seleccionar("Brooklyn", None), "", "2026-11-29", archivo, "abc", "", NYC)
            self.assertTrue(prever_archivo("Brooklyn", Path(tmp), d)["discoEstimado"])
            inventario = cargar(d)
            self.assertTrue(inventario.distrito)
            self.assertEqual(inventario.epsg, 32618)
            self.assertEqual(inventario.anios.tolist(), [0, 1900, 2025])
            self.assertEqual(len(inventario.geometrias[0].interiors), 1)
            self.assertTrue(8000 < inventario.geometrias[0].area < 10000)
            alturas = leer_volumenes(d, dict.fromkeys(inventario.ids), inventario.epsg)
            self.assertEqual(alturas.alturas, {"101": 15.24})
            info = prever_archivo("Brooklyn", Path(tmp), d)
            self.assertFalse(info["discoEstimado"])
            self.assertEqual(info["descargaBytes"], 0)
            self.assertEqual(info["discoBytes"], archivo.stat().st_size + indice_local(d).stat().st_size)

    def test_reconstruir_indices_coordenadas_y_epocas(self):
        triangulos = np.array([[[0, 0, 3], [5, 0, 3], [5, 7, 3]],
                               [[0, 0, 3], [5, 7, 3], [0, 7, 3]],
                               [[0, 0, 9], [5, 0, 9], [5, 7, 9]]], dtype=np.float32)
        ficha, comprimido = empaquetar(triangulos, np.array([1899, 1899, 2000]))
        self.assertEqual(ficha["anios"], [1899, 2000])
        self.assertEqual(ficha["indices"], [6, 9])
        self.assertEqual(ficha["puntos"], 7)
        bloque = np.frombuffer(gzip.decompress(base64.b64decode(comprimido)), dtype=np.uint8)
        n = ficha["puntos"]
        delta = bloque[:16*n].reshape(16, n).T.copy().view("<u2")
        vertices = np.cumsum(delta, axis=0, dtype="<u2")
        delta_indices = bloque[16*n:].reshape(2, -1).T.copy().view("<u2").ravel()
        indices = np.cumsum(delta_indices, dtype="<u2")
        xy = vertices.view("<i2")[indices, :2] * ficha["paso"] + ficha["centro"]
        np.testing.assert_allclose(xy, triangulos[:, :, :2].reshape(-1, 2), atol=.051)
        np.testing.assert_allclose(vertices[indices, 2] / 10, triangulos[:, :, 2].ravel())
        self.assertEqual(vertices.view(np.uint8)[indices, 13].tolist(), [0]*6 + [4]*3)
