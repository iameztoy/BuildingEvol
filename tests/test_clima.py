import calendar
import hashlib
import json
import math
import unittest
from datetime import date
from pathlib import Path
from statistics import fmean
from unittest.mock import patch

import requests
from PIL import Image, ImageColor, ImageDraw
from visualizaciones.clima.paletas import PALETAS_TERMICAS
from visualizaciones.clima.datos import Fuente, analizar, obtener
from visualizaciones.clima.lamina import CX, CY, FONDO, LaminaClima, color
from visualizaciones.clima.generar import validar_estilo
from visualizaciones.clima.pulso import CALIDO, FRIO, PAPEL, LaminaPulso, banda
from visualizaciones.registro import APLICACIONES

RAIZ = Path(__file__).resolve().parents[1]
FIN_2025 = date(2025, 12, 31)


def fuente_estacional():
    # Un ciclo estacional estable; en febrero de 2024 se añaden cuatro grados.
    valores = {f"{a}{m:02}": float(m) for a in range(1991, 2026) for m in range(1, 13)}
    valores["202402"] = 6.0
    valores["202413"] = 999  # El agregado anual de POWER queda fuera del cálculo.
    return {
        "properties": {"parameter": {"T2M": valores}},
        "parameters": {"T2M": {"units": "C"}},
        "header": {"sources": ["MERRA2"], "fill_value": -999},
    }


