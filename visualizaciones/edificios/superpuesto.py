"""Gráficos y cartelas translúcidos sobre la cartografía 2D a pantalla completa."""
from PIL import Image, ImageDraw

from atlas.estilo import fuente, rotulo, texto
from atlas.formato import dimensiones
from .cartografia import CREDITO, colores_base
from .mapa import ETIQUETAS, SeriesUrbanas, cifra, escala_legible, limites_acumulados, nota_recuentos

DISENO_INICIAL = "superpuesto"
DISENOS = (DISENO_INICIAL, "clasico")

TINTA = "#F1F4F0"
SUAVE = "#CCDCDE"
REGLA = "#76878B"
ACENTO = "#FFCE91"


def validar_diseno(diseno):
    if diseno not in DISENOS:
        raise ValueError("Elige un diseño de gráficos válido.")
    return diseno


class Superposicion(SeriesUrbanas):
    def __init__(self, vista, nombre, edicion, inicio, fin, origen, acumulados, idioma, paleta, orientacion):
        super().__init__(vista, edicion, inicio, fin, acumulados, idioma, paleta)
        self.tam = ancho, alto = dimensiones(orientacion)
        horizontal = orientacion == "horizontal"
        margen = 54
        panel_ancho = 750 if horizontal else ancho - 2 * margen
        panel_alto = 315 if acumulados is None else 420
        fondo_panel = alto - (132 if horizontal else 180)
        self.panel = (margen, fondo_panel - panel_alto, margen + panel_ancho, fondo_panel)

        # Degradados locales. El centro del mapa conserva sus colores originales.
        alfa = Image.new("L", (1, alto))
        d = ImageDraw.Draw(alfa)
        for y in range(alto):
            cabecera = max(0., 1 - max(0, y - 87) / (310 if horizontal else 420))
            pie = max(0., 1 - max(0, alto - 1 - y - 98) / (95 if horizontal else 165))
            d.point((0, y), fill=round(220 * max(cabecera, pie)))
        capa = Image.new("RGBA", self.tam, (9, 19, 27))
        capa.putalpha(alfa.resize(self.tam))
        d = ImageDraw.Draw(capa)
        d.rounded_rectangle(self.panel, radius=16, fill=(10, 22, 31, 174), outline=(181, 204, 212, 95), width=2)
        x0, y0, x1, y1 = self.panel
        x, r = x0 + 26, x1 - 26
        self.izq, self.der = x, r
        tr = self.tr
        rotulo(d, margen, 68, tr("ATLAS URBANO"), SUAVE, 22)
        tam = 100 if horizontal else 130
        while fuente("fuerte", tam).getlength(nombre) > ancho - 2 * margen and tam > 12:
            tam -= 1
        texto(d, (margen - 3, 82), nombre, "fuerte", tam, TINTA)
        texto(d, (margen, 104 + tam), tr("Edificios por año de construcción"), "normal", 34, SUAVE)
        texto(d, (r, y0 + 25), tr("EDIFICIOS FECHADOS"), "fuerte", 20, SUAVE, "rt")
        intervalo = tr("Edificios por año") if self.paso == 1 else tr("Edificios por intervalo de hasta {n} años").format(n=self.paso)
        self.techo = y0 + 146
        texto(d, (x, self.techo - 29), intervalo, "normal", 23, SUAVE)
        texto(d, (r, self.techo - 29), cifra(max(self.alturas), idioma), "numero", 23, SUAVE, "rt")
        d.line((x, self.techo, r, self.techo), fill=REGLA)
        if acumulados is not None:
            self.inferior, self.superior = limites_acumulados(acumulados[0], acumulados[-1])
            self.curva_y = self.techo + 111
            texto(d, (x, self.curva_y - 31), tr("Total acumulado"), "normal", 23, SUAVE)
            texto(d, (r, self.curva_y - 31), cifra(self.superior, idioma), "numero", 23, SUAVE, "rt")
            d.line((x, self.curva_y, r, self.curva_y), fill=REGLA)
            texto(d, (r, self.curva_y + 53), cifra(self.inferior, idioma), "numero", 20, SUAVE, "rt")
        fin_etiqueta = f"{fin} {tr('parcial')}" if self.parcial else str(fin)
        eje = self.techo + (186 if acumulados is not None else 80)
        if inicio != fin:
            texto(d, (x, eje), str(inicio), "numero", 23, SUAVE)
        texto(d, (r, eje), fin_etiqueta, "numero", 23, SUAVE, "rt")

        paso = (r - x) / len(ETIQUETAS)
        for i, (epoca, color) in enumerate(zip(ETIQUETAS, paleta.epocas)):
            px = x + round(i * paso)
            d.rounded_rectangle((px, y1 - 53, px + paso - 10, y1 - 49), radius=2, fill=color)
            texto(d, (px, y1 - 39), tr(epoca), "normal", 21 if horizontal else 23, TINTA)
        texto(d, (margen, alto - 94), f"{origen.credito} · {origen.producto} · {edicion[:7]}", "normal", 20, SUAVE)
        if vista.fondo:
            texto(d, (margen, alto - 65), CREDITO, "normal", 19, SUAVE)
            _, agua = colores_base(vista.fondo.estilo, paleta.fondo_mapa)
            derecha = ancho - margen
            muestra = derecha - fuente("normal", 19).getlength(tr("Agua")) - 30
            d.rounded_rectangle((muestra, alto-90, muestra+21, alto-78), radius=2, fill=agua, outline=SUAVE)
            texto(d, (derecha, alto - 94), tr("Agua"), "normal", 19, SUAVE, "rt")
        nota = nota_recuentos(vista.detalle, idioma)
        if vista.detalle:
            nota += " · " + tr("Entorno atenuado")
        texto(d, (ancho - margen, alto - 32), nota, "normal", 19, SUAVE, "rt")
        self.capa = capa

    def componer(self, mapa, anio, *, portada=False, metros_pixel):
        # La máscara incluye sólo la cartela y la tinta. El mapa ya contiene el año y la cámara actuales.
        imagen = mapa.copy()
        imagen.paste(self.capa, (0, 0), self.capa)
        d = ImageDraw.Draw(imagen)
        x, r = self.izq, self.der
        y = self.panel[1]
        texto(d, (x, y + 25), self.tr("PERIODO" if portada else "HASTA EL AÑO"), "fuerte", 20, SUAVE)
        texto(d, (x - 2, y + 49), f"{self.inicio}–{self.fin}" if portada else str(anio), "numero", 59, TINTA)
        total = int(self.vista.anios.searchsorted(anio, side="right"))
        texto(d, (r, y + 49), cifra(total, self.idioma), "numero", 59, ACENTO, "rt")
        suelo = self.techo + 57
        self.barras(d, anio, x, r, self.techo, suelo, pendiente="#53636C")
        d.line((x, suelo + 2, r, suelo + 2), fill=REGLA)
        unidad = (r - x) / (self.fin - self.inicio + 1)
        indice = anio - self.inicio
        marca = x + (indice + .5) * unidad
        d.line((marca, self.techo, marca, suelo + 6), fill=TINTA, width=2)
        if self.acumulados is not None:
            suelo = self.curva_y + 49
            d.line((x, suelo, r, suelo), fill=REGLA)
            puntos = [(x + (i + .5) * unidad, suelo - (v - self.inferior) * 49 / (self.superior - self.inferior))
                      for i, v in enumerate(self.acumulados[:indice + 1])]
            if len(puntos) > 1:
                d.line(puntos, fill=ACENTO, width=4, joint="curve")
            cx, cy = puntos[-1]
            d.ellipse((cx-4, cy-4, cx+4, cy+4), fill=ACENTO)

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
