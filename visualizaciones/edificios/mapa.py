"""Composición editorial de un Reel vertical. Todas las distancias están en metros."""
from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass

import numpy as np
import shapely
from PIL import Image, ImageColor, ImageDraw
from atlas.idiomas import traductor
from atlas.paletas import ATLAS, Paleta
from atlas.estilo import fuente, rotulo, texto
from pyproj import Transformer

from .cartografia import CREDITO, Fondo, cargar_fondo, colores_base
from .edificios import Inventario, poligonos
from .fuentes import DGC, NYC, Fuente

W, H = 1080, 1920
MAP_Y, MAP_H = 421, 850
AA = 2
PAPEL, TINTA, SUAVE = "#F3EEE3", "#202A2D", "#535D5B"
OCEANO, CUADRICULA = ATLAS.fondo_mapa, "#25363D"
ACENTO, REGLA = ATLAS.acento_papel, "#C4C0B4"
LIMITES = (1900, 1940, 1970, 2000)
ETIQUETAS = ("Antes de 1900", "1900–1939", "1940–1969", "1970–1999", "Desde 2000")
COLORES = ATLAS.epocas


def cifra(valor: int, idioma: str = "es") -> str:
    return f"{valor:,}" if idioma == "en" else f"{valor:,}".replace(",", ".")


def nota_recuentos(detalle: bool, idioma: str, distrito: bool = False) -> str:
    return traductor(idioma)("Recuentos del área seleccionada" if detalle else "Recuentos del distrito completo" if distrito else "Recuentos del municipio completo")


@dataclass
class Vista:
    inventario: Inventario
    geometria: np.ndarray
    anios: np.ndarray
    limites: tuple[float, float, float, float]
    centro_geo: tuple[float, float]
    detalle: bool
    sin_fecha: int
    ids: np.ndarray | None = None
    fondo: Fondo | None = None


AMBITOS = ("municipio", "encuadre")


def validar_ambito(ambito: str) -> str:
    if ambito not in AMBITOS:
        raise ValueError("Elige el municipio completo o el encuadre para las estadísticas.")
    return ambito


def vista_recuento(vista: Vista, ambito: str, municipio: Vista | None = None) -> Vista:
    """El ámbito se fija para todo el vídeo, independientemente de la posición de la cámara."""
    if validar_ambito(ambito) == "municipio" and vista.detalle:
        return municipio or encuadrar(vista.inventario, None, None)
    return vista


def encuadrar(inv: Inventario, centro: tuple[float, float] | None, ancho_km: float | None,
              *, permitir_vacia: bool = False, huellas_completas: bool = False,
              aspecto: float = W / MAP_H) -> Vista:
    bounds = shapely.total_bounds(inv.geometrias)
    cx, cy = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
    if centro:
        cx, cy = Transformer.from_crs(4326, inv.epsg, always_xy=True).transform(*centro)
    span = ancho_km * 1000 if ancho_km else max(bounds[2] - bounds[0], (bounds[3] - bounds[1]) * aspecto, 10) * 1.05
    alto = span / aspecto
    rect = (cx - span / 2, cy - alto / 2, cx + span / 2, cy + alto / 2)
    return encuadrar_limites(inv, rect, detalle=bool(centro or ancho_km),
                             permitir_vacia=permitir_vacia, huellas_completas=huellas_completas)


def encuadrar_limites(inv, rect, *, detalle=True, permitir_vacia=False, huellas_completas=False):
    """Selecciona las huellas por superficie en el rectángulo del CRS del inventario."""
    caja = shapely.box(*rect)
    candidatas = shapely.intersects(inv.geometrias, caja)
    originales = inv.geometrias[candidatas]
    recortadas = originales
    if detalle:
        recortadas = shapely.intersection(recortadas, caja)
    con_area = shapely.area(recortadas) > 0
    anios = inv.anios[candidatas][con_area]
    fechadas = anios > 0
    if not permitir_vacia and not np.any(fechadas):
        raise ValueError("No hay edificios fechados en el encuadre.")
    a, b, c, d = rect
    lonlat = Transformer.from_crs(inv.epsg, 4326, always_xy=True).transform((a+c)/2, (b+d)/2)
    geometrias = originales if huellas_completas else recortadas
    return Vista(inv, geometrias[con_area][fechadas], anios[fechadas], rect, lonlat,
                 detalle, int((~fechadas).sum()), inv.ids[candidatas][con_area][fechadas])