class Climatologia(unittest.TestCase):
    def test_mismo_mes_y_bisiesto(self):
        a = analizar(fuente_estacional(), 2024, 2024, FIN_2025)
        fila = a["serie"][0]
        self.assertEqual(fila["anomalias_c"], [0, 4] + [0] * 10)
        dias = [calendar.monthrange(2024, m)[1] for m in range(1, 13)]
        self.assertAlmostEqual(
            fila["media_anual_c"], (sum(d * m for m, d in enumerate(dias, 1)) + 29 * 4) / 366
        )
        self.assertEqual(len(a["serie"]), 1)

    def test_referencias_incompletas_o_unidades_inesperadas(self):
        d = fuente_estacional()
        for perdido in (None, -999, math.nan):
            d["properties"]["parameter"]["T2M"]["199302"] = perdido
            with self.assertRaisesRegex(ValueError, "360 meses"):
                analizar(d, 2020, 2025, FIN_2025)
        d = fuente_estacional()
        d["parameters"]["T2M"]["units"] = "K"
        with self.assertRaisesRegex(ValueError, "MERRA-2 en °C"):
            analizar(d, 2020, 2025, FIN_2025)

    def test_anio_incompleto(self):
        d = fuente_estacional()
        d["properties"]["parameter"]["T2M"]["202512"] = -999
        for hasta in (None, 2025):
            edicion = analizar(d, 2020, hasta, FIN_2025)
            self.assertEqual((edicion["hasta"], edicion["hasta_mes"]), (2025, 11))
            fila = edicion["serie"][-1]
            self.assertEqual(fila["temperaturas_c"], list(range(1, 12)))
            self.assertEqual(fila["anomalias_c"], [0] * 11)
            self.assertIsNone(fila["media_anual_c"])
            self.assertIsNone(fila["anomalia_anual_c"])
        del d["properties"]["parameter"]["T2M"]["202509"]
        with self.assertRaisesRegex(ValueError, "09/2025"):
            analizar(d, 2025, None, FIN_2025)
        del d["properties"]["parameter"]["T2M"]["202206"]
        with self.assertRaisesRegex(ValueError, "06/2022"):
            analizar(d, 2020, 2024, FIN_2025)

    def test_cierre_del_mes_y_cambio_de_anio(self):
        d = fuente_estacional()
        for dia, en_curso in [(28, True), (30, False)]:
            a = analizar(d, 2025, None, date(2025, 11, dia))
            self.assertEqual((a["hasta_mes"], a["mes_en_curso"]), (11, en_curso))
        a = analizar(d, 2025, None, date(2025, 12, 15))
        self.assertTrue(a["mes_en_curso"])
        self.assertIsNone(a["serie"][-1]["media_anual_c"])
        LaminaClima("Sevilla", a).dibujar(2025)
        for fecha in (date(2026, 1, 1), date(2026, 3, 15)):
            a = analizar(d, 2025, 2026, fecha)
            self.assertEqual((a["hasta"], a["hasta_mes"]), (2025, 12))
            with self.assertRaisesRegex(ValueError, "12/2025"):
                analizar(d, 2026, 2026, fecha)

    def test_anillo_parcial_solo_colorea_meses_disponibles(self):
        d = fuente_estacional()
        d["properties"]["parameter"]["T2M"]["202511"] = -999
        a = analizar(d, 2025, None, date(2025, 11, 28))
        self.assertEqual((a["hasta_mes"], a["mes_en_curso"]), (10, False))
        lamina = LaminaClima("Sevilla", a)
        octubre, enero = lamina.dibujar(2025), lamina.dibujar(2025, 1)
        self.assertEqual(octubre.getpixel((CX - 275, CY)), color(0))  # Octubre a la izquierda
        self.assertEqual(enero.getpixel((CX - 275, CY)), ImageColor.getrgb(FONDO))
        self.assertEqual(octubre.getpixel((CX - 238, CY - 138)), ImageColor.getrgb(FONDO))  # Noviembre

    def test_consulta_actual_rechazada_al_estrenar_anio(self):
        respuesta = requests.Response()
        respuesta.status_code = 422
        fuente = Fuente(json.dumps(fuente_estacional()).encode(), "url", "2026-01-03")
        with (patch("visualizaciones.clima.datos.date") as reloj,
              patch("visualizaciones.clima.datos.localizar"),
              patch("visualizaciones.clima.datos.descargar", side_effect=[
                  requests.HTTPError(response=respuesta), fuente]) as descargar):
            reloj.today.return_value = date(2026, 1, 3)
            _, _, a = obtener("Bilbao", Path("."), 2025, 2026, lambda _: None)
        self.assertEqual([llamada.args[-1] for llamada in descargar.call_args_list], [2026, 2025])
        self.assertEqual((a["hasta"], a["hasta_mes"], a["mes_en_curso"]), (2025, 12, False))

    def test_escala_cromatica_fija(self):
        original = ("#407CB3", "#65ACC5", "#A4D0D1", "#EFE7CF", "#F4BB86", "#EA876A", "#D65749")
        self.assertEqual([color(i) for i in range(-3, 4)], list(map(ImageColor.getrgb, original)))
        for clave, paleta in PALETAS_TERMICAS.items():
            with self.subTest(paleta=clave):
                self.assertEqual(color(-10, paleta), color(-3, paleta))
                self.assertEqual(color(9, paleta), color(3, paleta))
                for magnitud in (1, 2, 3):
                    rojo, _, azul = color(-magnitud, paleta)
                    self.assertGreater(azul, rojo)
                    rojo, _, azul = color(magnitud, paleta)
                    self.assertGreater(rojo, azul)

    def test_anomalias_y_leyendas_de_cada_paleta(self):
        analisis = analizar(fuente_estacional(), 2024, 2024, FIN_2025)
        for clave, paleta in PALETAS_TERMICAS.items():
            with self.subTest(paleta=clave):
                for i, tono in enumerate(paleta.anomalias):
                    self.assertEqual(color(i - 3, paleta), ImageColor.getrgb(tono))
                radial = LaminaClima("Prueba", analisis, paleta=paleta).dibujar(2024)
                pulso = LaminaPulso("Prueba", analisis, paleta=paleta).dibujar(2024)
                for imagen, leyenda in ((radial, [(127, 1410), (952, 1410)]),
                                        (pulso, [(443, 1720), (995, 1720)])):
                    for xy, valor in zip(leyenda, [-3, 3]):
                        self.assertEqual(imagen.getpixel(xy), color(valor, paleta))
                self.assertEqual(radial.getpixel((CX - 275, CY)), color(0, paleta))
                self.assertEqual(pulso.getpixel((500, 1370)), color(4, paleta))

    def test_pulso_respeta_mes_y_anio_visibles(self):
        d = fuente_estacional()
        d["properties"]["parameter"]["T2M"]["202503"] = -999
        a = analizar(d, 2024, None, date(2025, 3, 8))
        lamina = LaminaPulso("Bilbao", a)
        x1, x2 = [(a + b) // 2 for a, b in zip(lamina.columnas, lamina.columnas[1:])]
        ene, feb, mar = [(a + b) // 2 for a, b in zip(lamina.filas[:3], lamina.filas[1:4])]
        inicio, fin = lamina.dibujar(2024, 1), lamina.dibujar(2025)
        vacio = ImageColor.getrgb(PAPEL)
        self.assertEqual(inicio.getpixel((x1, ene)), color(0))
        self.assertEqual(inicio.getpixel((x1, feb)), vacio)
        self.assertEqual(inicio.getpixel((x2, ene)), vacio)
        self.assertEqual(fin.getpixel((x1, feb)), color(4))
        self.assertEqual(fin.getpixel((x2, feb)), color(0))
        self.assertEqual(fin.getpixel((x2, mar)), vacio)

    def test_banda_cambia_de_signo_en_el_cruce(self):
        im = Image.new("RGB", (100, 100), PAPEL)
        banda(ImageDraw.Draw(im), (10, 20), (90, 80), (10, 50), (90, 50))
        self.assertEqual(im.getpixel((20, 40)), ImageColor.getrgb(CALIDO))
        self.assertEqual(im.getpixel((80, 60)), ImageColor.getrgb(FRIO))
        self.assertEqual(im.getpixel((50, 40)), ImageColor.getrgb(PAPEL))

    def test_selector_y_datos_de_los_dos_ejemplos(self):
        clima = APLICACIONES["clima"]
        ficha = clima.ficha()
        self.assertEqual(ficha["ejemplo"]["estilo"], "anillos")
        self.assertEqual([e["id"] for e in ficha["estilos"]], ["anillos", "pulso"])
        self.assertEqual(APLICACIONES["edificios"].ficha()["estilos"], [])
        datos = []
        for estilo in ficha["estilos"]:
            e = estilo["ejemplo"]
            p = clima.ejemplos[e["carpeta"]]
            self.assertEqual(e["base"], f"/ediciones/clima/{e['carpeta']}/")
            self.assertTrue(all((p / archivo).is_file() for archivo in e["archivos"]))
            meta = json.loads((p / "datos.json").read_text())
            self.assertEqual(meta["estilo"], estilo["id"])
            datos.append([meta[k] for k in ("serie", "normales_mensuales_c", "lugar", "consulta", "hasta_mes")])
        self.assertEqual(*datos)
        for invalido in ("", "olas", None, {}):
            with self.assertRaisesRegex(ValueError, "estilo"):
                validar_estilo(invalido)

    def test_ejemplo_contra_la_respuesta_original(self):
        p = RAIZ / "ejemplo/clima/sevilla"
        meta = json.loads((p / "datos.json").read_text())
        contenido = (p / "fuente.json").read_bytes()
        self.assertEqual(hashlib.sha256(contenido).hexdigest(), meta["respuesta_sha256"])
        original = json.loads(contenido)
        raw = original["properties"]["parameter"]["T2M"]
        ultimo = max(k for k, v in raw.items() if k[-2:] != "13" and v != original["header"]["fill_value"])
        self.assertEqual(f"{meta['hasta']}{meta['hasta_mes']:02d}", ultimo)
        cerrado = meta["hasta_mes"] == 12 and not meta["mes_en_curso"]
        anio_completo = meta["hasta"] if cerrado else meta["hasta"] - 1
        # Independiente del agregador: expandir cada valor a sus días naturales.
        medias = {}
        for a in range(1981, anio_completo + 1):
            dias = [raw[f"{a}{m:02}"] for m in range(1, 13) for _ in range(calendar.monthrange(a, m)[1])]
            medias[a] = fmean(dias)
        base = fmean(medias[a] for a in range(1991, 2021))
        self.assertEqual(len(meta["serie"]), meta["hasta"] - 1981 + 1)
        for fila in meta["serie"]:
            a = fila["anio"]
            if a in medias:
                self.assertAlmostEqual(fila["anomalia_anual_c"], medias[a] - base)
            else:
                self.assertIsNone(fila["anomalia_anual_c"])
                self.assertIsNone(fila["media_anual_c"])
            self.assertEqual(len(fila["anomalias_c"]), 12 if a in medias else meta["hasta_mes"])
            for m, obs in enumerate(fila["anomalias_c"], 1):
                ref = fmean(raw[f"{b}{m:02}"] for b in range(1991, 2021))
                self.assertAlmostEqual(obs, raw[f"{a}{m:02}"] - ref)
        delta = fmean(medias[a] for a in range(anio_completo - 9, anio_completo + 1)) - fmean(medias[a] for a in range(1981, 1991))
        self.assertAlmostEqual(delta, meta["diferencia_ultimos_menos_primeros_10_anios_c"])
