"""Relieve mundial en una cuadrícula métrica local, a partir de teselas Terrarium."""

import base64
import gzip
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
import requests
import shapely
from PIL import Image
from pyproj import CRS, Transformer

from .red import guardar_atomico, sesion

URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium"
FUENTE = "https://registry.opendata.aws/terrain-tiles/"
ATRIBUCION = "https://github.com/tilezen/joerd/blob/master/docs/attribution.md"
CREDITOS = Path(__file__).with_name("creditos-terreno.txt")
ERROR = "No se pudo obtener el relieve. Reintenta la descarga o desactiva el relieve del terreno."
SIN_COBERTURA = "No hay cobertura de relieve para este encuadre."
NODOS = 257
MAX_TESELAS = 9


def decodificar(png: bytes) -> np.ndarray:
    with Image.open(BytesIO(png)) as im:
        if (
            im.format != "PNG"
            or im.size != (256, 256)
            or im.mode not in ("RGB", "RGBA", "P")
        ):
            raise ValueError("Tesela Terrarium inválida")
        rgba = np.asarray(im.convert("RGBA"))
    rgb = rgba.astype(np.float32)
    cotas = rgb[:, :, 0] * 256 + rgb[:, :, 1] + rgb[:, :, 2] / 256 - 32768
    cotas[(rgba[:, :, 3] == 0) | (cotas == -32768)] = np.nan
    return cotas


def leer_tesela(
    z: int, x: int, y: int, cache: Path, cliente: requests.Session
) -> tuple[np.ndarray, int]:
    ruta = cache / "terrarium" / str(z) / str(x) / f"{y}.png"
    if ruta.is_file():
        try:
            contenido = ruta.read_bytes()
            return decodificar(contenido), len(contenido)
        except (ValueError, OSError):
            pass
    with cliente.get(
        f"{URL}/{z}/{x}/{y}.png", stream=True, timeout=(5, 20)
    ) as respuesta:
        respuesta.raise_for_status()
        contenido = bytearray()
        for bloque in respuesta.iter_content(65536):
            contenido.extend(bloque)
            if len(contenido) > 400_000:
                raise ValueError("Tesela Terrarium inválida")
    cotas = decodificar(contenido)
    guardar_atomico(ruta, contenido)
    return cotas, len(contenido)


@dataclass
class Terreno:
    cotas: np.ndarray  # Norte arriba; cotas absolutas en medias unidades de metro.
    limites: tuple[float, float, float, float]
    epsg: int
    zoom: int
    teselas: list[tuple[int, int]]
    volumen: int
    costa: dict | None = None

    @property
    def ancho(self) -> float:
        return self.limites[2] - self.limites[0]

    @property
    def paso(self) -> float:
        return self.ancho / (len(self.cotas) - 1)

    @property
    def referencia(self) -> float:
        medio = len(self.cotas) // 2
        return self.cotas[medio, medio] / 2

    def altura(self, x, y) -> np.ndarray:
        """Interpolación sobre los mismos triángulos que dibuja PlaneGeometry en WebGL."""
        ultimo = len(self.cotas) - 1
        u = np.clip((x + self.ancho / 2) / self.paso, 0, ultimo)
        v = np.clip((self.ancho / 2 - y) / self.paso, 0, ultimo)
        i = np.minimum(u.astype(int), ultimo - 1)
        j = np.minimum(v.astype(int), ultimo - 1)
        fx, fy = u - i, v - j
        a, b = self.cotas[j, i], self.cotas[j, i + 1]
        c, d = self.cotas[j + 1, i], self.cotas[j + 1, i + 1]
        return (
            np.where(
                fx + fy <= 1,
                a * (1 - fx - fy) + b * fx + c * fy,
                d * (fx + fy - 1) + b * (1 - fy) + c * (1 - fx),
            )
            / 2
            - self.referencia
        )

    def celdas(self, geom) -> tuple[range, range]:
        x0, y0, x1, y1 = geom.bounds
        oeste, _, _, norte = self.limites
        ultimo = len(self.cotas) - 2

        def indices(a, b):
            return range(
                max(0, min(ultimo, math.floor(a))),
                max(0, min(ultimo, math.floor(b))) + 1,
            )

        return indices((x0 - oeste) / self.paso, (x1 - oeste) / self.paso), indices(
            (norte - y1) / self.paso, (norte - y0) / self.paso
        )

    def apoyo(self, geom, origen: np.ndarray) -> tuple[float, float]:
        """Cubierta horizontal común a las partes y cimiento hasta debajo de la pendiente."""
        xy = shapely.get_coordinates(geom) - origen
        base = float(np.max(self.altura(xy[:, 0], xy[:, 1])))
        cols, filas = self.celdas(geom)
        i, j = cols.start, filas.start
        nodos = self.cotas[j : filas.stop + 1, i : cols.stop + 1]
        pie = float(nodos.min()) / 2 - self.referencia - 0.3
        if nodos.size > 4:
            xx, yy = np.meshgrid(
                self.limites[0] + np.arange(i, cols.stop + 1) * self.paso,
                self.limites[3] - np.arange(j, filas.stop + 1) * self.paso,
            )
            interior = nodos[shapely.intersects_xy(geom, xx, yy)]
            if interior.size:
                base = max(base, float(interior.max()) / 2 - self.referencia)
        return base, pie

    def facetas(self, pol):
        """Recorta una huella sin altura por las caras del suelo para que siga sus pendientes."""
        cols, filas = self.celdas(pol)
        x0, y0, x1, y1 = pol.bounds
        oeste, sur, este, norte = self.limites

        def intervalos(inicio, fin, indices, minimo, maximo):
            if minimo < inicio:
                yield minimo, inicio
            for i in indices:
                yield inicio + i * self.paso, inicio + (i + 1) * self.paso
            if maximo > fin:
                yield fin, maximo

        # Las huellas completas pueden alcanzar el anillo exterior de la malla.
        columnas = list(intervalos(oeste, este, cols, x0, x1))
        for v0, v1 in intervalos(-norte, -sur, filas, -y1, -y0):
            for x_izq, x_der in columnas:
                for tri in (
                    ((x_izq, -v0), (x_izq, -v1), (x_der, -v0)),
                    ((x_der, -v1), (x_der, -v0), (x_izq, -v1)),
                ):
                    cara = shapely.Polygon(tri)
                    if cara.covers(pol):
                        yield pol
                        return
                    if cara.intersects(pol):
                        yield shapely.intersection(pol, cara)

    def visor(self) -> dict:
        paquete = gzip.compress(self.cotas.astype("<i2").tobytes(), mtime=0)
        return {
            "ancho": self.ancho,
            "n": len(self.cotas),
            "cotas": base64.b64encode(paquete).decode(),
            "atribucion": ATRIBUCION,
        }

    def ficha(self) -> dict:
        return {
            "fuente": FUENTE,
            "proveedor": "Mapzen Terrain Tiles",
            "atribucion": ATRIBUCION,
            "url_xyz": URL + "/{z}/{x}/{y}.png",
            "zoom_xyz": self.zoom,
            "teselas_xy": self.teselas,
            "bytes_teselas_png": self.volumen,
            "crs": f"EPSG:{self.epsg}",
            "bbox_m": self.limites,
            "nodos_por_eje": len(self.cotas),
            "paso_m": self.ancho / (len(self.cotas) - 1),
            "cota_min_m": float(self.cotas.min()) / 2,
            "cota_max_m": float(self.cotas.max()) / 2,
            "exageracion_vertical": 1,
            "costa": self.costa,
            "acceso_utc": datetime.now(timezone.utc).isoformat(),
            "sha256_malla_i16_le": sha256(
                self.cotas.astype("<i2").tobytes()
            ).hexdigest(),
            "creditos": CREDITOS.read_text(encoding="utf-8"),
        }


