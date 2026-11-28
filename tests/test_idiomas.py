"""Las dos ediciones comparten datos y conservan su idioma en portadas y descargas."""

import json
import unittest
from pathlib import Path
from string import Formatter
from unittest.mock import patch

from atlas.idiomas import INGLES, mensaje_error, validar_idioma
from visualizaciones.clima.lamina import LaminaClima, grados
from visualizaciones.clima.pulso import LaminaPulso
from visualizaciones.edificios.mapa import cifra
from visualizaciones.registro import APLICACIONES

RAIZ = Path(__file__).resolve().parents[1]


class Idiomas(unittest.TestCase):
    def test_catalogo_y_diagnosticos(self):
        def claves(s):
            return sorted(k for _, k, _, _ in Formatter().parse(s) if k is not None)

        for original, ingles in INGLES.items():
            with self.subTest(original=original):
                self.assertEqual(claves(original), claves(ingles))
        for mal in ("fr", "", None, 4, {}):
            with self.assertRaises(ValueError):
                validar_idioma(mal)
        self.assertEqual(
            mensaje_error("El año debe estar entre 1981 y 2026.", "en"),
            "The year must be between 1981 and 2026.",
        )
        self.assertEqual(cifra(13720, "en"), "13,720")
        self.assertEqual(cifra(13720), "13.720")
        self.assertEqual(grados(2.125, idioma="en"), "+2.12 °C")
        self.assertEqual(grados(2.125), "+2,12 °C")

    def test_ejemplos_por_idioma_y_estilo(self):
        for app in APLICACIONES.values():
            ficha = app.ficha()
            for es in [ficha["ejemplo"], *(s["ejemplo"] for s in ficha["estilos"])]:
                en = es["en"]
                self.assertEqual((es["idioma"], en["idioma"]), ("es", "en"))
                for k in ("estilo", "nombre", "desde", "hasta", "hastaMes", "fps"):
                    self.assertEqual(es[k], en[k])
                p = app.ejemplos[en["carpeta"]]
                self.assertTrue(all((p / f).is_file() for f in en["archivos"]))
                datos = json.loads((p / "datos.json").read_text())
                esp = json.loads((app.ejemplos[es["carpeta"]] / "datos.json").read_text())
                campo = "serie" if app.id == "clima" else "encuadre_por_anio"
                self.assertEqual(datos[campo], esp[campo])
        p = RAIZ / "ejemplo/edificios/bilbao-acumulado-en"
        meta = json.loads((p / "datos.json").read_text())
        self.assertIn("Before 1900", meta["leyenda"])
        self.assertIn("Flatter stretches", (p / "publicacion.txt").read_text())

    def test_mes_abierto_y_cierre_anual_en_las_dos_laminas(self):
        meta = json.loads((RAIZ / "ejemplo/clima/sevilla/datos.json").read_text())
        meta["mes_en_curso"] = True
        for clase, mensajes in [
            (
                LaminaClima,
                [
                    "JAN",
                    "DEC",
                    "annual anomaly",
                    "OCT · monthly anomaly",
                    "1981 — OCT 2026 · month in progress",
                ],
            ),
            (LaminaPulso, ["JAN", "DEC", "Selected year", "October 2026 · in progress"]),
        ]:
            with patch(clase.__module__ + ".texto") as escribir:
                lamina = clase("Sevilla", meta, idioma="en")
                lamina.dibujar(2025)
                lamina.dibujar(2026)
            rotulos = {llamada.args[2] for llamada in escribir.call_args_list}
            self.assertTrue(set(mensajes) <= rotulos, set(mensajes) - rotulos)