def escala_legible(max_metros: float) -> float:
    base = 10 ** math.floor(math.log10(max_metros))
    return max(paso * base for paso in (1, 2, 5) if paso * base <= max_metros)


def limites_del_plano(limites, tam):
    """Completa el fotograma alrededor del encuadre, a la misma escala en ambos ejes."""
    x0, y0, x1, y1 = limites
    if math.isclose((x1 - x0) / (y1 - y0), tam[0] / tam[1]):
        return limites
    escala = min(tam[0] / (x1 - x0), tam[1] / (y1 - y0))
    dx = max(0, tam[0] / escala - (x1 - x0))
    dy = max(0, tam[1] / escala - (y1 - y0))
    return x0 - dx / 2, y0 - dy / 2, x1 + dx / 2, y1 + dy / 2


def cargar_fondo_plano(vista, estilo, cache, tam):
    marco = limites_del_plano(vista.limites, tam), (tam[0] * AA, tam[1] * AA)
    return cargar_fondo(vista, estilo, cache, marco=marco)


class Plano:
    def __init__(self, vista: Vista, paleta: Paleta = ATLAS, tam=(W, MAP_H), *, censo: Vista | None = None):
        self.paleta = paleta
        self.vista = vista
        self.tam = tam
        self.limites = limites_del_plano(vista.limites, tam)
        x0, y0, x1, y1 = self.limites
        ancho, alto = tam
        self.escala = ancho / (x1 - x0)
        fondo = vista.fondo
        tierra, agua = colores_base(fondo.estilo if fondo else "clasico", paleta.fondo_mapa)
        self.imagen = Image.new("RGB", (ancho * AA, alto * AA), tierra)
        cuadricula = "#9CA59D" if fondo and fondo.estilo == "mineral" else CUADRICULA
        self.d = ImageDraw.Draw(self.imagen)
        self.siguiente = 0
        self.metros = escala_legible(210 / self.escala)
        for x in np.arange(math.ceil(x0 / self.metros) * self.metros, x1, self.metros):
            px = round((x - x0) * self.escala * AA)
            self.d.line((px, 0, px, alto * AA), fill=cuadricula, width=1)
        for y in np.arange(math.ceil(y0 / self.metros) * self.metros, y1, self.metros):
            py = round((y1 - y) * self.escala * AA)
            self.d.line((0, py, ancho * AA, py), fill=cuadricula, width=1)
        if fondo:
            capa = fondo.capas[0]
            a, b, c, e = capa.limites
            caja = tuple(round(v * self.escala * AA) for v in (a-x0, y1-e, c-x0, y1-b))
            mascara = capa.imagen
            medida = caja[2]-caja[0], caja[3]-caja[1]
            if mascara.size != medida:
                mascara = mascara.resize(medida, Image.Resampling.BILINEAR)
            self.imagen.paste(agua, caja, mascara)
        self.origen = np.array([x0, y1])
        self.factor = np.array([self.escala * AA, -self.escala * AA])
        self.geometrias, self.anios = vista.geometria, vista.anios
        self.contexto = None
        if censo is not None and censo.ids is not None and vista.detalle:
            inv = vista.inventario
            caja = shapely.box(*self.limites)
            indices = (inv.anios > 0) & shapely.intersects(inv.geometrias, caja)
            self.geometrias = shapely.intersection(inv.geometrias[indices], caja)
            self.anios = inv.anios[indices]
            self.contexto = ~np.isin(inv.ids[indices], censo.ids)
            base_rgb = ImageColor.getrgb(tierra)
            self.colores_contexto = [tuple(round(.48 * c + .52 * b) for c, b in zip(ImageColor.getrgb(color), base_rgb))
                                     for color in paleta.epocas]

    def puntos(self, ring) -> list[tuple[int, int]]:
        coords = np.rint((np.asarray(ring.coords)[:, :2] - self.origen) * self.factor).astype(int)
        return list(map(tuple, coords.tolist()))

    def dibujar(self, geom, color: str) -> None:
        for p in poligonos(geom):
            ext = self.puntos(p.exterior)
            if len(p.interiors) == 0:
                self.d.polygon(ext, fill=color)
                continue
            # Una máscara local mantiene visibles otros edificios dentro de un patio.
            xs, ys = zip(*ext)
            ox, oy = min(xs), min(ys)
            mask = Image.new("1", (max(xs) - ox + 1, max(ys) - oy + 1))
            pincel = ImageDraw.Draw(mask)
            pincel.polygon([(x - ox, y - oy) for x, y in ext], fill=1)
            for hueco in p.interiors:
                pincel.polygon([(x - ox, y - oy) for x, y in self.puntos(hueco)], fill=0)
            self.imagen.paste(color, (ox, oy, ox + mask.width, oy + mask.height), mask)

    def ventana_imagen(self, ventana):
        """Mantiene el punto elegido en el editor al añadir márgenes cartográficos."""
        if self.limites == self.vista.limites:
            return ventana
        izq, sup, der, inf = ventana
        a, b, c, d = self.vista.limites
        x0, y0, x1, y1 = self.limites
        cx = .5 + ((izq + der) / 2 - .5) * (c - a) / (x1 - x0)
        cy = .5 + ((sup + inf) / 2 - .5) * (d - b) / (y1 - y0)
        dx, dy = (der - izq) / 2, (inf - sup) / 2
        return cx - dx, cy - dy, cx + dx, cy + dy

    def avanzar(self, anio: int, ventana: tuple[float, ...] | None = None) -> Image.Image:
        fin = self.anios.searchsorted(anio, side="right")
        for i in range(self.siguiente, fin):
            tonos = self.colores_contexto if self.contexto is not None and self.contexto[i] else self.paleta.epocas
            self.dibujar(self.geometrias[i], tonos[bisect_right(LIMITES, self.anios[i])])
        self.siguiente = fin
        caja = None
        if ventana is not None:
            x0, y0, x1, y1 = self.ventana_imagen(ventana)
            ancho, alto = self.imagen.size
            caja = (x0 * ancho, y0 * alto, x1 * ancho, y1 * alto)
            if min(x0, y0) < 0 or max(x1, y1) > 1:
                return self.imagen.transform(self.tam, Image.Transform.EXTENT, caja,
                                             Image.Resampling.BICUBIC, fillcolor=self.imagen.getpixel((0, 0)))
        return self.imagen.resize(self.tam, Image.Resampling.LANCZOS, box=caja)


