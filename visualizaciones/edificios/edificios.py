"""Lectura incremental de Building, conservando parcelas compuestas y patios."""
from __future__ import annotations

import json
import logging
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS
from shapely import Geometry, MultiPolygon, Polygon

from .catalogo import Descarga

GML = "{http://www.opengis.net/gml/3.2}"
CACHE_VERSION = 1


def poligonos(geom: Geometry):
    """Recorre también las colecciones mixtas devueltas por make_valid."""
    if geom.geom_type == "Polygon" and not geom.is_empty and geom.area > 0:
        yield geom
    elif hasattr(geom, "geoms"):
        for parte in geom.geoms:
            yield from poligonos(parte)


def anillo(nodo: ET.Element) -> np.ndarray:
    posiciones = nodo.find(f".//{GML}posList")
    if posiciones is None or not posiciones.text:
        raise ValueError("Anillo sin coordenadas.")
    dimension = int(posiciones.get("srsDimension", "2"))
    if dimension not in (2, 3):
        raise ValueError("Dimensión de coordenadas desconocida.")
    valores = np.array(posiciones.text.split(), dtype=float).reshape(-1, dimension)[:, :2]
    if len(valores) < 4 or not np.isfinite(valores).all() or not np.array_equal(valores[0], valores[-1]):
        raise ValueError("Anillo abierto o incompleto.")
    return valores


def huella(elemento: ET.Element) -> tuple[Geometry, bool]:
    partes = []
    for tipo in ("PolygonPatch", "Polygon"):
        for parte in elemento.iter(f"{GML}{tipo}"):
            exterior = parte.find(f"{GML}exterior")
            if exterior is None:
                raise ValueError("Polígono sin exterior.")
            partes.append(Polygon(anillo(exterior), [anillo(p) for p in parte.findall(f"{GML}interior")]))
    if not partes:
        raise ValueError("Geometría vacía o desconocida.")
    geom = partes[0] if len(partes) == 1 else MultiPolygon(partes)
    reparada = not geom.is_valid
    if reparada:
        piezas = list(poligonos(shapely.make_valid(geom)))
        if not piezas:
            raise ValueError("La reparación no produjo superficie.")
        geom = shapely.union_all(piezas)
    return geom, reparada


def construir_cache(db: sqlite3.Connection, datos: Descarga) -> None:
    db.executescript("""
        CREATE TABLE edificios(id TEXT PRIMARY KEY, anio INTEGER, wkb BLOB NOT NULL);
        CREATE TABLE incidencias(id TEXT, motivo TEXT);
        CREATE TABLE metadatos(json TEXT NOT NULL);
    """)
    cuenta: Counter = Counter()
    sistemas: set[str] = set()
    ids: set[str] = set()
    ultimo = int(datos.edicion[:4])
    with zipfile.ZipFile(datos.archivo) as z:
        capas = [n for n in z.namelist() if n.lower().endswith(".building.gml")]
        if len(capas) != 1:
            raise ValueError("Se esperaba una única capa Building.")
        with z.open(capas[0]) as gml:
            eventos = ET.iterparse(gml, events=("start", "end"))
            _, raiz = next(eventos)
            for evento, nodo in eventos:
                if evento != "end" or nodo.tag != f"{GML}featureMember":
                    continue
                b = nodo.find("{*}Building")
                if b is None:
                    raise ValueError("Miembro inesperado en la capa Building.")
                cuenta["registros"] += 1
                ident = b.get(f"{GML}id", "")
                if not ident:
                    raise ValueError("Edificio sin identificador GML.")
                if ident in ids:
                    cuenta["id_duplicado"] += 1
                    db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, "id_duplicado"))
                else:
                    ids.add(ident)
                    refs = {n.attrib["srsName"] for n in b.iter() if "srsName" in n.attrib}
                    if not refs:
                        raise ValueError(f"Falta el sistema de referencia en {ident}.")
                    sistemas.update(refs)
                    fecha = b.findtext(".//{*}dateOfConstruction/{*}DateOfEvent/{*}beginning", "").strip()
                    anio = int(fecha[:4]) if len(fecha) >= 4 and fecha[:4].isdigit() else 0
                    try:
                        geom, reparada = huella(b)
                    except (ValueError, shapely.errors.GEOSException) as exc:
                        cuenta["geometria_excluida"] += 1
                        db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, str(exc)))
                    else:
                        if not 1 <= anio <= ultimo:
                            anio = None
                            cuenta["sin_anio_utilizable"] += 1
                            db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, "sin_anio_utilizable"))
                        if reparada:
                            cuenta["geometria_reparada"] += 1
                        db.execute("INSERT INTO edificios VALUES (?,?,?)", (ident, anio, geom.wkb))
                raiz.clear()
    crs = {CRS.from_user_input(s).to_epsg() for s in sistemas}
    if len(crs) != 1 or None in crs:
        raise ValueError(f"CRS mixto o desconocido en el GML: {sistemas}")
    epsg = crs.pop()
    sistema = CRS.from_epsg(epsg)
    if not sistema.is_projected or any(ax.unit_name != "metre" for ax in sistema.axis_info[:2]):
        raise ValueError("La representación requiere un CRS proyectado en metros.")
    db.execute("INSERT INTO metadatos VALUES (?)", (json.dumps({"epsg": epsg, "control_municipal": dict(cuenta)}),))
    db.commit()


@dataclass
class Inventario:
    ids: np.ndarray
    anios: np.ndarray  # 0 = sin año utilizable
    geometrias: np.ndarray
    epsg: int
    control: dict


def cargar(datos: Descarga) -> Inventario:
    ruta = datos.archivo.with_name(f"{datos.municipio.codigo}-{datos.sha256[:16]}-v{CACHE_VERSION}.sqlite")
    if not ruta.exists():
        logging.info("Leyendo las geometrías y los años de construcción…")
        with tempfile.NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
            temporal = Path(f.name)
        try:
            db = sqlite3.connect(temporal)
            try:
                construir_cache(db, datos)
            finally:
                db.close()
            temporal.replace(ruta)
        finally:
            temporal.unlink(missing_ok=True)
    db = sqlite3.connect(ruta)
    try:
        meta = json.loads(db.execute("SELECT json FROM metadatos").fetchone()[0])
        filas = db.execute("SELECT id, coalesce(anio,0), wkb FROM edificios ORDER BY anio,id").fetchall()
    finally:
        db.close()
    if not filas:
        raise ValueError("El municipio no contiene huellas válidas.")
    ids, anios, wkbs = zip(*filas)
    return Inventario(np.asarray(ids), np.asarray(anios), shapely.from_wkb(list(wkbs)), meta["epsg"], meta["control_municipal"])
