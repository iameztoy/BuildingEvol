"""Municipios de CartoCiudad y temperaturas mensuales del reanálisis MERRA-2."""

import calendar
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
from time import time

import requests
from atlas.municipios import Lugar, localizar
from atlas.red import sesion

POWER = "https://power.larc.nasa.gov/api/temporal/monthly/point"
BASE = range(1991, 2021)
PRIMERO = 1981


@dataclass(frozen=True)
class Fuente:
    contenido: bytes
    consulta: str
    fecha: str


def descargar(lugar: Lugar, cache: Path, ultimo: int) -> Fuente:
    params = dict(
        parameters="T2M",
        community="RE",
        latitude=round(lugar.lat, 5),
        longitude=round(lugar.lon, 5),
        start=PRIMERO,
        end=ultimo,
        format="JSON",
    )
    url = requests.Request("GET", POWER, params=params).prepare().url
    llave = hashlib.sha256(url.encode()).hexdigest()[:20]
    cache.mkdir(parents=True, exist_ok=True)
    archivo = cache / f"power-{llave}.json"
    # El año pedido y el anterior pueden seguir recibiendo meses al cambiar de año.
    historico = ultimo < date.today().year - 1
    if historico and archivo.exists() and time() - archivo.stat().st_mtime < 7 * 86400:
        contenido = archivo.read_bytes()
    else:
        with sesion() as cliente:
            r = cliente.get(url, timeout=(12, 90))
            r.raise_for_status()
            contenido = r.content
        comprobar_producto(json.loads(contenido))
        with NamedTemporaryFile(dir=cache, delete=False) as f:
            temporal = Path(f.name)
            try:
                f.write(contenido)
                f.close()
                temporal.replace(archivo)
            finally:
                temporal.unlink(missing_ok=True)
    fecha = datetime.fromtimestamp(archivo.stat().st_mtime, timezone.utc).isoformat()
    return Fuente(contenido, url, fecha)


def comprobar_producto(d: dict) -> None:
    h = d.get("header", {})
    if d.get("parameters", {}).get("T2M", {}).get("units") != "C" or h.get("sources") != ["MERRA2"]:
        raise ValueError("POWER ha cambiado la unidad o el producto de T2M. Se requiere MERRA-2 en °C.")
    if not isinstance(d.get("properties", {}).get("parameter", {}).get("T2M"), dict):
        raise ValueError("La respuesta de POWER carece de la serie mensual T2M.")


def media_anual(anio: int, meses: list[float]) -> float:
    dias = [calendar.monthrange(anio, m)[1] for m in range(1, 13)]
    return sum(t * n for t, n in zip(meses, dias, strict=True)) / sum(dias)


def analizar(d: dict, desde: int | None, hasta: int | None, hoy: date) -> dict:
    """Se usa siempre la misma normal mensual, incluso al acortar el periodo visible."""
    comprobar_producto(d)
    valores = d["properties"]["parameter"]["T2M"]
    ausente = d["header"]["fill_value"]
    publicados = {}
    for anio in range(PRIMERO, hoy.year + 1):
        ultimo_mes = hoy.month if anio == hoy.year else 12
        for mes in range(1, ultimo_mes + 1):
            t = valores.get(f"{anio}{mes:02d}")
            if type(t) in (int, float) and math.isfinite(t) and t != ausente:
                publicados[anio, mes] = t
    if any((a, m) not in publicados for a in BASE for m in range(1, 13)):
        raise ValueError("La referencia 1991–2020 requiere los 360 meses válidos de MERRA-2.")
    inicio = PRIMERO if desde is None else desde
    limite = hoy.year if hasta is None else hasta
    if not PRIMERO <= inicio <= limite <= hoy.year:
        raise ValueError(
            f"Elige un periodo entre {PRIMERO} y {hoy.year}, con inicio anterior o igual al final."
        )
    fin, mes_fin = min((limite, 12), max(publicados))
    mes_en_curso = (fin, mes_fin) == (hoy.year, hoy.month) and hoy.day < calendar.monthrange(fin, mes_fin)[1]
    if inicio > fin:
        raise ValueError(f"El último mes disponible es {mes_fin:02d}/{fin}. Elige un año inicial anterior o igual a {fin}.")
    normales = [fmean(publicados[a, m] for a in BASE) for m in range(1, 13)]
    base_anual = fmean(media_anual(a, [publicados[a, m] for m in range(1, 13)]) for a in BASE)
    serie = []
    for a in range(inicio, fin + 1):
        meses = []
        for m in range(1, (mes_fin if a == fin else 12) + 1):
            if (a, m) not in publicados:
                raise ValueError(f"Falta una temperatura mensual válida en {m:02d}/{a}.")
            meses.append(publicados[a, m])
        cerrado = len(meses) == 12 and not (a == fin and mes_en_curso)
        t = media_anual(a, meses) if cerrado else None
        serie.append(
            {
                "anio": a,
                "temperaturas_c": meses,
                "anomalias_c": [v - n for v, n in zip(meses, normales)],
                "media_anual_c": t,
                "anomalia_anual_c": t - base_anual if t is not None else None,
            }
        )
    return {
        "desde": inicio,
        "hasta": fin,
        "hasta_mes": mes_fin,
        "mes_en_curso": mes_en_curso,
        "referencia": [BASE.start, BASE.stop - 1],
        "normales_mensuales_c": normales,
        "normal_anual_c": base_anual,
        "serie": serie,
    }


def obtener(consulta: str, cache: Path, desde: int | None, hasta: int | None, progreso):
    hoy = date.today()
    for valor in (desde, hasta):
        if valor is not None and (type(valor) is not int or not PRIMERO <= valor <= hoy.year):
            raise ValueError(f"El año debe estar entre {PRIMERO} y {hoy.year}.")
    if desde is not None and hasta is not None and desde > hasta:
        raise ValueError("El año inicial debe ser anterior o igual al final.")
    progreso("Localizando el municipio en CartoCiudad…")
    with sesion() as cliente:
        lugar = localizar(consulta, cliente)
    progreso("Obteniendo las temperaturas mensuales de NASA POWER…")
    fin_peticion = max(BASE.stop - 1, hasta or hoy.year)
    try:
        fuente = descargar(lugar, cache, fin_peticion)
    except requests.HTTPError as exc:
        if exc.response.status_code != 422 or fin_peticion != hoy.year:
            raise
        fuente = descargar(lugar, cache, fin_peticion - 1)
    progreso("Verificando meses completos y calculando la referencia 1991–2020…")
    analisis = analizar(json.loads(fuente.contenido), desde, hasta, hoy)
    return lugar, fuente, analisis
