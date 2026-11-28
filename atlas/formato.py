"""Orientación de salida y disposición de los paneles de las láminas impresas."""

from PIL import Image

TAM = (1080, 1920)
ORIENTACIONES = ("vertical", "horizontal")


def dimensiones(orientacion: str) -> tuple[int, int]:
    if orientacion not in ORIENTACIONES:
        raise ValueError("Elige una orientación de vídeo válida.")
    return TAM if orientacion == "vertical" else TAM[::-1]


def en_columnas(
    lamina: Image.Image, desde: int, hasta: int, *, fondo_principal=None
) -> Image.Image:
    """Reordena cabecera, figura y notas en dos columnas conservando sus proporciones."""
    ancho, alto = dimensiones("horizontal")
    ancho_figura = 1080
    fondo = lamina.getpixel((0, 0))
    salida = Image.new("RGB", (ancho, alto), fondo)
    figura = lamina.crop((0, desde, ancho_figura, hasta))
    if fondo_principal:
        salida.paste(fondo_principal, (0, 0, ancho_figura, alto))
    salida.paste(figura, (0, (alto - figura.height) // 2))

    margen = 18
    columna = ancho - ancho_figura - 2 * margen

    def panel(inicio, fin):
        franja = lamina.crop((0, inicio, ancho_figura, fin))
        return franja.resize(
            (columna, round(franja.height * columna / ancho_figura)),
            Image.Resampling.LANCZOS,
        )

    cabecera, notas = panel(0, desde), panel(hasta, lamina.height)
    espacio = (alto - cabecera.height - notas.height) // 3
    x = ancho_figura + margen
    salida.paste(cabecera, (x, espacio))
    salida.paste(notas, (x, 2 * espacio + cabecera.height))
    return salida
