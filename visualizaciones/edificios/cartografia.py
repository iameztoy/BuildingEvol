"""Hidrografía de OpenFreeMap en el mismo CRS métrico y encuadre que los edificios."""

from __future__ import annotations

import base64
import math
import re
import time
import zlib
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

import mapbox_vector_tile
import numpy as np
import requests
import shapely
from google.protobuf.message import DecodeError
from mapbox_vector_tile.Mapbox.vector_tile_pb2 import tile as Tile
from PIL import Image, ImageDraw
from pyproj import Transformer
from shapely.geometry import shape

from atlas.red import guardar_atomico, sesion
from .edificios import poligonos

if TYPE_CHECKING:
    from .mapa import Vista

Limites = tuple[float, float, float, float]

BASE_INICIAL = "oscuro"
BASES = {
    "oscuro": "Oscuro · agua negra",
    "mineral": "Mineral · agua azul",
    "clasico": "Oscuro clásico · sin agua",
}
CREDITO = "© OpenStreetMap · © OpenMapTiles · OpenFreeMap"
CATALOGO = "https://tiles.openfreemap.org/planet"
MUNDO = 2 * math.pi * 6378137  # lado de la matriz XYZ en Web Mercator, en metros
ERROR_AGUA = (
    "No se pudo cargar la hidrografía. Reintenta o elige el mapa oscuro clásico."
)


def validar_base(estilo: str) -> str:
    if not isinstance(estilo, str) or estilo not in BASES:
        raise ValueError("Elige un mapa base válido.")
    return estilo


def colores_base(estilo: str, fondo_paleta: str) -> tuple[str, str]:
    if estilo == "mineral":
        return "#8F998F", "#385E71"
    return fondo_paleta, "#060D13"


def edicion(cache: Path, cliente: requests.Session) -> str:
    """El índice se refresca a diario. Un índice guardado permite repetir vistas sin red."""
    indice = cache / "edicion.txt"
    guardada = indice.read_text(encoding="utf-8") if indice.is_file() else ""
    patron = r"[A-Za-z0-9_-]+"
    if re.fullmatch(patron, guardada) and time.time() - indice.stat().st_mtime < 86400:
        return guardada
    try:
        r = cliente.get(CATALOGO, timeout=(5, 15))
        r.raise_for_status()
        url = r.json()["tiles"][0]
        m = re.fullmatch(
            re.escape(CATALOGO + "/")
            + "("
            + patron
            + ")"
            + re.escape("/{z}/{x}/{y}.pbf"),
            url,
        )
        if not m:
            raise ValueError(ERROR_AGUA)
        guardar_atomico(indice, m[1].encode())
        return m[1]
    except (requests.RequestException, ValueError, KeyError, IndexError):
        if re.fullmatch(patron, guardada):
            return guardada
        raise RuntimeError(ERROR_AGUA) from None


def teselas(limites: Limites, epsg: int) -> tuple[int, list[tuple[int, int]]]:
    """Acota el número de teselas según el tamaño real del mapa, incluidos sus cuatro bordes."""
    oeste, sur, este, norte = Transformer.from_crs(
        epsg, 3857, always_xy=True, force_over=True
    ).transform_bounds(*limites)
    z = max(
        0, min(14, math.floor(math.log2(3 * MUNDO / max(este - oeste, norte - sur))))
    )
    lado = MUNDO / 2**z

    def indice(metros):
        return math.floor((MUNDO / 2 + metros) / lado)

    return z, [
        (x % 2**z, y)
        for x in range(indice(oeste), indice(este) + 1)
        for y in range(max(0, indice(-norte)), min(2**z - 1, indice(-sur)) + 1)
    ]


@dataclass
class DescargaAgua:
    cache: Path
    cliente: requests.Session
    version: str
    bytes_restantes: int = 50_000_000

    def leer(self, z: int, x: int, y: int) -> dict:
        ruta = self.cache / self.version / str(z) / str(x) / f"{y}.pbf.zlib"
        if ruta.is_file():
            try:
                return mapbox_vector_tile.decode(zlib.decompress(ruta.read_bytes()))
            except (zlib.error, DecodeError, ValueError, IndexError):
                pass
        with self.cliente.get(
            f"{CATALOGO}/{self.version}/{z}/{x}/{y}.pbf", stream=True, timeout=(5, 20)
        ) as r:
            r.raise_for_status()
            contenido = bytearray()
            for bloque in r.iter_content(65536):
                self.bytes_restantes -= len(bloque)
                if self.bytes_restantes < 0:
                    raise RuntimeError(ERROR_AGUA)
                contenido.extend(bloque)
            if not contenido and r.status_code != 204:
                raise ValueError(ERROR_AGUA)
        original, agua = Tile(), Tile()
        original.ParseFromString(bytes(contenido))
        if contenido and not original.layers:
            raise ValueError(ERROR_AGUA)
        for capa in original.layers:
            if capa.name in ("water", "waterway"):
                agua.layers.add().CopyFrom(capa)
        compacto = agua.SerializeToString()
        capas = mapbox_vector_tile.decode(compacto)
        guardar_atomico(ruta, zlib.compress(compacto))
        return capas


@dataclass
class Mascara:
    imagen: Image.Image
    limites: Limites
    zoom: int
    teselas: list[tuple[int, int]]

    def png(self) -> str:
        archivo = BytesIO()
        self.imagen.save(archivo, "PNG")
        return "data:image/png;base64," + base64.b64encode(archivo.getvalue()).decode()


