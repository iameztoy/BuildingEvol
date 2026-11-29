"""Altura publicada o estimación por plantas. La DGC conserva la geometría de cada parte."""

import math
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from contextlib import closing
from dataclasses import dataclass, field

import shapely
from pyproj import CRS

from visualizaciones.edificios import b5m
from visualizaciones.edificios.catalogo import Descarga, capa_gml
from visualizaciones.edificios.edificios import GML, huella, indice_local
from visualizaciones.edificios.fuentes import BIZKAIA, DGC, GIPUZKOA, NYC

METROS_PLANTA = 3.0
METODOS = {
    NYC: "Altura de cubierta de NYC OTI",
    GIPUZKOA: "Altura media de B5M (m)",
    BIZKAIA: "Altura estimada · plantas × 3 m",
    DGC: "Altura por parte · plantas × 3 m",
}


@dataclass
class Volumenes:
    alturas: dict[str, float] = field(default_factory=dict)
    partes: dict[str, list] = field(default_factory=dict)


def leer_volumenes(datos: Descarga, huellas: dict, epsg: int, avance=None) -> Volumenes:
    resultado = Volumenes()
    if datos.fuente == NYC:
        with closing(sqlite3.connect(indice_local(datos))) as db:
            resultado.alturas = {ident: h for ident, h in db.execute("SELECT id, metros FROM alturas_nyc") if ident in huellas}
        return resultado
    if datos.fuente == GIPUZKOA:
        with closing(b5m.abrir(datos.archivo)) as db:
            codigo = b5m.codigo_municipal(db, datos.municipio.nombre)
            filas = db.execute(
                """
                SELECT b5mcode, min(average_height), max(average_height)
                FROM GFA_DSET_BU WHERE codmuni = ? GROUP BY b5mcode
            """,
                (codigo,),
            )
            resultado.alturas = {
                i: a
                for i, a, b in filas
                if i in huellas
                and a == b
                and a is not None
                and math.isfinite(a)
                and a > 0
            }
        return resultado

    partes = datos.fuente == DGC
    sistemas = set()
    with zipfile.ZipFile(datos.archivo) as archivo:
        capas = [
            n
            for n in archivo.namelist()
            if (
                n.lower().endswith(".buildingpart.gml")
                if partes
                else capa_gml(n, BIZKAIA)
            )
        ]
        if len(capas) != 1:
            raise ValueError(
                "No se ha encontrado una capa única con el número de plantas."
            )
        with archivo.open(capas[0]) as contenido:
            total = archivo.getinfo(capas[0]).file_size
            umbral = 262144
            if avance:
                avance("alturas", 0, total)
            eventos = ET.iterparse(contenido, events=("start", "end"))
            _, raiz = next(eventos)
            etiqueta = "BuildingPart" if partes else "Building"
            for evento, nodo in eventos:
                if evento != "end" or nodo.tag.rsplit("}", 1)[-1] not in (
                    "featureMember",
                    "FeatureMember",
                ):
                    continue
                b = nodo.find("{*}" + etiqueta)
                if avance and contenido.tell() >= umbral:
                    leidos = contenido.tell()
                    avance("alturas", leidos, total)
                    umbral = leidos + 262144
                raiz.clear()
                if b is None:
                    continue
                ident = b.get(f"{GML}id", "")
                if partes:
                    ident = re.sub(r"_part\d+$", "", ident)
                if ident not in huellas:
                    continue
                plantas = (b.findtext("{*}numberOfFloorsAboveGround") or "").strip()
                if not plantas.isdecimal() or int(plantas) <= 0:
                    continue
                h = int(plantas) * METROS_PLANTA
                if partes:
                    referencias = {
                        n.attrib["srsName"] for n in b.iter() if "srsName" in n.attrib
                    }
                    if not referencias or any(
                        CRS.from_user_input(s).to_epsg() != epsg
                        for s in referencias - sistemas
                    ):
                        raise ValueError(
                            "Las partes y las huellas tienen proyecciones diferentes."
                        )
                    sistemas.update(referencias)
                    try:
                        geometria, _ = huella(b)
                        geometria = shapely.intersection(geometria, huellas[ident])
                    except (ValueError, shapely.errors.GEOSException):
                        continue
                    if geometria.area <= 0:
                        continue
                    resultado.partes.setdefault(ident, []).append((geometria, h))
                resultado.alturas[ident] = max(resultado.alturas.get(ident, 0), h)
            if avance:
                avance("alturas", total, total)
    return resultado
