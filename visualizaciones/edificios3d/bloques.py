"""Mallas indexadas por zona para ciudades grandes. Cada triángulo conserva su año."""
import base64
import gzip
from dataclasses import dataclass, replace

import numpy as np
import shapely

from visualizaciones.edificios.mapa import LIMITES
from .escena import crear


@dataclass
class EscenaPorBloques:
    bloques: list
    ancho: float


def empaquetar(vertices, anios):
    xy = vertices[:, :, :2]
    centro = (xy.min(axis=(0, 1)) + xy.max(axis=(0, 1))) * .5
    paso = max(.1, float(np.abs(xy - centro).max()) / 32760)
    n = len(vertices)
    # 16 bytes/vértice: XYZ, altura local, altura máxima, normal XYZ, época y relleno.
    paquete = np.zeros((n, 3, 8), dtype="<i2")
    paquete[:, :, :2] = np.rint((xy - centro) / paso)
    paquete[:, :, 2] = np.rint(vertices[:, :, -1] * 10)
    z = vertices[:, :, 2]
    paquete[:, :, 3] = np.rint(z * 10)
    paquete[:, :, 4] = np.rint(z.max(axis=1)[:, None] * 10)
    xyz = vertices[:, :, [0, 1, -1]]
    normales = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    normales /= np.maximum(np.linalg.norm(normales, axis=1, keepdims=True), 1e-12)
    bytes_ = paquete.view(np.int8).reshape(n, 3, 16)
    bytes_[:, :, 10:13] = np.rint(normales[:, None, :] * 127)
    # Los límites de época son exclusivos por la izquierda, igual que upperBound en Three.js.
    bytes_[:, :, 13] = np.searchsorted(LIMITES, anios, side="right")[:, None]
    unicos, primeros, indices = np.unique(paquete.reshape(-1, 8).view("V16").ravel(),
                                         return_index=True, return_inverse=True)
    # Orden de aparición para que los índices y coordenadas próximos se compriman juntos.
    orden = np.argsort(primeros)
    remap = np.empty_like(orden)
    remap[orden] = np.arange(len(orden))
    indices = remap[indices]
    unicos = unicos[orden]
    formato = "<u2" if len(unicos) <= 65536 else "<u4"
    an, cuentas = np.unique(anios, return_counts=True)
    ficha = dict(centro=centro.tolist(), paso=paso, puntos=len(unicos), anios=an.tolist(),
                 indices=(cuentas.cumsum()*3).tolist(), altura=float(z.max()))
    # Separar los planos de bytes y codificar diferencias es reversible, incluida la vuelta
    # modular de los índices sin signo. No modifica la precisión de las huellas.
    coords = unicos.view("<u2").reshape(-1, 8).copy()
    coords[1:] -= coords[:-1]
    ind = indices.astype(formato)
    ind[1:] -= ind[:-1]
    bloque = (coords.view(np.uint8).reshape(-1, 16).T.tobytes()
              + ind.view(np.uint8).reshape(len(ind), -1).T.tobytes())
    return ficha, base64.b64encode(gzip.compress(bloque, compresslevel=4, mtime=0)).decode()


def crear_bloques(vista, volumenes, fin, terreno, avance):
    a, b, c, d = vista.limites
    n = int(vista.anios.searchsorted(fin, side="right"))
    # Orden estable dentro de cada zona: el rango de índices visible crece por año.
    centros = shapely.centroid(vista.geometria[:n])
    x = np.floor(shapely.get_x(centros) / 1400).astype(int)
    y = np.floor(shapely.get_y(centros) / 1400).astype(int)
    celda = (x-x.min()) * (np.ptp(y)+1) + y-y.min()
    orden = np.argsort(celda, kind="stable")
    grupos = np.split(orden, np.flatnonzero(np.diff(celda[orden]))+1)
    bloques = []
    hechos = 0
    for grupo in grupos:
        v = replace(vista, ids=vista.ids[grupo], anios=vista.anios[grupo], geometria=vista.geometria[grupo])
        malla = crear(v, volumenes, fin, terreno)
        if len(malla.anios):
            bloques.append(empaquetar(malla.vertices, malla.anios))
        hechos += len(grupo)
        if avance:
            avance("malla", hechos, n)
    return EscenaPorBloques(bloques, c-a)
