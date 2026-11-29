"""Año, gráficos y leyenda integrados en el mapa 2D mediante un degradado continuo."""
import numpy as np
from PIL import Image, ImageDraw

from atlas.estilo import fuente, rotulo, texto
from atlas.formato import dimensiones
from .cartografia import CREDITO, colores_base
from .mapa import ETIQUETAS, SeriesUrbanas, cifra, escala_legible, limites_acumulados, nota_recuentos

DISENO_INICIAL = "superpuesto"
DISENOS = (DISENO_INICIAL, "clasico")

TINTA = "#F2F3ED"
SUAVE = "#CCD7D9"
REGLA = "#768A91"
ACENTO = "#EFBB85"
LINEA_CURVA = "#FFE1AD"


def validar_diseno(diseno):
    if diseno not in DISENOS:
        raise ValueError("Elige un diseño de gráficos válido.")
    return diseno


def velo_lectura(tam: tuple[int, int], inicio_datos: int, unidad: float) -> Image.Image:
    """Funde los gráficos con el mapa. En panorámica el degradado se disipa también hacia la derecha."""
    ancho, alto = tam
    y = np.arange(alto)
    cabecera = np.interp(y, [87, 397 if ancho > alto else 507], [220, 0])
    pie = np.interp(y, [inicio_datos - 150*unidad, inicio_datos, inicio_datos + 220*unidad, alto-1],
                    [0, 100, 188, 248])
    if ancho > alto:
        lateral = np.interp(np.arange(ancho), [ancho*.48, ancho*.76], [1, 0])
        # La nota de ámbito en el extremo derecho necesita contraste incluso sobre la base mineral.
        nota = np.interp(y, [alto*.91, alto-1], [0, 170])
        alfa = np.maximum(np.maximum(cabecera, nota)[:, None], pie[:, None] * lateral)
    else:
        alfa = np.maximum(cabecera, pie)[:, None]
    capa = Image.new("RGBA", tam, (8, 15, 22))
    capa.putalpha(Image.fromarray(alfa.round().astype("uint8")).resize(tam))
    return capa


