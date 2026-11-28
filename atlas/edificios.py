"""Acceso compatible con la primera versión de Atlas urbano."""

from visualizaciones.edificios.edificios import (
    GML,
    CACHE_VERSION,
    poligonos,
    anillo,
    huella,
    construir_cache,
    Inventario,
    cargar,
)

__all__ = [
    "GML",
    "CACHE_VERSION",
    "poligonos",
    "anillo",
    "huella",
    "construir_cache",
    "Inventario",
    "cargar",
]
