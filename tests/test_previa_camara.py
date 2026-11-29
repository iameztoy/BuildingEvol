"""La previsión solo consulta metadatos y el editor comunica avances y errores por separado."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from estudio import Estudio
from visualizaciones.edificios.catalogo import DONOSTIA, Municipio, prever_archivo, escribir_descarga
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.generar import Opciones
from atlas.camara import Camara


class PreviaCamara(unittest.TestCase):
    def test_zip_pendiente_o_en_cache_sin_descargar_datos(self):
        lugar = Municipio("28900", "Madrid", "Madrid", "feed")
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            ruta = cache / "28900-2026-08-21.zip"
            with (patch("visualizaciones.edificios.catalogo.seleccionar", return_value=lugar),
                  patch("visualizaciones.edificios.catalogo.archivo_zip", return_value=(DGC, "url", "2026", ruta)),
                  patch("visualizaciones.edificios.catalogo.sesion") as sesion):
                cliente = sesion.return_value.__enter__.return_value
                cabecera = cliente.head.return_value.__enter__.return_value
                cabecera.headers = {"Content-Length": "116809103"}
                self.assertEqual(prever_archivo("Madrid", cache)["descargaBytes"], 116809103)
                cabecera.headers = {}
                self.assertIsNone(prever_archivo("Madrid", cache)["descargaBytes"])
                with zipfile.ZipFile(ruta, "w") as z:
                    z.writestr("municipal.building.gml", "prueba")
                info = prever_archivo("Madrid", cache)
                self.assertEqual((info["descargaBytes"], info["archivoBytes"]), (0, ruta.stat().st_size))
                self.assertEqual(cliente.head.call_count, 2)
                cliente.get.assert_not_called()

    def test_provincial_revalida_cache_por_cabeceras(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            ruta = cache / "gipuzkoa" / "edificios-20261123T051241.gpkg"
            ruta.parent.mkdir()
            ruta.write_bytes(b"b5m")
            with (patch("visualizaciones.edificios.catalogo.seleccionar", return_value=DONOSTIA),
                  patch("visualizaciones.edificios.catalogo.sesion") as sesion):
                cliente = sesion.return_value.__enter__.return_value
                cliente.head.return_value.__enter__.return_value.status_code = 304
                self.assertEqual(prever_archivo("Donostia", cache),
                                 dict(archivoBytes=3, descargaBytes=0, provincial=True, partes=False))
                self.assertIn("If-Modified-Since", cliente.head.call_args.kwargs["headers"])
                cliente.get.assert_not_called()

    def test_bytes_de_descarga_con_y_sin_longitud(self):
        with tempfile.TemporaryDirectory() as tmp:
            for cabecera, total in (({}, None), ({"Content-Length": "6"}, 6)):
                respuesta, avances = Mock(headers=cabecera), []
                respuesta.iter_content.return_value = [b"AB", b"CDEF"]
                ruta = Path(tmp) / "inventario"
                escribir_descarga(respuesta, ruta, lambda *args: avances.append(args))
                self.assertEqual(ruta.read_bytes(), b"ABCDEF")
                self.assertEqual(avances, [("descarga", n, total) for n in (0, 2, 6)])

    def test_flujo_espera_turno_y_entrega_html_utf8_o_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "datos"
            ruta.touch()
            html = "<body data-editor>Ría</body>" * 7000
            def visor(carpeta, *args, editor):
                self.assertTrue(editor)
                (carpeta / "escena.html").write_text(html, encoding="utf-8")

            for fallo in (False, True):
                peticion = Mock(headers={"Accept": "application/x-ndjson"}, wfile=io.BytesIO())
                prep = Mock(visor=visor)
                prep.datos.archivo = ruta
                def preparar(*args, avance, **kwargs):
                    avance("inventario")
                    if fallo:
                        raise ValueError("Sin alturas")
                    avance("malla", 8, 8)
                    return prep

                with (patch("estudio.MAPA_OCUPADO") as turno,
                      patch("estudio.preparar_3d", side_effect=preparar),
                      patch("estudio.logging.exception")):
                    turno.acquire.side_effect = [False, True]
                    Estudio.servir_previa(peticion, Opciones("Madrid"), Camara(), None, False, None, None,
                                          False, (), Path(tmp)/"tiempo.json")
                    turno.release.assert_called_once()
                eventos = list(map(json.loads, peticion.wfile.getvalue().splitlines()))
                self.assertEqual(eventos[0]["fase"], "cola")
                self.assertEqual(eventos[-1]["tipo"], "error" if fallo else "fin")
                if not fallo:
                    bloques = [e for e in eventos if e["tipo"] == "html"]
                    self.assertEqual("".join(e["texto"] for e in bloques), html)
                    self.assertEqual(sum(e["bytes"] for e in bloques), len(html.encode()))
