"""Referencia municipal y recortes en la misma proyección que el vídeo."""
import base64
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from atlas.paletas import ATLAS, Paleta
from pyproj import Transformer

from .cartografia import CREDITO
from .catalogo import Descarga, adquirir
from .edificios import cargar
from .mapa import ETIQUETAS, MAP_H, W, Plano, Vista, encuadrar


# El navegador recibe imágenes, incluso cuando el municipio tiene miles de polígonos.
inventario = lru_cache(maxsize=1)(cargar)


@dataclass(frozen=True)
class Zona:
    datos: Descarga
    centro: tuple[float, float]
    ancho_km: float


@dataclass(frozen=True)
class Referencia:
    consulta: str
    datos: Descarga
    limites: tuple[float, float, float, float]
    epsg: int

    def zona(self, camara: dict) -> Zona:
        if not isinstance(camara, dict):
            raise ValueError("El encuadre del mapa es inválido.")
        x, y, zoom = (camara.get(k) for k in ("x", "y", "zoom"))
        if any(type(v) not in (int, float) for v in (x, y, zoom)):
            raise ValueError("El centro y el zoom deben ser numéricos.")
        oeste, sur, este, norte = self.limites
        ancho = (este - oeste) / 1000
        if not 1 <= zoom <= max(1, ancho / 0.05) * (1 + 1e-12):
            raise ValueError("El zoom excede los límites de este municipio.")
        margen = 0.5 / zoom - 1e-10
        if not all(margen <= v <= 1 - margen for v in (x, y)):
            raise ValueError("El encuadre está fuera del mapa municipal.")
        centro = Transformer.from_crs(self.epsg, 4326, always_xy=True).transform(
            oeste + (este - oeste) * x, norte - (norte - sur) * y
        )
        return Zona(self.datos, centro, max(0.05, ancho / zoom))


def preparar(ciudad: str, cache: Path) -> tuple[Referencia, Vista]:
    datos = adquirir(ciudad, cache)
    inv = inventario(datos)
    vista = encuadrar(inv, None, None)
    return Referencia(ciudad, datos, vista.limites, inv.epsg), vista


def miniatura(vista: Vista, paleta: Paleta = ATLAS, *, hasta: int = 9999, tam=(W, MAP_H), censo=None) -> dict:
    imagen = Plano(vista, paleta, tam, censo=censo).avanzar(hasta)
    memoria = BytesIO()
    imagen.save(memoria, format="PNG", compress_level=2)
    return {
        "imagen": "data:image/png;base64," + base64.b64encode(memoria.getvalue()).decode("ascii"),
        "fechados": int(vista.anios.searchsorted(hasta, side="right")),
        "limites": vista.limites,
        "creditoAgua": CREDITO if vista.fondo else None,
        "leyenda": dict(zip(ETIQUETAS, paleta.epocas)),
    }


def vista_zona(zona: Zona) -> Vista:
    return encuadrar(inventario(zona.datos), zona.centro, zona.ancho_km, permitir_vacia=True)
