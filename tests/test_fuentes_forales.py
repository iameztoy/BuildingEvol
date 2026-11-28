"""Localización bilingüe, selección municipal, fechas y ejes de las fuentes forales."""
import sqlite3
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import shapely
from shapely import box

from atlas.municipios import Lugar
from visualizaciones.edificios import b5m
from visualizaciones.edificios.catalogo import BILBAO, DONOSTIA, Descarga, Municipio, descargar_b5m, seleccionar
from visualizaciones.edificios.edificios import cargar
from visualizaciones.edificios.fuentes import BIZKAIA, GIPUZKOA


class FuentesForales(unittest.TestCase):
    def test_capitales_y_codigos_sin_indice_estatal(self):
        for nombre in ("Donostia", "San Sebastián", "San Sebastian", "Donostia-San Sebastián",
                       "Donostia / San Sebastián", "20069", "San Sebastián, Guipúzcoa"):
            self.assertEqual(seleccionar(nombre, None), DONOSTIA)
        for nombre in ("Bilbao", "Bilbo", "48020", "BILBAO, Vizcaya"):
            self.assertEqual(seleccionar(nombre, None), BILBAO)

    @patch("visualizaciones.edificios.catalogo.localizar")
    def test_pueblo_con_provincia(self, localizar):
        localizar.return_value = Lugar("Getaria", "Gipuzkoa", "20039", 43.29, -2.21, "")
        m = seleccionar("Getaria, Guipúzcoa", None)
        localizar.assert_called_once_with("Getaria, Gipuzkoa", None)
        self.assertEqual((m.codigo, m.feed), ("20039", GIPUZKOA.catalogo))

    @patch("visualizaciones.edificios.catalogo.localizar")
    def test_dgc_no_oculta_ambiguedad(self, localizar):
        r = Mock()
        r.__enter__ = lambda self: self
        r.__exit__ = lambda self, *args: None
        r.content = b"""<feed><entry><title>Oficina</title><link rel="enclosure" href="x"/>
          <div id="scrolltable">10000-PUEBLO<br/>10100-PUEBLO</div></entry></feed>"""
        s = Mock()
        s.get.return_value = r
        with self.assertRaisesRegex(ValueError, "10000.*10100"):
            seleccionar("Pueblo", s)
        localizar.assert_not_called()

    def test_bizkaia_toma_fin_y_proyecta_latitud_longitud(self):
        # Cada punto viene en el orden declarado por EPSG:4258 (latitud, longitud).
        edificio = """<FeatureMember><Building g:id="b1">
          <dateOfConstruction><DateOfEvent><beginning>1900</beginning><end>1978</end></DateOfEvent></dateOfConstruction>
          <g:Polygon srsName="http://www.opengis.net/def/crs/EPSG/0/4258">
            <g:exterior><g:LinearRing><g:posList>43.26 -2.94 43.261 -2.94 43.261 -2.941 43.26 -2.94</g:posList>
            </g:LinearRing></g:exterior></g:Polygon></Building></FeatureMember>"""
        sin_fecha = edificio.replace('id="b1"', 'id="b2"').replace("<end>1978</end>", "<end/>")
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "edificios.zip"
            with zipfile.ZipFile(ruta, "w") as z:
                z.writestr("ES.BFA.BU.gml", '<g:FeatureCollection xmlns:g="http://www.opengis.net/gml/3.2">'
                           + edificio + sin_fecha + "</g:FeatureCollection>")
            inv = cargar(Descarga(BILBAO, "", "2026-01-01", ruta, "abc", "", BIZKAIA))
        self.assertEqual(inv.epsg, 25830)
        self.assertEqual(inv.anios.tolist(), [0, 1978])
        self.assertEqual(inv.control["sin_anio_utilizable"], 1)
        x, y = inv.geometrias[1].centroid.coords[0]
        self.assertLess(abs(x - 504900), 150)
        self.assertLess(abs(y - 4789850), 1200)

    def test_gipuzkoa_separa_municipios_y_cuenta_huellas_no_portales(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "edificios.gpkg"
            con = sqlite3.connect(ruta)
            con.execute("CREATE TABLE GFA_DSET_BU(b5mcode,geom,codmuni,muni_eu,muni_es,date_construction)")
            # Estándar GeoPackage, little endian, con envolvente XY.
            poligono = box(580000, 4790000, 580050, 4790010)
            blob = b"GP\0\x03" + struct.pack("<i4d", 25830, 580000, 580050, 4790000, 4790010) + poligono.wkb
            def fila(ident, fecha):
                return ident, blob, "069", "Donostia", "San Sebastián", fecha
            con.executemany("INSERT INTO GFA_DSET_BU VALUES(?,?,?,?,?,?)", [
                fila("A", "1965-01-02"), fila("A", "1965-01-03"), fila("B", "1999"), fila("B", "1975"),
                fila("C", None), ("D", blob, "083", "Lasarte-Oria", "Lasarte-Oria", "2020"),
            ])
            con.commit()
            con.close()
            d = Descarga(DONOSTIA, "", "2026-01-01", ruta, "abc", "", GIPUZKOA)
            inv = cargar(d)
            self.assertEqual(set(inv.ids), {"A", "B", "C"})
            self.assertEqual(inv.anios.tolist(), [0, 0, 1965])
            self.assertEqual(inv.control["registros"], 5)
            self.assertEqual(inv.control["anios_discrepantes"], 1)
            self.assertEqual(inv.control["sin_anio_utilizable"], 2)
            self.assertTrue(shapely.equals_exact(inv.geometrias[0], poligono, 0))
            otro = Municipio("20902", "Lasarte-Oria", "Gipuzkoa", GIPUZKOA.catalogo)
            otro_inv = cargar(Descarga(otro, "", d.edicion, ruta, d.sha256, "", GIPUZKOA))
            self.assertEqual(otro_inv.ids.tolist(), ["D"])
            self.assertEqual(otro_inv.anios.tolist(), [2020])

    @patch("visualizaciones.edificios.b5m.edicion", return_value="2026-11-23T05:12:41Z")
    def test_revalida_archivo_provincial_por_http(self, edicion):
        cuerpo = b"contenido de prueba"
        respuesta = MagicMock()
        respuesta.__enter__.return_value = respuesta
        respuesta.headers = {"Last-Modified": "Mon, 23 Nov 2026 05:12:41 GMT"}
        respuesta.status_code = 200
        respuesta.iter_content.return_value = [cuerpo]
        cliente = Mock()
        cliente.get.return_value = respuesta
        with tempfile.TemporaryDirectory() as tmp:
            ruta, fecha = descargar_b5m(cliente, Path(tmp))
            self.assertEqual(ruta.read_bytes(), cuerpo)
            self.assertEqual(fecha, edicion.return_value)
            respuesta.status_code = 304
            misma_ruta, _ = descargar_b5m(cliente, Path(tmp))
            self.assertEqual(misma_ruta, ruta)
            respuesta.iter_content.assert_called_once()
            self.assertEqual(cliente.get.call_args.kwargs["headers"]["If-Modified-Since"],
                             respuesta.headers["Last-Modified"])

    def test_cabecera_gpkg_invalida(self):
        with self.assertRaisesRegex(ValueError, "Cabecera"):
            b5m.geometria(b"invalida")
