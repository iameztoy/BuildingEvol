"""Lectura incremental de Building, conservando parcelas compuestas y patios."""
from __future__ import annotations

import json
import logging
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely import Geometry, MultiPolygon, Polygon

from . import b5m, nyc
from .catalogo import Descarga, capa_gml
from .fuentes import BIZKAIA, GIPUZKOA, NYC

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
    return validar_superficie(geom)


def validar_superficie(geom: Geometry) -> tuple[Geometry, bool]:
    if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("La huella no tiene geometría poligonal.")
    reparada = not geom.is_valid
    if reparada:
        piezas = list(poligonos(shapely.make_valid(geom)))
        if not piezas:
            raise ValueError("La reparación no produjo superficie.")
        geom = shapely.union_all(piezas)
    return geom, reparada


def leer_gml(db: sqlite3.Connection, datos: Descarga, cuenta: Counter, avance=None) -> int:
    sistemas: set[str] = set()
    ids: set[str] = set()
    bizkaia = datos.fuente == BIZKAIA
    # El GML de Bizkaia codifica EPSG:4258 en orden oficial latitud, longitud.
    transformar = Transformer.from_crs(4258, 25830, always_xy=False) if bizkaia else None
    campo = "/".join("{*}" + parte for parte in datos.fuente.campo.split("/"))
    with zipfile.ZipFile(datos.archivo) as z:
        capas = [n for n in z.namelist() if capa_gml(n, datos.fuente)]
        if len(capas) != 1:
            raise ValueError("Se esperaba una única capa Building.")
        with z.open(capas[0]) as gml:
            total = z.getinfo(capas[0]).file_size
            umbral = 262144
            if avance:
                avance("indice", 0, total)
            eventos = ET.iterparse(gml, events=("start", "end"))
            _, raiz = next(eventos)
            for evento, nodo in eventos:
                if evento != "end" or nodo.tag not in (f"{GML}featureMember", "FeatureMember"):
                    continue
                b = nodo.find("{*}Building")
                if b is None:
                    raise ValueError("Miembro inesperado en la capa Building.")
                cuenta["registros"] += 1
                if avance and gml.tell() >= umbral:
                    leidos = gml.tell()
                    avance("indice", leidos, total)
                    umbral = leidos + 262144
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
                    fecha = b.findtext(".//" + campo, "")
                    try:
                        geom, reparada = huella(b)
                        if transformar:
                            geom = shapely.transform(geom, transformar.transform, interleaved=False)
                            geom, reparada_proyectada = validar_superficie(geom)
                            reparada |= reparada_proyectada
                    except (ValueError, shapely.errors.GEOSException) as exc:
                        cuenta["geometria_excluida"] += 1
                        db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, str(exc)))
                    else:
                        guardar_edificio(db, datos, cuenta, ident, fecha, geom, reparada)
                raiz.clear()
            if avance:
                avance("indice", total, total)
    crs = {CRS.from_user_input(s).to_epsg() for s in sistemas}
    if len(crs) != 1 or None in crs:
        raise ValueError(f"CRS mixto o desconocido en el GML: {sistemas}")
    epsg = crs.pop()
    if bizkaia:
        if epsg != 4258:
            raise ValueError(f"El GML de Bizkaia declara un CRS inesperado (EPSG:{epsg}).")
        return 25830
    sistema = CRS.from_epsg(epsg)
    if not sistema.is_projected or any(ax.unit_name != "metre" for ax in sistema.axis_info[:2]):
        raise ValueError("La representación requiere un CRS proyectado en metros.")
    return epsg


def guardar_edificio(db: sqlite3.Connection, datos: Descarga, cuenta: Counter, ident: str,
                     fecha: str | None, geom: Geometry, reparada: bool) -> None:
    prefijo = (fecha or "").strip()[:4]
    anio = int(prefijo) if len(prefijo) == 4 and prefijo.isdigit() else 0
    if not 1 <= anio <= int(datos.edicion[:4]):
        anio = None
        cuenta["sin_anio_utilizable"] += 1
        db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, "sin_anio_utilizable"))
    if reparada:
        cuenta["geometria_reparada"] += 1
    db.execute("INSERT INTO edificios VALUES (?,?,?)", (ident, anio, geom.wkb))


