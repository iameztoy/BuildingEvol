"""Una recarga debe recuperar la misma exportación y reservar el estudio una sola vez."""

import io
import json
import unittest
from collections import OrderedDict
from email.message import Message
from threading import Lock
from time import monotonic
from unittest.mock import Mock, patch

from atlas.exportacion import AvanceVideo
from estudio import Estudio, ejecutar_trabajo


def enviar(clave, visualizacion="clima", **opciones):
    cuerpo = json.dumps(dict(visualizacion=visualizacion, ciudad="Bilbao", **opciones)).encode()
    peticion = Mock()
    peticion.path = "/api/trabajos"
    peticion.server.server_port = 8765
    peticion.headers = Message()
    peticion.headers["Host"] = "localhost:8765"
    peticion.headers["Content-Type"] = "application/json"
    peticion.headers["Content-Length"] = str(len(cuerpo))
    peticion.headers["Idempotency-Key"] = clave
    peticion.rfile = io.BytesIO(cuerpo)
    Estudio.do_POST(peticion)
    return peticion.respuesta_json.call_args.args


class Recarga(unittest.TestCase):
    def test_verificacion_fallida_despues_del_ultimo_fotograma(self):
        trabajo = {"_inicio": monotonic(), "estado": "activo", "fase": "preparacion"}
        app = Mock(id="clima")

        def exportar(*args, al_avanzar, **kwargs):
            al_avanzar(AvanceVideo(6, 10, 2))
            self.assertEqual((trabajo["fase"], trabajo["fotogramas"], trabajo["restanteSegundos"]), ("renderizado", 6, 2))
            al_avanzar(AvanceVideo(10, 10))
            self.assertEqual((trabajo["estado"], trabajo["fase"], trabajo["restanteSegundos"]), ("activo", "finalizacion", None))
            raise RuntimeError("Vídeo incompleto")

        app.ejecutar.side_effect = exportar
        with (patch("estudio.OCUPADO"), patch("estudio.TRABAJOS", {"t": trabajo}), self.assertLogs(level="ERROR")):
            ejecutar_trabajo("t", app, "Sevilla", [None, None], 10)
        self.assertEqual((trabajo["estado"], trabajo["mensaje"]), ("error", "Vídeo incompleto"))
        self.assertNotIn("resultado", trabajo)
        self.assertNotIn("_inicio", trabajo)
        self.assertGreaterEqual(trabajo["transcurridoSegundos"], 0)

    def test_reintento_durante_y_despues_de_la_exportacion(self):
        cerrojo = Lock()
        with (patch("estudio.OCUPADO", cerrojo), patch("estudio.TRABAJOS", OrderedDict()) as trabajos,
              patch("estudio.threading.Thread") as hilo):
            codigo, resultado = enviar("a" * 32, estilo="pulso")
            self.assertEqual(codigo, 202)
            self.assertEqual(enviar("a" * 32, estilo="pulso"), (202, resultado))
            self.assertEqual(enviar("b" * 32, estilo="pulso")[0], 409)
            trabajos[resultado["id"]]["estado"] = "listo"
            cerrojo.release()
            self.assertEqual(enviar("a" * 32, estilo="pulso"), (202, resultado))
            hilo.return_value.start.assert_called_once()
            self.assertFalse(cerrojo.locked())

    def test_paletas_de_clima_y_edificios_se_validan_por_separado(self):
        for app, paleta, codigo in (
            ("clima", "azul-rojo", 202),
            ("clima", "hielo-fuego", 202),
            ("clima", "pastel", 400),
            ("clima", "cyberpunk", 400),
            ("edificios", "hielo-fuego", 400),
            ("edificios3d", "azul-rojo", 400),
            ("edificios3d", "pastel", 202),
        ):
            with (self.subTest(app=app, paleta=paleta), patch("estudio.OCUPADO", Lock()),
                  patch("estudio.TRABAJOS", OrderedDict()), patch("estudio.threading.Thread") as hilo):
                estado, respuesta = enviar("c" * 32, app, paleta=paleta)
                self.assertEqual(estado, codigo, respuesta)
                self.assertEqual(hilo.return_value.start.called, codigo == 202)
