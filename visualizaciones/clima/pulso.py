"""Curva estacional y matriz histórica de anomalías mensuales."""

import math

from PIL import Image, ImageDraw

from atlas.estilo import fuente, rotulo, texto
from atlas.exportacion import TAM
from atlas.idiomas import MESES, decimal, traductor
from .lamina import color, grados
from .paletas import ORIGINAL, PaletaTermica

PAPEL, TINTA, GRIS = "#F7F3E9", "#233036", "#545E60"
GUIA, HISTORIA = "#D6D1C5", "#C5C3B8"
FRIO, CALIDO = ORIGINAL.bandas_pulso
AZUL, CORAL = ORIGINAL.tintas_pulso

X0, X1, Y0, Y1 = 142, 995, 602, 1044
MX0, MX1, MY0, MY1 = 140, 996, 1334, 1634


def discontinua(d, puntos):
    for (x0, y0), (x1, y1) in zip(puntos, puntos[1:]):
        largo = math.hypot(x1 - x0, y1 - y0)
        for pos in range(0, math.ceil(largo), 18):
            a, b = pos / largo, min(1, (pos + 10) / largo)
            d.line(
                (x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, x0 + (x1 - x0) * b, y0 + (y1 - y0) * b),
                fill=GRIS,
                width=3,
            )


def banda(d, p, q, ref_p, ref_q, paleta: PaletaTermica = ORIGINAL):
    """Divide la banda exactamente donde las dos rectas se cruzan."""
    frio, calido = paleta.bandas_pulso
    a, b = ref_p[1] - p[1], ref_q[1] - q[1]
    if a * b < 0:
        t = a / (a - b)
        cruce = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        d.polygon([p, ref_p, cruce], fill=calido if a > 0 else frio)
        d.polygon([cruce, ref_q, q], fill=calido if b > 0 else frio)
    else:
        d.polygon([p, ref_p, ref_q, q], fill=calido if a + b >= 0 else frio)


