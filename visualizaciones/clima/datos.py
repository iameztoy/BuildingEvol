"""Municipios de CartoCiudad y temperaturas mensuales del reanálisis MERRA-2."""

import calendar
import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
from time import time

import requests
from atlas.red import clave, sesion

GEOCODER = "https://www.cartociudad.es/geocoder/api/geocoder"
POWER = "https://power.larc.nasa.gov/api/temporal/monthly/point"
BASE = range(1991, 2021)
PRIMERO = 1981


@dataclass(frozen=True)
class Lugar:
    nombre: str
    provincia: str
    ine: str
    lat: float
    lon: float
    url: str


def localizar(consulta: str, cliente: requests.Session) -> Lugar:
    nombre, _, provincia = consulta.partition(",")
    codigo = nombre.strip()
    if not re.fullmatch(r"\d{5}", codigo):
        r = cliente.get(
            f"{GEOCODER}/candidates",
            params={
                "q": nombre.strip(),
                "limit": 50,
                "no_process": "poblacion,toponimo,calle,carretera,portal,ngbe",
            },
            timeout=(10, 35),
        )
        r.raise_for_status()
        opciones = {}
        for m in r.json():
            if m["type"].lower() != "municipio":
                continue
            nombres = [m["muni"], *m["muni"].split("/")]
            provincias = [m["province"], *m["province"].split("/")]
            if clave(nombre) in map(clave, nombres) and (
                not provincia or clave(provincia) in map(clave, provincias)
            ):
                opciones[str(m["id"])] = m
        if not opciones:
            raise ValueError(
                f"CartoCiudad no ha encontrado el municipio «{consulta}». Prueba su nombre oficial o código INE."
            )
        if len(opciones) > 1:
            lista = ", ".join(f"{m['muni']} ({m['province']}, {int(i):05d})" for i, m in opciones.items())
            raise ValueError(f"Hay varios municipios. Introduce uno de estos códigos INE: {lista}.")
        codigo = next(iter(opciones))
    # El servicio omite a veces el cero inicial del identificador autonumérico.
    r = cliente.get(
        f"{GEOCODER}/find", params={"id": str(int(codigo)), "type": "Municipio"}, timeout=(10, 45)
    )
    r.raise_for_status()
    m = r.json()
    if (
        not isinstance(m, dict)
        or str(m.get("type")).lower() != "municipio"
        or str(m.get("id")).zfill(5) != codigo.zfill(5)
    ):
        raise ValueError("CartoCiudad no ha devuelto el municipio solicitado.")
    lat, lon = float(m["lat"]), float(m["lng"])
    if not (27 <= lat <= 44.2 and -19 <= lon <= 5):
        raise ValueError("CartoCiudad ha devuelto coordenadas fuera de España.")
    return Lugar(m["muni"], m["province"], codigo.zfill(5), lat, lon, r.url)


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
    if archivo.exists() and time() - archivo.stat().st_mtime < 7 * 86400:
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


def analizar(d: dict, desde: int | None, hasta: int | None, ultimo_cerrado: int) -> dict:
    """Se usa siempre la misma normal mensual, incluso al acortar el periodo visible."""
    comprobar_producto(d)
    valores = d["properties"]["parameter"]["T2M"]
    ausente = d["header"]["fill_value"]
    completos = {}
    for anio in range(PRIMERO, ultimo_cerrado + 1):
        meses = [valores.get(f"{anio}{m:02d}") for m in range(1, 13)]
        if all(type(t) in (int, float) and math.isfinite(t) and t != ausente for t in meses):
            completos[anio] = meses
    if any(a not in completos for a in BASE):
        raise ValueError("La referencia 1991–2020 requiere los 360 meses válidos de MERRA-2.")
    inicio = PRIMERO if desde is None else desde
    fin = max(completos) if hasta is None else hasta
    if not PRIMERO <= inicio <= fin <= ultimo_cerrado:
        raise ValueError(
            f"Elige un periodo entre {PRIMERO} y {ultimo_cerrado}, con inicio anterior o igual al final."
        )
    faltan = [str(a) for a in range(inicio, fin + 1) if a not in completos]
    if faltan:
        raise ValueError("Faltan temperaturas mensuales válidas en los años " + ", ".join(faltan) + ".")
    normales = [fmean(completos[a][m] for a in BASE) for m in range(12)]
    base_anual = fmean(media_anual(a, completos[a]) for a in BASE)
    serie = []
    for a in range(inicio, fin + 1):
        meses = completos[a]
        t = media_anual(a, meses)
        serie.append(
            {
                "anio": a,
                "temperaturas_c": meses,
                "anomalias_c": [v - n for v, n in zip(meses, normales)],
                "media_anual_c": t,
                "anomalia_anual_c": t - base_anual,
            }
        )
    return {
        "desde": inicio,
        "hasta": fin,
        "referencia": [BASE.start, BASE.stop - 1],
        "normales_mensuales_c": normales,
        "normal_anual_c": base_anual,
        "serie": serie,
    }


def obtener(consulta: str, cache: Path, desde: int | None, hasta: int | None, progreso):
    cerrado = date.today().year - 1
    for valor in (desde, hasta):
        if valor is not None and (type(valor) is not int or not PRIMERO <= valor <= cerrado):
            raise ValueError(f"El año debe estar entre {PRIMERO} y {cerrado}.")
    if desde is not None and hasta is not None and desde > hasta:
        raise ValueError("El año inicial debe ser anterior o igual al final.")
    progreso("Localizando el municipio en CartoCiudad…")
    with sesion() as cliente:
        lugar = localizar(consulta, cliente)
    progreso("Obteniendo las temperaturas mensuales de NASA POWER…")
    fin_peticion = max(BASE.stop - 1, hasta or cerrado)
    try:
        fuente = descargar(lugar, cache, fin_peticion)
    except requests.HTTPError as exc:
        if hasta is not None or exc.response.status_code != 422 or fin_peticion <= BASE.stop - 1:
            raise
        fuente = descargar(lugar, cache, fin_peticion - 1)
    progreso("Verificando meses completos y calculando la referencia 1991–2020…")
    analisis = analizar(json.loads(fuente.contenido), desde, hasta, cerrado)
    return lugar, fuente, analisis
