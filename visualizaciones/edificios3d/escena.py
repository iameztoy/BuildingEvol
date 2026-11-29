"""Malla métrica compartida por Three.js, el explorador y la exportación."""

from dataclasses import dataclass
import numpy as np
import shapely

from atlas.terreno import Terreno
from visualizaciones.edificios.edificios import poligonos
from visualizaciones.edificios.mapa import Vista
from .alturas import Volumenes


@dataclass
class Escena:
    vertices: np.ndarray  # Este, norte, altura del edificio y, con relieve, cota local.
    anios: np.ndarray
    ancho: float


def crear(vista: Vista, volumenes: Volumenes, fin: int, terreno: Terreno | None = None, avance=None) -> Escena:
    oeste, sur, este, norte = vista.limites
    origen = np.array([(oeste + este) / 2, (sur + norte) / 2])
    vertices, anios = [], []

    def agregar(v, anio, plana=False):
        if terreno is not None:
            if plana:
                cotas = terreno.altura(v[:, :, 0], v[:, :, 1]) + .08
            else:
                h = v[:, :, 2]
                cotas = np.where(h > 0, base + h, pie)
            # Se conservan las alturas originales para el sombreado y las aristas.
            v = np.dstack((v, cotas))
        vertices.append(v.astype(np.float32))
        anios.append(np.full(len(v), anio, np.int16))

    def extruir(geom, h, anio):
        caras = poligonos(geom)
        if terreno is not None and h == 0:
            caras = (p for pol in poligonos(geom) for corte in terreno.facetas(pol) for p in poligonos(corte))
        for pol in caras:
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
            agregar(techo, anio, plana=h == 0)
            if h <= 0:
                continue
            for anillo in (pol.exterior, *pol.interiors):
                p = np.asarray(anillo.coords)[:, :2] - origen
                paredes = np.empty((len(p) - 1, 6, 3))
                paredes[:, :, :2] = np.stack(
                    (p[:-1], p[1:], p[1:], p[:-1], p[1:], p[:-1]), axis=1
                )
                paredes[:, :, 2] = [0, 0, h, 0, h, h]
                agregar(paredes.reshape(-1, 3, 3), anio)

    total = int(vista.anios.searchsorted(fin, side="right"))
    for i, (ident, anio, geom) in enumerate(zip(vista.ids, vista.anios, vista.geometria)):
        if anio > fin:
            break
        if avance and i % 64 == 0:
            avance("malla", i, total)
        if terreno is not None:
            base, pie = terreno.apoyo(geom, origen)
        partes = volumenes.partes.get(ident)
        if partes:
            for parte, h in partes:
                extruir(parte, h, anio)
            # La superficie sobre rasante sin una parte fechada y válida queda a nivel del suelo.
            resto = shapely.difference(geom, shapely.union_all([g for g, _ in partes]))
            extruir(resto, 0, anio)
        else:
            extruir(geom, volumenes.alturas.get(ident, 0), anio)
    if avance:
        avance("malla", total, total)
    return Escena(
        np.concatenate(vertices) if vertices else np.empty((0, 3, 4 if terreno is not None else 3), dtype=np.float32),
        np.concatenate(anios) if anios else np.empty(0, dtype=np.int16),
        este - oeste,
    )