class LaminaPulso:
    def __init__(self, nombre: str, analisis: dict, idioma: str = "es", paleta: PaletaTermica = ORIGINAL):
        self.paleta = paleta
        self.frio, self.calido = paleta.tintas_pulso
        self.idioma = idioma
        self.tr = tr = traductor(idioma)
        self.nombres_meses = MESES[idioma]
        meses = [m[:3].upper() for m in self.nombres_meses]
        self.serie = analisis["serie"]
        self.en_curso = analisis["mes_en_curso"]
        normales = analisis["normales_mensuales_c"]
        valores = [t for fila in self.serie for t in fila["temperaturas_c"]] + normales
        paso = 5 if max(valores) - min(valores) <= 35 else 10
        minimo = paso * math.floor(min(valores) / paso)
        maximo = max(minimo + paso, paso * math.ceil(max(valores) / paso))

        def altura(t):
            return Y1 - (Y1 - Y0) * (t - minimo) / (maximo - minimo)

        def puntos(temperaturas):
            return [(X0 + (X1 - X0) * i / 11, altura(t)) for i, t in enumerate(temperaturas)]

        self.normal = puntos(normales)
        self.curvas = [puntos(f["temperaturas_c"]) for f in self.serie]
        self.fondo = Image.new("RGB", TAM, PAPEL)
        d = ImageDraw.Draw(self.fondo)
        for i, tono in enumerate((self.frio, HISTORIA, self.calido)):
            d.line((73 + i * 9, 110, 73 + i * 9, 88 + i * 4), fill=tono, width=6)
        rotulo(d, 118, 111, tr("ATLAS URBANO"), TINTA, 23)
        ultimo = len(self.curvas[-1])
        periodo = f"{meses[0]} {analisis['desde']}  —  {meses[ultimo - 1]} {analisis['hasta']}"
        texto(d, (1007, 101), periodo, "numero", 32, GRIS, "rm")
        d.line((70, 139, 1008, 139), fill=TINTA, width=2)
        tam = 137
        while fuente("titulo", tam).getlength(nombre) > 940 and tam > 14:
            tam -= 1
        texto(d, (66, 268), nombre, "titulo", tam, TINTA, "ls")
        texto(d, (71, 297), tr("El pulso de las estaciones"), "cursiva", 58, self.calido)
        d.line((70, 387, 1008, 387), fill=GUIA, width=2)

        for v in range(minimo, maximo + 1, paso):
            y = altura(v)
            d.line((X0, y, X1, y), fill=GUIA, width=2)
            texto(d, (120, y), f"{v}°", "numero", 30, GRIS, "rm")
        for (x, _), mes in zip(self.normal, meses):
            texto(d, (x, Y1 + 22), mes, "fuerte", 23, GRIS, "mt")

        d.line((74, 1138, 120, 1138), fill=TINTA, width=6)
        texto(d, (132, 1138), tr("Año mostrado"), "normal", 28, TINTA, "lm")
        discontinua(d, [(349, 1138), (397, 1138)])
        texto(d, (409, 1138), tr("Media 1991–2020"), "normal", 28, GRIS, "lm")
        if len(self.serie) > 1:
            d.line((704, 1138, 752, 1138), fill=HISTORIA, width=3)
            texto(d, (766, 1138), tr("Años anteriores"), "normal", 28, GRIS, "lm")

        d.line((70, 1196, 1008, 1196), fill=GUIA, width=2)
        texto(d, (68, 1226), tr("La memoria de cada mes"), "titulo", 64, TINTA)
        for m in (1, 4, 7, 10, 12):
            y = MY0 + (m - 0.5) * (MY1 - MY0) / 12
            texto(d, (122, y), meses[m - 1], "fuerte", 23, GRIS, "rm")

        n = len(self.serie)
        self.columnas = [round(MX0 + (MX1 - MX0) * j / n) for j in range(n + 1)]
        self.filas = [round(MY0 + (MY1 - MY0) * j / 12) for j in range(13)]
        self.matriz = Image.new("RGB", (MX1 - MX0, MY1 - MY0), PAPEL)
        matriz = ImageDraw.Draw(self.matriz)
        for i, fila in enumerate(self.serie):
            for m, valor in enumerate(fila["anomalias_c"]):
                matriz.rectangle(
                    (
                        self.columnas[i] - MX0,
                        self.filas[m] - MY0,
                        self.columnas[i + 1] - MX0 - 1,
                        self.filas[m + 1] - MY0 - 2,
                    ),
                    fill=color(valor, paleta),
                )
        # Colocar las etiquetas en los centros de las columnas, con espacio para los extremos.
        marcas = [0]
        for i, fila in enumerate(self.serie[1:-1], 1):
            if fila["anio"] % 10 == 0 and min(i - marcas[-1], n - 1 - i) * (MX1 - MX0) / n > 92:
                marcas.append(i)
        if n > 1:
            marcas.append(n - 1)
        for i in marcas:
            x = (self.columnas[i] + self.columnas[i + 1]) / 2
            texto(d, (x, MY1 + 16), str(self.serie[i]["anio"]), "numero", 28, GRIS, "mt")
        texto(d, (70, 1729), tr("Anomalía mensual"), "fuerte", 29, TINTA, "lm")
        for x in range(443, 996):
            tono = color(-3 + 6 * (x - 443) / 552, paleta)
            d.line((x, 1715, x, 1734), fill=tono)
        for x, lab in ((443, "≤ −3 °C"), (719, "0 °C"), (995, "≥ +3 °C")):
            texto(d, (x, 1746), lab, "normal", 25, GRIS, "mt" if x < 995 else "rt")
        d.line((70, 1810, 1008, 1810), fill=TINTA, width=2)
        texto(d, (71, 1845), "NASA POWER · MERRA-2", "fuerte", 29, TINTA, "lm")
        texto(d, (1008, 1845), tr("Aire a 2 m · Celda de 0,5° × 0,625°"), "normal", 25, GRIS, "rm")

    def dibujar(self, anio: int, mes: int | None = None) -> Image.Image:
        i = anio - self.serie[0]["anio"]
        fila = self.serie[i]
        mes = len(fila["temperaturas_c"]) if mes is None else mes
        im = self.fondo.copy()
        d = ImageDraw.Draw(im)
        fecha = self.nombres_meses[mes - 1].capitalize() + f" {anio}"
        if self.en_curso and i == len(self.serie) - 1 and mes == len(self.curvas[i]):
            fecha += " · " + self.tr("en curso")
        dato = fila["temperaturas_c"][mes - 1]
        delta = fila["anomalias_c"][mes - 1]
        texto(d, (72, 456), fecha, "titulo", 63, TINTA, "lm")
        texto(d, (74, 526), f"{self.tr('Media mensual')}   {decimal(dato, 2, self.idioma)} °C", "normal", 32, GRIS, "lm")
        texto(
            d,
            (1006, 451),
            grados(delta, idioma=self.idioma),
            "numero",
            83,
            self.calido if delta > 0 else self.frio if delta < 0 else TINTA,
            "rm",
        )
        texto(d, (1006, 526), self.tr("frente al mismo mes de 1991–2020"), "normal", 29, GRIS, "rm")

        for curva in self.curvas[:i]:
            d.line(curva, fill=HISTORIA, width=2)
        actual = self.curvas[i][:mes]
        for j in range(1, mes):
            banda(d, actual[j - 1], actual[j], self.normal[j - 1], self.normal[j], self.paleta)
        discontinua(d, self.normal)
        if mes > 1:
            d.line(actual, fill=TINTA, width=6, joint="curve")
        x, y = actual[-1]
        d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=TINTA, outline=PAPEL, width=2)

        # Las columnas anteriores están completas. En el año activo se revela solo hasta el mes indicado.
        x = self.columnas[i] - MX0
        if x:
            im.paste(self.matriz.crop((0, 0, x, MY1 - MY0)), (MX0, MY0))
        im.paste(
            self.matriz.crop((x, 0, self.columnas[i + 1] - MX0, self.filas[mes] - MY0)),
            (self.columnas[i], MY0),
        )
        return im
