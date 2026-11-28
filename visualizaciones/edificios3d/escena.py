"""Malla métrica compartida por Three.js, el explorador y la exportación."""

from dataclasses import dataclass
import numpy as np
import shapely

from visualizaciones.edificios.edificios import poligonos
from visualizaciones.edificios.mapa import LIMITES, Vista
from .alturas import Volumenes

COLORES = ("#C77C50", "#E4A56E", "#D6C7A3", "#8BB4C3", "#70CCB7")
GRIS = "#64727C"


@dataclass
class Escena:
    vertices: np.ndarray  # (triángulos, 3, 3), este/norte/altura en metros locales
    materiales: np.ndarray  # índice de época por triángulo; 5 = sin altura
    anios: np.ndarray
    ancho: float


def crear(
    vista: Vista, volumenes: Volumenes, fin: int, seleccion: set | None = None
) -> Escena:
    oeste, sur, este, norte = vista.limites
    origen = np.array([(oeste + este) / 2, (sur + norte) / 2])
    vertices, materiales, anios = [], [], []

    def agregar(v, material, anio):
        vertices.append(v.astype(np.float32))
        materiales.append(np.full(len(v), material, np.uint8))
        anios.append(np.full(len(v), anio, np.int16))

    def extruir(geom, h, anio, contexto):
        material = np.searchsorted(LIMITES, anio, side="right") if h else 5
        if contexto:
            material = 6
        for pol in poligonos(geom):
            pol = shapely.orient_polygons(pol)
            techos = shapely.get_parts(shapely.constrained_delaunay_triangles(pol))
            xy = shapely.get_coordinates(techos).reshape(-1, 4, 2)[:, :3] - origen
            if not len(xy):
                continue
            # Las normales de las cubiertas deben mirar hacia arriba.
            u, v = xy[:, 1] - xy[:, 0], xy[:, 2] - xy[:, 0]
            invertir = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0] < 0
            xy[invertir] = xy[invertir, ::-1]
            techo = np.empty((*xy.shape[:2], 3))
            techo[:, :, :2], techo[:, :, 2] = xy, h
            agregar(techo, material, anio)
            if h <= 0:
                continue
            for anillo in (pol.exterior, *pol.interiors):
                p = np.asarray(anillo.coords)[:, :2] - origen
                paredes = np.empty((len(p) - 1, 6, 3))
                paredes[:, :, :2] = np.stack(
                    (p[:-1], p[1:], p[1:], p[:-1], p[1:], p[:-1]), axis=1
                )
                paredes[:, :, 2] = [0, 0, h, 0, h, h]
                agregar(paredes.reshape(-1, 3, 3), material, anio)

    for ident, anio, geom in zip(vista.ids, vista.anios, vista.geometria):
        if anio > fin:
            break
        contexto = seleccion is not None and ident not in seleccion
        partes = volumenes.partes.get(ident)
        if partes:
            for parte, h in partes:
                extruir(parte, h, anio, contexto)
            # La superficie sobre rasante sin una parte fechada y válida queda a nivel del suelo.
            resto = shapely.difference(geom, shapely.union_all([g for g, _ in partes]))
            extruir(resto, 0, anio, contexto)
        else:
            extruir(geom, volumenes.alturas.get(ident, 0), anio, contexto)
    return Escena(
        np.concatenate(vertices),
        np.concatenate(materiales),
        np.concatenate(anios),
        este - oeste,
    )