def leer_b5m(db: sqlite3.Connection, datos: Descarga, cuenta: Counter) -> int:
    with closing(b5m.abrir(datos.archivo)) as provincial:
        codigo = b5m.codigo_municipal(provincial, datos.municipio.nombre)
        for ident, blob, primero, ultimo, filas, formas in b5m.registros(provincial, codigo):
            cuenta["registros"] += filas
            cuenta["filas_adicionales_misma_huella"] += filas - 1
            if not ident or formas > 1:
                raise ValueError("B5M contiene un edificio sin código o con geometrías contradictorias.")
            try:
                geom, reparada = validar_superficie(b5m.geometria(blob))
            except (ValueError, shapely.errors.GEOSException) as exc:
                cuenta["geometria_excluida"] += 1
                db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, str(exc)))
                continue
            if primero != ultimo:
                cuenta["anios_discrepantes"] += 1
                db.execute("INSERT INTO incidencias VALUES (?,?)", (ident, "anios_discrepantes"))
            fecha = primero if primero == ultimo else None
            guardar_edificio(db, datos, cuenta, ident, fecha, geom, reparada)
    return 25830


def construir_cache(db: sqlite3.Connection, datos: Descarga, avance=None) -> None:
    db.executescript("""
        CREATE TABLE edificios(id TEXT PRIMARY KEY, anio INTEGER, wkb BLOB NOT NULL);
        CREATE TABLE incidencias(id TEXT, motivo TEXT);
        CREATE TABLE metadatos(json TEXT NOT NULL);
    """)
    cuenta: Counter = Counter()
    if datos.fuente == NYC:
        epsg = nyc.leer(db, datos, cuenta, avance)
    elif datos.fuente == GIPUZKOA:
        epsg = leer_b5m(db, datos, cuenta)
    else:
        epsg = leer_gml(db, datos, cuenta, avance)
    db.execute("INSERT INTO metadatos VALUES (?)", (json.dumps({"epsg": epsg, "control_municipal": dict(cuenta)}),))
    db.commit()


@dataclass
class Inventario:
    ids: np.ndarray
    anios: np.ndarray  # 0 = sin año utilizable
    geometrias: np.ndarray
    epsg: int
    control: dict
    distrito: bool = False


def indice_local(datos: Descarga) -> Path:
    return datos.archivo.with_name(f"{datos.municipio.codigo}-{datos.sha256[:16]}-v{CACHE_VERSION}.sqlite")


def cargar(datos: Descarga, avance=None) -> Inventario:
    ruta = indice_local(datos)
    if not ruta.exists():
        logging.info("Leyendo las geometrías y los años de construcción…")
        with tempfile.NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
            temporal = Path(f.name)
        try:
            db = sqlite3.connect(temporal)
            try:
                construir_cache(db, datos, avance)
            finally:
                db.close()
            temporal.replace(ruta)
        finally:
            temporal.unlink(missing_ok=True)
    if avance:
        avance("inventario")
    db = sqlite3.connect(ruta)
    try:
        meta = json.loads(db.execute("SELECT json FROM metadatos").fetchone()[0])
        filas = db.execute("SELECT id, coalesce(anio,0), wkb FROM edificios ORDER BY anio,id").fetchall()
    finally:
        db.close()
    if not filas:
        raise ValueError("El municipio no contiene huellas válidas.")
    ids, anios, wkbs = zip(*filas)
    return Inventario(np.asarray(ids), np.asarray(anios), shapely.from_wkb(list(wkbs)), meta["epsg"], meta["control_municipal"],
                      datos.fuente == NYC and datos.municipio.codigo != "nyc-0")
