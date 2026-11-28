import calendar
import json
import math
import unittest
from pathlib import Path
from statistics import fmean

from visualizaciones.clima.datos import analizar
from visualizaciones.clima.lamina import color

RAIZ = Path(__file__).resolve().parents[1]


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
        a = analizar(fuente_estacional(), 2024, 2024, 2025)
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
                analizar(d, 2020, 2025, 2025)
        d = fuente_estacional()
        d["parameters"]["T2M"]["units"] = "K"
        with self.assertRaisesRegex(ValueError, "MERRA-2 en °C"):
            analizar(d, 2020, 2025, 2025)

    def test_anio_incompleto(self):
        d = fuente_estacional()
        del d["properties"]["parameter"]["T2M"]["202512"]
        self.assertEqual(analizar(d, 2020, None, 2025)["hasta"], 2024)
        with self.assertRaisesRegex(ValueError, "2025"):
            analizar(d, 2020, 2025, 2025)
        del d["properties"]["parameter"]["T2M"]["202206"]
        with self.assertRaisesRegex(ValueError, "2022"):
            analizar(d, 2020, 2024, 2025)

    def test_escala_cromatica_fija(self):
        self.assertEqual(color(-10), color(-3))
        self.assertEqual(color(9), color(3))
        self.assertNotEqual(color(-1), color(1))

    def test_ejemplo_contra_la_respuesta_original(self):
        p = RAIZ / "ejemplo/clima/sevilla"
        meta = json.loads((p / "datos.json").read_text())
        raw = json.loads((p / "fuente.json").read_bytes())["properties"]["parameter"]["T2M"]
        # Independiente del agregador: expandir cada valor a sus días naturales.
        medias = {}
        for a in range(1981, 2026):
            dias = [raw[f"{a}{m:02}"] for m in range(1, 13) for _ in range(calendar.monthrange(a, m)[1])]
            medias[a] = fmean(dias)
        base = fmean(medias[a] for a in range(1991, 2021))
        self.assertEqual(len(meta["serie"]), 45)
        for fila in meta["serie"]:
            a = fila["anio"]
            self.assertAlmostEqual(fila["anomalia_anual_c"], medias[a] - base)
            for m, obs in enumerate(fila["anomalias_c"], 1):
                ref = fmean(raw[f"{b}{m:02}"] for b in range(1991, 2021))
                self.assertAlmostEqual(obs, raw[f"{a}{m:02}"] - ref)
        delta = fmean(medias[a] for a in range(2016, 2026)) - fmean(medias[a] for a in range(1981, 1991))
        self.assertAlmostEqual(delta, meta["diferencia_ultimos_menos_primeros_10_anios_c"])
