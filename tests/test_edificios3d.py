"""Regresiones del relieve, la cronología y los controles de cámara."""

import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import shapely
from shapely import Polygon, box

from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import BIZKAIA, DGC
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes, leer_volumenes
from visualizaciones.edificios3d.camara import Camara
from visualizaciones.edificios3d.escena import crear


class Edificios3D(unittest.TestCase):
    def test_union_por_identificador_y_plantas_positivas(self):
        with TemporaryDirectory() as tmp:
            for fuente, nombre, tipo, ids in [
                (
                    DGC,
                    "A.ES.SDGC.BU.12345.buildingpart.gml",
                    "BuildingPart",
                    ["A_part3", "A_part1", "A_part2", "B_part1", "C_part1"],
                ),
                (BIZKAIA, "ES.BFA.BU.gml", "Building", ["X", "A", "Y", "B", "C"]),
            ]:
                xml = '<g:FeatureCollection xmlns:g="http://www.opengis.net/gml/3.2">'
                poligono = '<g:Polygon srsName="EPSG:25830"><g:exterior><g:LinearRing><g:posList>0 0 2 0 2 2 0 2 0 0</g:posList></g:LinearRing></g:exterior></g:Polygon>'
                for ident, plantas in zip(ids, ["2", "5", "3", "", "0"]):
                    xml += (
                        f'<g:featureMember><{tipo} g:id="{ident}"><numberOfFloorsAboveGround>'
                        f"{plantas}</numberOfFloorsAboveGround>{poligono}</{tipo}></g:featureMember>"
                    )
                with zipfile.ZipFile(Path(tmp) / "datos.zip", "w") as z:
                    z.writestr(nombre, xml + "</g:FeatureCollection>")
                d = Descarga(
                    Municipio("12345", "Ciudad", "", ""),
                    "",
                    "2026",
                    Path(tmp) / "datos.zip",
                    "",
                    "",
                    fuente,
                )
                with self.subTest(fuente=fuente):
                    vol = leer_volumenes(
                        d, dict.fromkeys(["A", "B", "C"], box(0, 0, 1, 1)), 25830
                    )
                    self.assertEqual(vol.alturas, {"A": 15.0})
                    if fuente == DGC:
                        self.assertEqual(
                            sorted(h for _, h in vol.partes["A"]), [6, 9, 15]
                        )
                        self.assertTrue(all(g.area == 1 for g, _ in vol.partes["A"]))

    def test_patio_altura_desconocida_y_corte_temporal(self):
        pol = Polygon(
            box(0, 0, 30, 30).exterior.coords, [box(5, 5, 10, 10).exterior.coords]
        )
        geoms = np.array(
            [box(-2, -2, -1, -1), pol, box(32, 0, 35, 4), box(12, 35, 18, 40)]
        )
        inv = Inventario(
            np.array(["sin año", "casa", "suelo", "futuro"]),
            np.array([0, 1930, 1990, 2020]),
            geoms,
            25830,
            {},
        )
        vista = encuadrar(inv, None, None)
        escena = crear(vista, Volumenes({"casa": 8, "futuro": 15}), 2000)
        self.assertEqual(escena.anios.max(), 1990)
        techo = escena.vertices[
            (escena.anios == 1930) & (escena.vertices[:, :, 2] == 8).all(axis=1)
        ]
        cubierta = shapely.union_all([Polygon(t[:, :2]) for t in techo])
        self.assertAlmostEqual(cubierta.area, 875.0, places=3)
        self.assertEqual(len(cubierta.interiors), 1)
        self.assertTrue(np.all(escena.vertices[escena.anios == 1990, :, 2] == 0))
        self.assertTrue(np.all(escena.materiales[escena.anios == 1990] == 5))

        self.assertTrue(np.all(np.diff(escena.anios) >= 0))

    def test_camara_valida_antes_de_renderizar(self):
        self.assertEqual(Camara("fijo", "fijo").zoom, "fijo")
        for zoom, barrido in [("bad", "fijo"), ("fijo", []), (None, "este-oeste")]:
            with self.assertRaises(ValueError):
                Camara(zoom, barrido)

    def test_retranqueos_conservan_alturas_de_cada_parte(self):
        base = box(0, 0, 10, 10)
        partes = [(box(0, 0, 7, 10), 6), (box(7, 0, 10, 10), 15)]
        inv = Inventario(np.array(["a"]), np.array([1910]), np.array([base]), 25830, {})
        escena = crear(
            encuadrar(inv, None, None), Volumenes({"a": 15}, {"a": partes}), 2020
        )
        for altura, superficie in [(6, 70), (15, 30)]:
            techo = escena.vertices[(escena.vertices[:, :, 2] == altura).all(axis=1)]
            self.assertAlmostEqual(
                sum(Polygon(t[:, :2]).area for t in techo), superficie
            )

    def test_galeria_bilingue(self):
        from visualizaciones.registro import APLICACIONES

        app = APLICACIONES["edificios3d"]
        muestras = app.ficha()["muestras"]
        self.assertEqual(
            [m["nombre"] for m in muestras], ["Barcelona", "Donostia/San Sebastián"]
        )
        for m in muestras:
            for idioma, edicion in [("es", m), ("en", m["en"])]:
                self.assertEqual(edicion["idioma"], idioma)
                self.assertTrue(
                    all(
                        (app.ejemplos[edicion["carpeta"]] / f).is_file()
                        for f in edicion["archivos"]
                    )
                )
