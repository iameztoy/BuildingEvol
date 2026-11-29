"""Encuadres del doble cierre. La serie siempre usa el inventario municipal entero."""

import json
import logging
from dataclasses import replace
from pathlib import Path

import numpy as np
import requests
import shapely
from pyproj import Transformer

from atlas.municipios import GEOCODER, localizar
from atlas.red import guardar_atomico, sesion
from .fuentes import BIZKAIA, DGC, GIPUZKOA, NYC
from .nyc import LIMITE
from .mapa import Vista, encuadrar


def _limite_oficial(datos, epsg, cache):
    municipal = datos.municipio
    if datos.fuente not in (DGC, BIZKAIA, GIPUZKOA, NYC):
        return None
    origen = "nyc" if datos.fuente == NYC else "catastro" if datos.fuente == DGC else "ine"
    ruta = cache / "limites-municipales" / f"{origen}-{municipal.codigo}-{epsg}.json"
    try:
        if ruta.is_file():
            ficha = json.loads(ruta.read_text(encoding="utf-8"))
            b = ficha["bbox_m"]
            if len(b) == 4 and np.isfinite(b).all() and b[0] < b[2] and b[1] < b[3]:
                return ficha
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        with sesion() as cliente:
            # El identificador de Catastro puede diferir del código INE de CartoCiudad.
            codigo = municipal.codigo
            if datos.fuente == NYC:
                numero = int(codigo[-1])
                params = {"$where": f"borocode='{numero}'"} if numero else {}
                r = cliente.get(LIMITE, params=params, timeout=(8, 30))
                r.raise_for_status()
                rasgos = r.json()["features"]
                esperados = {str(numero)} if numero else set("12345")
                if {f["properties"]["borocode"] for f in rasgos} != esperados:
                    raise ValueError("Faltan límites oficiales del distrito de Nueva York")
                g = shapely.union_all([shapely.geometry.shape(f["geometry"]) for f in rasgos])
            else:
                if datos.fuente == DGC:
                    codigo = localizar(municipal.nombre, cliente).ine
                r = cliente.get(
                    f"{GEOCODER}/find",
                    params={"id": str(int(codigo)), "type": "Municipio", "geom": "true"},
                    timeout=(5, 15),
                )
                r.raise_for_status()
                d = r.json()
                if (
                    not isinstance(d, dict)
                    or str(d.get("id")).zfill(5) != codigo
                    or d.get("type") != "Municipio"
                ):
                    raise ValueError("El identificador municipal no coincide")
                g = shapely.from_wkt(d["geom"])
            if (
                g is None
                or g.is_empty
                or g.geom_type not in ("Polygon", "MultiPolygon")
            ):
                raise ValueError("Falta el polígono del término municipal")
            proyectar = Transformer.from_crs(4326, epsg, always_xy=True).transform
            bbox = shapely.transform(g, proyectar, interleaved=False).bounds
            if not np.isfinite(bbox).all():
                raise ValueError("Límites geográficos inválidos")
            ficha = {
                "fuente": "NYC Department of City Planning · Borough Boundaries" if datos.fuente == NYC else "CartoCiudad · IGN",
                "url": r.url,
                ("distrito_nyc" if datos.fuente == NYC else "ine"): codigo,
                "bbox_m": bbox,
            }
        guardar_atomico(ruta, json.dumps(ficha, ensure_ascii=False).encode())
        return ficha
    except (
        requests.RequestException,
        ValueError,
        TypeError,
        KeyError,
        OSError,
        shapely.GEOSException,
    ) as exc:
        logging.info("Límite territorial: %s", exc)
        return None


def vistas_municipales(datos, seleccion: Vista, cache: Path):
    inv = seleccion.inventario
    ciudad = encuadrar(inv, None, None)
    x0, y0, x1, y1 = ciudad.limites
    aspecto = (y1 - y0) / (x1 - x0)
    oficial = _limite_oficial(datos, inv.epsg, cache)
    if oficial:
        a, b, c, d = oficial["bbox_m"]
        if a > x1 or c < x0 or b > y1 or d < y0:
            oficial = None
        else:
            x0, y0, x1, y1 = min(x0, a), min(y0, b), max(x1, c), max(y1, d)
    ancho = max(x1 - x0, (y1 - y0) / aspecto) * (1.04 if oficial else 1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    alto = ancho * aspecto
    lonlat = Transformer.from_crs(inv.epsg, 4326, always_xy=True).transform(cx, cy)
    ciudad = replace(
        ciudad,
        limites=(cx - ancho / 2, cy - alto / 2, cx + ancho / 2, cy + alto / 2),
        centro_geo=lonlat,
    )
    # Con el municipio entero como partida, crear un primer plano central diferenciado.
    if not seleccion.detalle or seleccion.limites[2] - seleccion.limites[0] >= ancho:
        seleccion = encuadrar(
            inv,
            seleccion.centro_geo,
            min(ancho, seleccion.limites[2] - seleccion.limites[0]) / 2000,
            permitir_vacia=True,
        )
    return seleccion, ciudad, oficial or {"fuente": "inventario_municipal"}


def rectangulo_relativo(limites, marco):
    x0, y0, x1, y1 = marco
    a, b, c, d = limites
    return (
        (a - x0) / (x1 - x0),
        (y1 - d) / (y1 - y0),
        (c - x0) / (x1 - x0),
        (y1 - b) / (y1 - y0),
    )