def localizador(d: ImageDraw.ImageDraw, vista: Vista, idioma: str = "es", paleta: Paleta = ATLAS) -> None:
    """Miniatura de las huellas municipales con el recuadro del mapa principal."""
    bounds = shapely.bounds(vista.inventario.geometrias)
    xs, ys = (bounds[:, 0] + bounds[:, 2]) / 2, (bounds[:, 1] + bounds[:, 3]) / 2
    x0, y0, x1, y1 = shapely.total_bounds(vista.inventario.geometrias)
    escala = min(144 / max(x1 - x0, 1), 103 / max(y1 - y0, 1))
    def pos(x, y):
        return 936 + (x - (x0 + x1) / 2) * escala, 230 - (y - (y0 + y1) / 2) * escala
    xx, yy = pos(xs, ys)
    coords = np.unique(np.column_stack((xx, yy)).astype(int), axis=0)
    d.point(list(map(tuple, coords.tolist())), fill="#718280")
    if vista.detalle:
        a, b, c, e = vista.limites
        izq, sup = pos(a, e)
        der, inf = pos(c, b)
        d.rectangle((max(861, izq), max(175, sup), min(1011, der), min(285, inf)), outline=paleta.acento_papel, width=2)
    texto(d, (936, 304), traductor(idioma)("DISTRITO" if vista.inventario.distrito else "MUNICIPIO"), "fuerte", 19, SUAVE, "mt")


