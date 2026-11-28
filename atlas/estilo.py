"""Tipografía común de las láminas verticales."""

from functools import lru_cache
from pathlib import Path
from PIL import ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
TINTA, SUAVE = "#202A2D", "#535D5B"
FUENTES = {
    "titulo": "InstrumentSerif-Regular",
    "cursiva": "InstrumentSerif-Italic",
    "normal": "Barlow-Medium",
    "fuerte": "Barlow-SemiBold",
    "numero": "BarlowCondensed-Medium",
}


@lru_cache(maxsize=128)
def fuente(tipo: str, tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"{FUENTES[tipo]}.ttf"), tam)


def texto(
    d: ImageDraw.ImageDraw,
    xy: tuple,
    cadena: str,
    tipo: str,
    tam: int,
    color: str = TINTA,
    ancla: str = "lt",
) -> None:
    d.text(xy, cadena, font=fuente(tipo, tam), fill=color, anchor=ancla)


def rotulo(
    d: ImageDraw.ImageDraw, x: float, y: float, cadena: str, color: str = SUAVE, tam: int = 23
) -> None:
    f = fuente("fuerte", tam)
    for c in cadena:
        d.text((x, y), c, font=f, anchor="ls", fill=color)
        x += f.getlength(c) + tam * 0.09
