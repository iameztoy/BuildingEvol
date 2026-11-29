"""Edición municipal de NYC OTI, con consulta independiente por borough."""
import json
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from requests import Request
from shapely.geometry import shape

from atlas.red import clave, sesion
from .fuentes import NYC

BARRIOS = ("New York City", "Manhattan", "Bronx", "Brooklyn", "Queens", "Staten Island")
NOMBRES = {clave(n): i for i, n in enumerate(BARRIOS)} | dict.fromkeys(("nuevayork", "newyork", "nyc"), 0) | {"thebronx": 2}
EPSG = 32618
PIE = 0.3048
LIMITE = "https://data.cityofnewyork.us/resource/gthc-hcne.geojson"
# Edificio terminado, edificio en voladizo y garaje. Los demás códigos describen otros usos,
# estructuras temporales, polígonos provisionales u obras en curso.
TIPOS = "FEATURE_CODE IN (2100,1006,5110)"
CAMPOS = "OBJECTID,DOITT_ID,CONSTRUCTION_YEAR,HEIGHT_ROOF"
# Bytes por huella medidos en Brooklyn, edición del 29 de noviembre de 2026.
ZIP_POR_HUELLA = 30_902_467 / 329_852
INDICE_POR_HUELLA = 76_402_688 / 329_852


def distrito(consulta: str) -> int | None:
    partes = [clave(p) for p in consulta.split(",")]
    if any(p not in ("ny", "nyc", "newyork", "newyorkcity", "nuevayork", "usa", "eeuu", "unitedstates", "estadosunidos") for p in partes[1:]):
        return None
    return NOMBRES.get(partes[0])


def filtro(numero: int) -> str:
    return TIPOS if numero == 0 else f"{TIPOS} AND BIN >= {numero * 1000000} AND BIN < {(numero + 1) * 1000000}"


def parametros_pagina(where: str) -> dict:
    return {"where": where, "orderByFields": "OBJECTID", "outFields": CAMPOS,
            "outSR": 4326, "geometryPrecision": 7, "f": "geojson"}


def url_consulta(numero: int) -> str:
    """Primera página de la misma consulta usada para construir el archivo local."""
    return Request("GET", NYC.catalogo + "/query", params=parametros_pagina(filtro(numero))).prepare().url


def respuesta(cliente, url, parametros):
    r = cliente.get(url, params=parametros, timeout=(15, 120))
    r.raise_for_status()
    d = r.json()
    if "error" in d:
        raise ValueError(f"NYC Open Data: {d['error']}")
    return d


def version(cliente, cache: Path, numero: int):
    meta = respuesta(cliente, NYC.catalogo, {"f": "json"})
    stamp = int(meta["editingInfo"]["lastEditDate"])
    fecha = datetime.fromtimestamp(stamp / 1000, timezone.utc).isoformat()
    return cache / "nyc" / f"nyc-{numero}-{stamp}.zip", fecha


def descargar(cliente, cache: Path, numero: int, avance=None):
    ruta, fecha = version(cliente, cache, numero)
    where = filtro(numero)
    url = NYC.catalogo + "/query"
    if not ruta.is_file():
        ids = sorted(respuesta(cliente, url, {"where": where, "returnIdsOnly": "true", "f": "json"})["objectIds"])
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("NYC devolvió un inventario vacío o identificadores repetidos.")
        bloques = [ids[i:i+2000] for i in range(0, len(ids), 2000)]

        def pagina(grupo):
            with sesion() as red:
                d = respuesta(red, url, parametros_pagina(f"{where} AND OBJECTID BETWEEN {grupo[0]} AND {grupo[-1]}"))
            if [f["properties"]["OBJECTID"] for f in d["features"]] != grupo:
                raise ValueError("La página de NYC está incompleta o ha cambiado durante la descarga.")
            return json.dumps(d["features"], separators=(",", ":")).encode()

        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ruta.parent) as tmp:
            nuevo = Path(tmp) / "edificios.zip"
            with zipfile.ZipFile(nuevo, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z, ThreadPoolExecutor(max_workers=4) as pool:
                if avance:
                    avance("paginas", 0, len(bloques))
                for idx, contenido in enumerate(pool.map(pagina, bloques), start=1):
                    z.writestr(f"{idx:05d}.json", contenido)
                    if avance:
                        avance("paginas", idx, len(bloques))
            if version(cliente, cache, numero)[1] != fecha:
                raise ValueError("NYC publicó una nueva edición durante la descarga. Vuelve a intentarlo.")
            nuevo.replace(ruta)
    return ruta, fecha, url_consulta(numero)


def leer(db, datos, cuenta, avance=None):
    from .edificios import guardar_edificio, validar_superficie
    proyectar = Transformer.from_crs(4326, EPSG, always_xy=True).transform
    db.execute("CREATE TABLE alturas_nyc(id TEXT PRIMARY KEY, metros REAL NOT NULL)")
    with zipfile.ZipFile(datos.archivo) as archivo:
        total = sum(i.file_size for i in archivo.infolist())
        hechos = 0
        for info in archivo.infolist():
            features = json.loads(archivo.read(info))
            geometrias = np.array([shape(f["geometry"]) if f["geometry"] else None for f in features], dtype=object)
            geometrias = shapely.transform(geometrias, proyectar, interleaved=False)
            for f, geom in zip(features, geometrias):
                p = f["properties"]
                if p["DOITT_ID"] is None:
                    raise ValueError("Falta el identificador de huella de NYC OTI.")
                ident = str(p["DOITT_ID"])
                cuenta["registros"] += 1
                try:
                    if geom is None:
                        raise ValueError("Geometría vacía")
                    geom, reparada = validar_superficie(geom)
                except (ValueError, shapely.errors.GEOSException) as exc:
                    cuenta["geometria_excluida"] += 1
                    db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, str(exc)))
                    continue
                guardar_edificio(db, datos, cuenta, ident, str(p["CONSTRUCTION_YEAR"] or ""), geom, reparada)
                altura = p["HEIGHT_ROOF"]
                if altura is not None and np.isfinite(altura) and altura > 0:
                    db.execute("INSERT INTO alturas_nyc VALUES (?,?)", (ident, altura * PIE))
            hechos += info.file_size
            if avance:
                avance("indice", hechos, total)
    return EPSG