def pie_mapa(d: ImageDraw.ImageDraw, vista: Vista, paleta: Paleta, idioma: str,
             aumento: float = 1, centro_geo: tuple[float, float] | None = None) -> None:
    tr = traductor(idioma)
    d.rectangle((0, MAP_Y + MAP_H, W, MAP_Y + MAP_H + 70), fill=paleta.fondo_mapa)
    y = MAP_Y + MAP_H + 35
    d.line((68, y-12, 68, y+11), fill=PAPEL, width=2)
    d.polygon(((68,y-16),(62,y-4),(74,y-4)), fill=PAPEL)
    texto(d, (84, y), "N", "fuerte", 22, PAPEL, "lm")
    escala = aumento * W / (vista.limites[2] - vista.limites[0])
    dist = escala_legible(210 / escala)
    ancho = round(dist * escala)
    d.line((135,y+4,135+ancho,y+4), fill=PAPEL, width=3)
    for x in (135, 135+ancho):
        d.line((x,y-4,x,y+5), fill=PAPEL, width=3)
    unidad = f"{dist/1000:g} km" if dist >= 1000 else f"{dist:g} m"
    texto(d, (151+ancho, y), unidad, "normal", 25, PAPEL, "lm")
    if vista.fondo:
        _, agua = colores_base(vista.fondo.estilo, paleta.fondo_mapa)
        d.rounded_rectangle((437, y-9, 461, y+8), radius=3, fill=agua, outline="#8E9DA1")
        texto(d, (470, y), tr("Agua"), "normal", 22, PAPEL, "lm")
    lon, lat = centro_geo or vista.centro_geo
    coords = f"{abs(lat):.3f}° {'N' if lat >= 0 else 'S'}   {abs(lon):.3f}° {'E' if lon >= 0 else ('W' if idioma == 'en' else 'O')}"
    texto(d, (1013, y), coords if idioma == "en" else coords.replace(".", ","), "normal", 25, "#BCCBCD", "rm")


def base(vista: Vista, nombre: str, edicion: str, origen: Fuente = DGC, *, acumulativo: bool = False, idioma: str = "es", paleta: Paleta = ATLAS, censo: Vista | None = None) -> Image.Image:
    tr = traductor(idioma)
    img = Image.new("RGB", (W, H), PAPEL)
    d = ImageDraw.Draw(img)
    # Marca de la serie inspirada en una manzana con patio.
    for dx, dy in ((0, 0), (19, 0), (0, 19), (19, 19)):
        x, y = 67 + dx, 104 + dy
        d.polygon([(x+4,y),(x+14,y),(x+17,y+3),(x+17,y+14),(x+14,y+17),(x+3,y+17),(x,y+14),(x,y+4)], fill=paleta.acento_papel)
    rotulo(d, 120, 131, tr("ATLAS URBANO"), TINTA, 28)
    texto(d, (1013, 115), tr("ESTADOS UNIDOS" if origen == NYC else "ESPAÑA"), "fuerte", 25, SUAVE, "rt")
    d.line((67, 157, 1013, 157), fill=REGLA, width=2)
    tam = 152
    while fuente("titulo", tam).getlength(nombre) > 765 and tam > 24:
        tam -= 1
    texto(d, (62, 313), nombre, "titulo", tam, TINTA, "ls")
    texto(d, (68, 343), tr("Edificios por año de construcción"), "cursiva", 53, paleta.acento_papel)
    localizador(d, vista, idioma, paleta)
    d.rectangle((0, MAP_Y, W, MAP_Y + MAP_H + 70), fill=paleta.fondo_mapa)
    pie_mapa(d, vista, paleta, idioma)
    rotulo(d, 575, 1374 if acumulativo else 1397, tr("EDIFICIOS FECHADOS"), tam=23)
    rotulo(d, 67, 1696, tr("AÑO DE CONSTRUCCIÓN"), tam=23)
    for i, (etiqueta, color) in enumerate(zip(ETIQUETAS, paleta.epocas)):
        x = 67 + i * 190
        d.rounded_rectangle((x, 1717, x+173, 1728), radius=3, fill=color, outline="#939A95", width=1)
        texto(d, (x, 1743), tr(etiqueta), "normal", 27)
    d.line((67, 1802, 1013, 1802), fill=REGLA, width=2)
    texto(d, (67, 1825), origen.credito, "normal", 25, SUAVE)
    texto(d, (1013, 1825), f"{origen.producto} · {edicion[:7]}", "normal", 25, SUAVE, "rt")
    texto(d, (67, 1865), f"{tr('Huellas actuales')} · {tr(origen.fecha)}", "normal", 22, SUAVE)
    texto(d, (1013, 1865), f"EPSG:{vista.inventario.epsg}", "normal", 22, SUAVE, "rt")
    if vista.fondo:
        texto(d, (67, 1895), CREDITO, "normal", 19, SUAVE)
    texto(d, (1013, 1895), nota_recuentos((censo or vista).detalle, idioma, vista.inventario.distrito), "normal", 19, SUAVE, "rt")
    return img


