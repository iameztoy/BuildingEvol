"""Calendario radial de anomalías mensuales, con escala cromática fija."""

import math
from PIL import Image, ImageDraw

from atlas.idiomas import MESES as MESES_IDIOMA, decimal, traductor
from atlas.estilo import fuente, rotulo, texto
from atlas.exportacion import TAM
from .paletas import ORIGINAL, PaletaTermica

FONDO, PANEL, REGLA = ORIGINAL.fondo_radial, "#19343A", "#40565A"
PAPEL, SECUNDARIO, CORAL = "#F5EEDD", "#B8C9C4", ORIGINAL.acento_radial
NOMBRES_MESES = MESES_IDIOMA["es"]
MESES = tuple(nombre[:3].upper() for nombre in NOMBRES_MESES)
PALETA = ORIGINAL.anomalias
CX, CY, R0, R1 = 540, 845, 147, 397


def color(valor: float, paleta: PaletaTermica = ORIGINAL) -> tuple[int, int, int]:
    x = min(6.0, max(0.0, valor + 3))
    i = min(5, int(x))
    a, b = (bytes.fromhex(c[1:]) for c in paleta.anomalias[i : i + 2])
    return tuple(round(u + (v - u) * (x - i)) for u, v in zip(a, b))


def grados(valor: float, precision: int = 2, idioma: str = "es") -> str:
    valor = round(valor, precision)
    return decimal(valor, precision, idioma, signo=True) + " °C"


