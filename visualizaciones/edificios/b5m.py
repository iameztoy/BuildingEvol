"""Lectura del GeoPackage provincial de B5M en su proyección nativa."""
from __future__ import annotations

import sqlite3
import struct
from contextlib import closing
from pathlib import Path

import shapely

from atlas.red import clave

URL = "https://b5m.gipuzkoa.eus/datasets/GFA_DSET_BU.gpkg"
CAPA = "GFA_DSET_BU"


def abrir(ruta: Path) -> sqlite3.Connection:
    return sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True)


def edicion(ruta: Path) -> str:
    with closing(abrir(ruta)) as db:
        capa = db.execute("""
            SELECT c.last_change, g.srs_id, s.organization, s.organization_coordsys_id
            FROM gpkg_contents c JOIN gpkg_geometry_columns g USING(table_name)
            JOIN gpkg_spatial_ref_sys s ON s.srs_id = g.srs_id
            WHERE c.table_name = ? AND g.column_name = 'geom' AND c.data_type = 'features'
        """, (CAPA,)).fetchone()
        if not capa or capa[1:] != (25830, "EPSG", 25830):
            raise ValueError("La capa de edificios de B5M ha cambiado de formato o proyección.")
        return capa[0]


def codigo_municipal(db: sqlite3.Connection, nombre: str) -> str:
    # CODMUNI es propio de B5M y puede diferir de las tres últimas cifras del INE.
    buscados = {clave(n) for n in nombre.split("/")}
    opciones = db.execute("SELECT DISTINCT codmuni, muni_eu, muni_es FROM GFA_DSET_BU WHERE codmuni IS NOT NULL")
    codigos = {c for c, eu, es in opciones if buscados.intersection(clave(n) for n in (eu, es) if n)}
    if len(codigos) != 1:
        raise ValueError(f"B5M no identifica de forma unívoca el municipio «{nombre}».")
    return codigos.pop()


def registros(db: sqlite3.Connection, codigo: str):
    # Una misma huella puede llevar varios portales. Si discrepan en el año,
    # conservar la huella como sin fecha, sin elegir un portal arbitrario.
    yield from db.execute("""
        SELECT b5mcode, geom, min(nullif(substr(date_construction,1,4),'')),
               max(nullif(substr(date_construction,1,4),'')), count(*), count(DISTINCT geom)
        FROM GFA_DSET_BU WHERE codmuni = ? GROUP BY b5mcode ORDER BY b5mcode
    """, (codigo,))


def geometria(blob: bytes) -> shapely.Geometry:
    # OGC GeoPackageBinary: cabecera fija, envolvente opcional y WKB.
    if not blob or len(blob) < 8 or blob[:3] != b"GP\x00":
        raise ValueError("Cabecera GeoPackage inválida.")
    flags = blob[3]
    envolvente = (flags >> 1) & 7
    longitudes = (0, 32, 48, 48, 64)
    if envolvente >= len(longitudes) or flags & 0b11110000:
        raise ValueError("Geometría GeoPackage vacía o con formato no admitido.")
    epsg = struct.unpack_from("<i" if flags & 1 else ">i", blob, 4)[0]
    if epsg != 25830:
        raise ValueError(f"CRS de la huella B5M inesperado ({epsg}).")
    return shapely.from_wkb(blob[8 + longitudes[envolvente]:])