def serie_acumulada(anios: np.ndarray, inicio: int, fin: int) -> list[int]:
    """Total del inventario fechado hasta cada año, incluidos los anteriores al intervalo."""
    return anios.searchsorted(np.arange(inicio, fin + 1), side="right").tolist()


def anio_parcial(fin: int, edicion: str) -> bool:
    return len(edicion) >= 10 and str(fin) == edicion[:4] and edicion[5:10] < "12-31"


def limites_acumulados(primero: int, ultimo: int) -> tuple[int, int]:
    paso = int(escala_legible(max(1, (ultimo - primero) / 2)))
    inferior = primero // paso * paso
    superior = math.ceil(ultimo / paso) * paso
    if inferior == superior:
        return max(0, inferior - paso), superior + paso
    return inferior, superior


class SeriesUrbanas:
    def __init__(self, vista: Vista, edicion: str, inicio: int, fin: int,
                 acumulados: list[int] | None, idioma: str, paleta: Paleta):
        self.paleta = paleta
        self.idioma = idioma
        self.tr = traductor(idioma)
        self.vista, self.inicio, self.fin = vista, inicio, fin
        self.acumulados = acumulados
        self.parcial = anio_parcial(fin, edicion)
        # Histograma del periodo, con un máximo de 95 columnas para su lectura en móvil.
        self.paso = max(1, math.ceil((fin - inicio + 1) / 95))
        bordes = sorted({*range(inicio, fin + 1, self.paso), *(a for a in LIMITES if inicio < a <= fin), fin + 1})
        self.bins = list(zip(bordes[:-1], bordes[1:]))
        self.alturas = [int(vista.anios.searchsorted(b) - vista.anios.searchsorted(a)) for a, b in self.bins]

    def barras(self, d: ImageDraw.ImageDraw, anio: int, izquierda: int, derecha: int, techo: int, suelo: int, pendiente: str = "#D4D0C5") -> None:
        unidad = (derecha - izquierda) / (self.fin - self.inicio + 1)
        maximo = max(max(self.alturas), 1)
        for (a, b), n in zip(self.bins, self.alturas):
            x = izquierda + (a - self.inicio) * unidad
            dx = max(1, (b - a) * unidad - 2)
            h = (suelo - techo) * n / maximo
            color = self.paleta.epocas[bisect_right(LIMITES, a)]
            if n:
                d.rectangle((x, suelo-h, x+dx, suelo), fill=pendiente)
                activos = int(self.vista.anios.searchsorted(min(anio + 1, b)) - self.vista.anios.searchsorted(a))
                if activos > 0:
                    d.rectangle((x, suelo-h*activos/n, x+dx, suelo), fill=color)