class LaminaClima:
    def __init__(self, nombre: str, analisis: dict, idioma: str = "es", paleta: PaletaTermica = ORIGINAL):
        self.paleta = paleta
        self.idioma = idioma
        self.tr = tr = traductor(idioma)
        self.meses = tuple(m[:3].upper() for m in MESES_IDIOMA[idioma])
        self.serie = analisis["serie"]
        self.fondo = Image.new("RGB", TAM, paleta.fondo_radial)
        d = ImageDraw.Draw(self.fondo)
        for i, tono in enumerate((paleta.anomalias[1], paleta.anomalias[3], paleta.anomalias[5])):
            d.arc((63 + i * 6, 92 + i * 6, 110 - i * 6, 139 - i * 6), -145, 145, fill=tono, width=4)
        rotulo(d, 126, 126, tr("ATLAS URBANO"), PAPEL, 26)
        mes_fin = len(self.serie[-1]["anomalias_c"])
        fin = str(analisis["hasta"])
        if self.serie[-1]["media_anual_c"] is None:
            fin = f"{self.meses[mes_fin - 1]} {fin}"
        if analisis.get("mes_en_curso"):
            fin += " · " + tr("mes en curso")
        texto(d, (1012, 117), f"{analisis['desde']} — {fin}", "normal", 32, SECUNDARIO, "rm")
        d.line((67, 157, 1013, 157), fill=REGLA, width=2)
        tam = 139
        while fuente("titulo", tam).getlength(nombre) > 945 and tam > 14:
            tam -= 1
        texto(d, (64, 302), nombre, "titulo", tam, PAPEL, "ls")
        texto(d, (68, 339), tr("El calendario de la temperatura"), "cursiva", 58, paleta.acento_radial)
        # Renderizar una sola vez a doble resolución y descubrir los sectores en cada fotograma.
        alto = R1 * 2 + 4
        discos = Image.new("RGB", (alto * 2, alto * 2), paleta.fondo_radial)
        p = ImageDraw.Draw(discos)
        centro = alto
        self.radios = [R0 + (R1 - R0) * i / len(self.serie) for i in range(len(self.serie) + 1)]
        for i in reversed(range(len(self.serie))):
            radio = round(self.radios[i + 1] * 2)
            caja = (centro - radio, centro - radio, centro + radio, centro + radio)
            for mes, valor in enumerate(self.serie[i]["anomalias_c"]):
                ang = -105 + mes * 30
                p.pieslice(caja, ang, ang + 30, fill=color(valor, paleta))
            p.ellipse(caja, outline=paleta.fondo_radial, width=1)
        for m in range(12):
            ang = math.radians(-105 + m * 30)
            p.line(
                (centro, centro, centro + 2 * R1 * math.cos(ang), centro + 2 * R1 * math.sin(ang)),
                fill=paleta.fondo_radial,
                width=3,
            )
        p.ellipse((centro - 2 * R0, centro - 2 * R0, centro + 2 * R0, centro + 2 * R0), fill=paleta.fondo_radial)
        self.disco = discos.resize((alto, alto), Image.Resampling.LANCZOS)
        self.pos = (CX - alto // 2, CY - alto // 2)
        for i, m in enumerate(self.meses):
            ang = math.radians(-90 + 30 * i)
            punto = (CX + 446 * math.cos(ang), CY + 430 * math.sin(ang))
            texto(d, punto, m, "fuerte", 27, SECUNDARIO, "mm")
        texto(d, (540, 1312), tr("Del centro al borde, un anillo por año"), "normal", 33, PAPEL, "mm")
        texto(d, (540, 1361), tr("Cada mes frente a su media de 1991–2020"), "normal", 29, SECUNDARIO, "mm")
        for x in range(826):
            d.line((127 + x, 1402, 127 + x, 1419), fill=color(-3 + 6 * x / 825, paleta))
        for x, lab in ((127, "≤ −3 °C"), (540, "0 °C"), (952, "≥ +3 °C")):
            texto(d, (x, 1440), lab, "normal", 26, SECUNDARIO, "mt")
        d.line((67, 1501, 1013, 1501), fill=REGLA, width=2)
        rotulo(d, 68, 1548, tr("ANOMALÍA MEDIA ANUAL"), PAPEL, 24)
        anuales = [r for r in self.serie if r["anomalia_anual_c"] is not None]
        self.num_anuales = len(anuales)
        if anuales:
            self.escala = max(1, math.ceil(max(abs(r["anomalia_anual_c"]) for r in anuales)))
            for v in (-self.escala, 0, self.escala):
                y = self.altura(v)
                d.line((160, y, 990, y), fill=REGLA, width=2 if v == 0 else 1)
                texto(d, (142, y), f"{v:+d}°" if v else "0°", "normal", 23, SECUNDARIO, "rm")
            texto(d, (160, 1733), str(anuales[0]["anio"]), "normal", 26, SECUNDARIO)
            if len(anuales) > 1:
                texto(d, (990, 1733), str(anuales[-1]["anio"]), "normal", 26, SECUNDARIO, "rt")
        else:
            texto(d, (540, 1650), tr("La media anual requiere los doce meses."), "normal", 34, SECUNDARIO, "mm")
        d.line((67, 1791, 1013, 1791), fill=REGLA, width=2)
        texto(d, (67, 1820), "NASA POWER · MERRA-2", "fuerte", 30, PAPEL)
        texto(d, (67, 1871), tr("Aire a 2 m · Celda de 0,5° lat. × 0,625° lon."), "normal", 25, SECUNDARIO)

    def altura(self, anomalia: float) -> float:
        return 1646 - 66 * anomalia / self.escala

    def dibujar(self, anio: int, mes: int | None = None) -> Image.Image:
        i = anio - self.serie[0]["anio"]
        fila = self.serie[i]
        mes = len(fila["anomalias_c"]) if mes is None else mes
        im = self.fondo.copy()
        mascara = Image.new("L", self.disco.size)
        r = self.radios[i + 1]
        c = self.disco.width / 2
        pincel = ImageDraw.Draw(mascara)
        caja = (c - r, c - r, c + r, c + r)
        if mes == 12:
            pincel.ellipse(caja, fill=255)
        else:
            pincel.pieslice(caja, -105, -105 + 30 * mes, fill=255)
            interior = self.radios[i]
            pincel.ellipse((c - interior, c - interior, c + interior, c + interior), fill=255)
        im.paste(self.disco, self.pos, mascara)
        d = ImageDraw.Draw(im)
        texto(d, (CX, CY - 41), str(anio), "titulo", 96, PAPEL, "mm")
        anual = mes == 12 and fila["anomalia_anual_c"] is not None
        dato = fila["anomalia_anual_c"] if anual else fila["anomalias_c"][mes - 1]
        texto(d, (CX, CY + 41), grados(dato, idioma=self.idioma), "numero", 49, color(dato, self.paleta), "mm")
        etiqueta = self.tr("anomalía anual") if anual else f"{self.meses[mes - 1]} · {self.tr('anomalía mensual')}"
        texto(d, (CX, CY + 87), etiqueta, "normal", 21, SECUNDARIO, "mm")
        cerradas = self.serie[: i + 1] if anual else self.serie[:i]
        puntos = [
            (160 + 830 * j / max(1, self.num_anuales - 1), self.altura(r["anomalia_anual_c"]))
            for j, r in enumerate(cerradas)
        ]
        for j in range(1, len(puntos)):
            d.line((puntos[j - 1], puntos[j]), fill=color(self.serie[j]["anomalia_anual_c"], self.paleta), width=5)
        if puntos:
            x, y = puntos[-1]
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=PAPEL)
        return im