class Superposicion(SeriesUrbanas):
    def __init__(self, vista, nombre, edicion, inicio, fin, origen, acumulados, idioma, paleta, orientacion, *, censo=None):
        censo = censo or vista
        super().__init__(censo, edicion, inicio, fin, acumulados, idioma, paleta)
        self.tam = ancho, alto = dimensiones(orientacion)
        horizontal = orientacion == "horizontal"
        self.unidad = min(ancho / 1080, alto / 1370)
        s = self.px
        x = round(ancho * (.036 if horizontal else .058))
        r = x + round(.45 * ancho) if horizontal else ancho - x
        self.izq, self.der = x, r

        # Disponer de abajo arriba para recuperar espacio cuando no hay curva o hidrografía.
        pie = alto - round(.032 * alto)
        fuente_y = pie - s(51 if vista.fondo else 24)
        leyenda_y = fuente_y - s(104)
        eje_y = leyenda_y - s(45)
        suelo = eje_y - s(9)
        if acumulados is not None:
            self.inferior, self.superior = limites_acumulados(acumulados[0], acumulados[-1])
            self.curva_y = suelo - s(70)
            suelo = self.curva_y - s(42)
        self.techo = suelo - s(62)
        self.datos_y = self.techo - s(221)

        capa = velo_lectura(self.tam, self.datos_y, self.unidad)
        d = ImageDraw.Draw(capa)
        tr = self.tr
        margen = 54
        rotulo(d, margen, 68, tr("ATLAS URBANO"), SUAVE, 22)
        tam = 100 if horizontal else 130
        while fuente("fuerte", tam).getlength(nombre) > ancho - 2 * margen and tam > 12:
            tam -= 1
        texto(d, (margen - 3, 82), nombre, "fuerte", tam, TINTA)
        texto(d, (margen, 104 + tam), tr("Edificios por año de construcción"), "normal", 34, SUAVE)

        etiqueta = tr("Edificios del encuadre" if censo.detalle else "Edificios del distrito" if censo.inventario.distrito else "Edificios del municipio")
        texto(d, (r, self.datos_y + s(49)), etiqueta, "normal", s(24), SUAVE, "rt")
        intervalo = tr("Edificios por año") if self.paso == 1 else tr("Edificios por intervalo de hasta {n} años").format(n=self.paso)
        texto(d, (x, self.techo - s(30)), intervalo, "normal", s(22), SUAVE)
        texto(d, (r, self.techo - s(30)), tr("Máx.") + " " + cifra(max(self.alturas), idioma), "normal", s(22), SUAVE, "rt")
        if acumulados is not None:
            texto(d, (x, self.curva_y - s(30)), tr("Total acumulado"), "normal", s(22), SUAVE)
            limites = f"{cifra(self.inferior, idioma)} – {cifra(self.superior, idioma)}"
            texto(d, (r, self.curva_y - s(30)), limites, "numero", s(22), SUAVE, "rt")
        fin_etiqueta = f"{fin} · {tr('parcial')}" if self.parcial else str(fin)
        if inicio != fin:
            texto(d, (x, eje_y), str(inicio), "numero", s(22), SUAVE)
        texto(d, (r, eje_y), fin_etiqueta, "numero", s(22), SUAVE, "rt")

        rotulo(d, x, leyenda_y + s(15), tr("AÑO DE CONSTRUCCIÓN"), SUAVE, s(18))
        paso = (r - x) / len(ETIQUETAS)
        for i, (epoca, color) in enumerate(zip(ETIQUETAS, paleta.epocas)):
            px = x + round(i * paso)
            d.rectangle((px, leyenda_y + s(29), px + paso - s(12), leyenda_y + s(34)), fill=color)
            texto(d, (px, leyenda_y + s(44)), tr(epoca), "normal", s(22), TINTA)
        d.line((x, fuente_y - s(16), r, fuente_y - s(16)), fill="#53616A")
        texto(d, (x, fuente_y), f"{origen.credito} · {origen.producto} · {edicion[:7]}", "normal", s(20), SUAVE)
        if vista.fondo:
            _, agua = colores_base(vista.fondo.estilo, paleta.fondo_mapa)
            d.rectangle((x, fuente_y + s(30), x + s(22), fuente_y + s(41)), fill=agua, outline=SUAVE)
            texto(d, (x + s(32), fuente_y + s(27)), f"{tr('Agua')} · {CREDITO}", "normal", s(18), SUAVE)
        nota = nota_recuentos(censo.detalle, idioma, censo.inventario.distrito)
        if censo.detalle:
            nota += " · " + tr("Entorno atenuado")
        texto(d, (ancho - margen, alto - 32), nota, "normal", 19, SUAVE, "rt")
        self.capa = capa

    def px(self, longitud: float) -> int:
        return round(longitud * self.unidad)

    def componer(self, mapa, anio, *, portada=False, metros_pixel):
        imagen = mapa.copy()
        imagen.paste(self.capa, (0, 0), self.capa)
        d = ImageDraw.Draw(imagen)
        x, r, y = self.izq, self.der, self.datos_y
        s = self.px
        texto(d, (x, y), self.tr("Periodo" if portada else "Año de construcción"), "normal", s(24), SUAVE)
        fecha = f"{self.inicio}–{self.fin}" if portada else str(anio)
        texto(d, (x - s(2), y + s(40)), fecha, "numero", s(104 if portada else 142), TINTA)
        total = int(self.vista.anios.searchsorted(anio, side="right"))
        texto(d, (r, y + s(88)), cifra(total, self.idioma), "numero", s(71), ACENTO, "rt")
        suelo = self.techo + s(62)
        self.barras(d, anio, x, r, self.techo, suelo, pendiente="#45545B")
        unidad = (r - x) / (self.fin - self.inicio + 1)
        indice = anio - self.inicio
        marca = x + (indice + .5) * unidad
        d.line((marca, self.techo, marca, suelo), fill=LINEA_CURVA, width=s(2))
        if self.acumulados is not None:
            suelo = self.curva_y + s(70)
            d.line((x, suelo, r, suelo), fill=REGLA)
            puntos = [(x + (i + .5) * unidad, suelo - s(4) - (v - self.inferior) * s(62) / (self.superior - self.inferior))
                      for i, v in enumerate(self.acumulados[:indice + 1])]
            if len(puntos) > 1:
                d.line(puntos, fill=LINEA_CURVA, width=s(3), joint="curve")
            cx, cy = puntos[-1]
            radio = s(4)
            d.ellipse((cx-radio, cy-radio, cx+radio, cy+radio), fill=LINEA_CURVA)

        # Barra métrica y norte legibles también sobre la base mineral.
        distancia = escala_legible(123 * metros_pixel)
        largo = round(distancia / metros_pixel)
        x, y = self.tam[0] - 54, 37
        etiqueta = f"{distancia / 1000:g} km" if distancia >= 1000 else f"{distancia:g} m"
        texto(d, (x, y), etiqueta, "numero", 22, TINTA, "rt")
        izq = x - largo
        d.line((izq, y+32, x, y+32), fill=TINTA, width=3)
        for extremo in (izq, x):
            d.line((extremo, y+26, extremo, y+32), fill=TINTA, width=2)
        texto(d, (izq-15, y+33), "N", "fuerte", 22, TINTA, "rb")
        d.polygon(((izq-38, y+8), (izq-44, y+23), (izq-38, y+20), (izq-32, y+23)), fill=TINTA)
        return imagen