class Lamina(SeriesUrbanas):
    def __init__(self, vista: Vista, nombre: str, edicion: str, inicio: int, fin: int, origen: Fuente = DGC,
                 acumulados: list[int] | None = None, idioma: str = "es", paleta: Paleta = ATLAS, *, censo: Vista | None = None):
        super().__init__(censo or vista, edicion, inicio, fin, acumulados, idioma, paleta)
        self.fondo = base(vista, nombre, edicion, origen, acumulativo=acumulados is not None, idioma=idioma, paleta=paleta, censo=censo)

    def componer(self, mapa: Image.Image, anio: int, portada: bool = False) -> Image.Image:
        img = self.fondo.copy()
        img.paste(mapa, (0, MAP_Y))
        d = ImageDraw.Draw(img)
        combinado = self.acumulados is not None
        rotulo(d, 67, 1374 if combinado else 1397, self.tr("PERIODO" if portada else "HASTA EL AÑO"), tam=23)
        base_y = 1431 if combinado else 1512
        tam_anio = 68 if combinado else (86 if portada else 124)
        texto(d, (63, base_y), f"{self.inicio}–{self.fin}" if portada else str(anio),
              "titulo", tam_anio, self.paleta.acento_papel, "ls")
        texto(d, (572, base_y), cifra(int(self.vista.anios.searchsorted(anio, side="right")), self.idioma),
              "numero", 73 if combinado else 103, TINTA, "ls")
        if combinado:
            self.graficos_combinados(d, anio)
        else:
            self.histograma(d, anio)
        return img

    def histograma(self, d: ImageDraw.ImageDraw, anio: int) -> None:
        self.barras(d, anio, 67, 1013, 1541, 1603)
        x = 67 + 946 * (anio - self.inicio) / max(1, self.fin - self.inicio)
        d.line((67, 1607, 1013, 1607), fill=REGLA, width=2)
        d.line((x, 1540, x, 1609), fill=self.paleta.acento_papel, width=2)
        d.polygon(((x-4,1538),(x+4,1538),(x,1544)), fill=self.paleta.acento_papel)
        texto(d, (67, 1621), str(self.inicio), "normal", 24, SUAVE)
        intervalo = self.tr("Edificios por año") if self.paso == 1 else self.tr("Edificios por periodo de {n} años").format(n=self.paso)
        texto(d, (540, 1621), intervalo,
              "normal", 24, SUAVE, "mt")
        texto(d, (1013, 1621), str(self.fin), "normal", 24, SUAVE, "rt")

    def graficos_combinados(self, d: ImageDraw.ImageDraw, anio: int) -> None:
        """Barras por periodo y totales al cierre de cada año, con un eje temporal común."""
        totales = self.acumulados
        izquierda, derecha = 298, 1013
        unidad = (derecha - izquierda) / len(totales)
        def x(i: int) -> float:
            return izquierda + (i + 0.5) * unidad

        texto(d, (67, 1451), self.tr("Edificios"), "fuerte", 28)
        intervalo = self.tr("por año") if self.paso == 1 else self.tr("en 1–{n} años").format(n=self.paso)
        texto(d, (67, 1482), intervalo, "normal", 24, SUAVE)
        techo, suelo = 1453, 1505
        max_barras = max(1, max(self.alturas))
        for valor, y in [(max_barras, techo), (0, suelo)]:
            texto(d, (izquierda - 12, y), cifra(valor, self.idioma), "numero", 25, SUAVE, "rm")
            d.line((izquierda, y, derecha, y), fill=REGLA, width=1)
        self.barras(d, anio, izquierda, derecha, techo, suelo)

        techo, suelo = 1535, 1633
        texto(d, (67, 1552), "Total", "fuerte", 28)
        texto(d, (67, 1584), self.tr("acumulado"), "normal", 25, SUAVE)
        inferior, superior = limites_acumulados(totales[0], totales[-1])
        for valor, y in [(superior, techo), (inferior, suelo)]:
            texto(d, (izquierda - 12, y), cifra(valor, self.idioma), "numero", 25, SUAVE, "rm")
            d.line((izquierda, y, derecha, y), fill=REGLA, width=2)
        puntos = [(x(i), suelo - (v - inferior) * (suelo - techo) / (superior - inferior))
                  for i, v in enumerate(totales[:anio - self.inicio + 1])]
        if len(puntos) > 1:
            d.line(puntos, fill=self.paleta.acento_papel, width=5, joint="curve")
        cx, cy = puntos[-1]
        d.ellipse((cx-6, cy-6, cx+6, cy+6), fill=self.paleta.acento_papel)

        # Los puntos representan totales a fin de año, alineados con el centro de su barra anual.
        rotulo_fin = f"{self.fin} {self.tr('parcial')}" if self.parcial else str(self.fin)
        if self.inicio == self.fin:
            texto(d, (x(0), 1647), rotulo_fin, "normal", 25, SUAVE, "mt")
        else:
            texto(d, (x(0), 1647), str(self.inicio), "normal", 25, SUAVE, "mt")
            x_final = x(len(totales) - 1)
            ancla = "rt" if x_final + fuente("normal", 25).getlength(rotulo_fin) / 2 > W - 15 else "mt"
            texto(d, (x_final, 1647), rotulo_fin, "normal", 25, SUAVE, ancla)
            if len(totales) >= 5:
                i = (len(totales) - 1) // 2
                texto(d, (x(i), 1647), str(self.inicio + i), "normal", 24, SUAVE, "mt")