def cargar_terreno(
    limites: tuple[float, float, float, float], epsg: int, cache: Path, *, ancho_minimo: float = 0
) -> Terreno:
    """Obtiene la zona y su horizonte en cualquier CRS proyectado en metros."""
    crs = CRS.from_epsg(epsg)
    if not crs.is_projected or any(
        e.unit_conversion_factor != 1 for e in crs.axis_info[:2]
    ):
        raise ValueError("El relieve necesita una proyección local en metros.")
    x0, y0, x1, y1 = limites
    if not all(map(math.isfinite, limites)) or not (x0 < x1 and y0 < y1):
        raise ValueError("El encuadre del mapa es inválido.")
    lado = max(8 * max(x1 - x0, y1 - y0), 1600, ancho_minimo)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    oeste, sur, este, norte = cx - lado / 2, cy - lado / 2, cx + lado / 2, cy + lado / 2
    x, y = np.meshgrid(np.linspace(oeste, este, NODOS), np.linspace(norte, sur, NODOS))
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x, y)
    if (
        not np.isfinite(lon).all()
        or not np.isfinite(lat).all()
        or np.abs(lat).max() > 85.05112878
    ):
        raise ValueError(SIN_COBERTURA)
    # Mantener contiguas las muestras a ambos lados del antimeridiano.
    u = np.unwrap(np.unwrap((lon + 180) / 360, period=1, axis=1), period=1, axis=0)
    v = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2
    span = max(float(np.ptp(u)), float(np.ptp(v)))
    z = max(0, min(13, math.floor(math.log2(2 / span))))
    while True:
        n = 2**z
        px = u * (256 * n) - 0.5
        py = np.clip(v * (256 * n) - 0.5, 0, 256 * n - 1.000001)
        ix, iy = np.floor(px).astype(int), np.floor(py).astype(int)
        izq, der = ix.min() // 256, (ix.max() + 1) // 256
        sup, inf = iy.min() // 256, (iy.max() + 1) // 256
        if (der - izq + 1) * (inf - sup + 1) <= MAX_TESELAS or z == 0:
            break
        z -= 1
    mosaico = np.empty(((inf - sup + 1) * 256, (der - izq + 1) * 256), np.float32)
    teselas, volumen = [], 0
    with sesion() as cliente:
        try:
            for fila in range(sup, inf + 1):
                for columna in range(izq, der + 1):
                    tx = columna % n
                    tile, tam = leer_tesela(z, tx, fila, cache, cliente)
                    i, j = (fila - sup) * 256, (columna - izq) * 256
                    mosaico[i : i + 256, j : j + 256] = tile
                    teselas.append((tx, fila))
                    volumen += tam
        except (requests.RequestException, OSError, ValueError) as exc:
            raise RuntimeError(ERROR) from exc
    fx, fy = px - ix, py - iy
    i, j = iy - sup * 256, ix - izq * 256
    alturas = (1 - fy) * ((1 - fx) * mosaico[i, j] + fx * mosaico[i, j + 1]) + fy * (
        (1 - fx) * mosaico[i + 1, j] + fx * mosaico[i + 1, j + 1]
    )
    if not np.isfinite(alturas).all() or np.abs(alturas).max() >= 16384:
        raise ValueError(SIN_COBERTURA)
    return Terreno(
        np.rint(2 * alturas).astype(np.int16),
        (oeste, sur, este, norte),
        epsg,
        z,
        teselas,
        volumen,
    )