def dibujar_mascara(
    limites: Limites, tam: tuple[int, int], geometrias: list
) -> Image.Image:
    oeste, sur, este, norte = limites
    imagen = Image.new("L", tam)
    pincel = ImageDraw.Draw(imagen)
    escala = np.array([tam[0] / (este - oeste), -tam[1] / (norte - sur)])

    def puntos(anillo):
        pixeles = (np.asarray(anillo.coords)[:, :2] - (oeste, norte)) * escala
        return list(map(tuple, np.rint(pixeles).astype(int).tolist()))

    # El contorno exterior ordena contenedores antes que lagos anidados, incluso en un anillo estrecho.
    union = shapely.union_all(geometrias)
    for pol in sorted(poligonos(union), key=lambda p: -p.envelope.area):
        pincel.polygon(puntos(pol.exterior), fill=255)
        for anillo in pol.interiors:
            pincel.polygon(puntos(anillo), fill=0)
    return imagen


def mascara(
    limites: Limites, epsg: int, tam: tuple[int, int], descarga: DescargaAgua, *, solo_mar: bool = False
) -> Mascara:
    z, indices = teselas(limites, epsg)
    lado = MUNDO / 2**z
    caja = shapely.box(*limites)
    a_local = Transformer.from_crs(3857, epsg, always_xy=True)
    formas = []
    for x, y in indices:
        capas = descarga.leer(z, x, y)
        for nombre, capa in capas.items():
            escala = lado / capa["extent"]
            oeste, sur = x * lado - MUNDO / 2, MUNDO / 2 - (y + 1) * lado

            # El decodificador entrega coordenadas con Y positiva hacia el norte.
            def proyectar(px, py):
                return a_local.transform(oeste + px * escala, sur + py * escala)

            for entidad in capa["features"]:
                p = entidad["properties"]
                if solo_mar and (nombre != "water" or p.get("class") != "ocean"):
                    continue
                if (
                    p.get("class") == "swimming_pool"
                    or p.get("brunnel") == "tunnel"
                    or p.get("intermittent") == 1
                ):
                    continue
                g = shapely.transform(
                    shape(entidad["geometry"]), proyectar, interleaved=False
                )
                if nombre == "waterway":
                    # Un eje fluvial sin márgenes tiene un ancho simbólico a escala de pantalla.
                    radio = (limites[2] - limites[0]) / tam[0] * 0.85
                    g = g.buffer(radio, quad_segs=2)
                elif not g.is_valid:
                    g = shapely.make_valid(g)
                if g.intersects(caja):
                    formas.append(g.intersection(caja))
    return Mascara(dibujar_mascara(limites, tam, formas), limites, z, indices)


def nivelar_mar(terreno, cache: Path) -> None:
    """Representa el océano a nivel del mar conservando las cotas negativas en tierra."""
    if terreno.cotas.min() >= 0:
        return
    cache = cache / "hidrografia"
    n = len(terreno.cotas)
    x0, y0, x1, y1 = terreno.limites
    # El primer píxel de dibujar_mascara coincide con el primer nodo de la malla.
    limites = (x0, y0 - terreno.paso, x1 + terreno.paso, y1)
    with sesion() as cliente:
        try:
            descarga = DescargaAgua(cache, cliente, edicion(cache, cliente))
            mar = mascara(limites, terreno.epsg, (n, n), descarga, solo_mar=True)
        except (requests.RequestException, RuntimeError, ValueError, DecodeError, shapely.GEOSException) as exc:
            raise RuntimeError("No se pudo obtener la costa para el relieve. Reintenta la descarga.") from exc
    terreno.cotas[np.asarray(mar.imagen) != 0] = 0
    terreno.costa = {"fuente": CATALOGO, "credito": CREDITO, "edicion": descarga.version,
                     "zoom": mar.zoom, "teselas_xy": mar.teselas}


@dataclass
class Fondo:
    estilo: str
    version: str
    capas: list[Mascara]

    def ficha(self) -> dict:
        return {
            "estilo": self.estilo,
            "fuente": CATALOGO,
            "edicion": self.version,
            "credito": CREDITO,
            "licencia_datos": "https://www.openstreetmap.org/copyright",
            "capas": [
                {"zoom": c.zoom, "teselas_xy": c.teselas, "bbox_m": c.limites}
                for c in self.capas
            ],
        }


def cargar_fondo(
    vista: Vista, estilo: str, cache: Path, *, perspectiva: bool = False, radio_minimo: float = 0,
    marco: tuple[Limites, tuple[int, int]] | None = None,
) -> Fondo | None:
    if validar_base(estilo) == "clasico":
        return None
    x0, y0, x1, y1 = vista.limites
    w, cx, cy = x1 - x0, (x1 + x0) / 2, (y1 + y0) / 2
    zonas = [marco or (vista.limites, (2160, 1700))]
    if perspectiva:
        # Detalle cerca de la cámara y un segundo nivel para el horizonte y las órbitas.
        radio_lejano = max(radio_minimo, min(12 * w, max(2 * w, 600_000)))
        zonas = [
            ((cx - r, cy - r, cx + r, cy + r), (px, px))
            for r, px in ((1.5 * w, 3072), (radio_lejano, 1536))
        ]
    cache = cache / "hidrografia"
    with sesion() as cliente:
        version = edicion(cache, cliente)
        descarga = DescargaAgua(cache, cliente, version)
        try:
            capas = [
                mascara(b, vista.inventario.epsg, tam, descarga) for b, tam in zonas
            ]
        except (
            requests.RequestException,
            DecodeError,
            ValueError,
            shapely.GEOSException,
        ) as exc:
            raise RuntimeError(ERROR_AGUA) from exc
    return Fondo(estilo, version, capas)
