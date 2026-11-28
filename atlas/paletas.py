"""Colores de las cinco épocas urbanas."""

from dataclasses import dataclass

PREDETERMINADA = "atlas"


@dataclass(frozen=True)
class Paleta:
    nombre: str
    epocas: tuple[str, ...]
    fondo_mapa: str
    acento_papel: str


ATLAS = Paleta(
    "Atlas",
    ("#FFD592", "#F39975", "#CFACD6", "#90B6E4", "#68D8CC"),
    "#162630",
    "#B4472B",
)
PALETAS = {
    PREDETERMINADA: ATLAS,
    "terracota": Paleta(
        "Terracota",
        ("#C77C50", "#E4A56E", "#D6C7A3", "#8BB4C3", "#70CCB7"),
        "#232D30",
        "#984729",
    ),
    "cyberpunk": Paleta(
        "Cyberpunk",
        ("#795AFF", "#FF44AB", "#FF9944", "#C5F64C", "#29E5F1"),
        "#100E27",
        "#9A1363",
    ),
    "pastel": Paleta(
        "Pastel",
        ("#F6B5C7", "#F8D7A5", "#B6DEC0", "#A4D7EF", "#CBB8EA"),
        "#303449",
        "#854B69",
    ),
    "atlantico": Paleta(
        "Atlántico",
        ("#F4DD9F", "#D88344", "#81C48C", "#39C3BE", "#538ADA"),
        "#102B35",
        "#136B70",
    ),
}


def obtener_paleta(nombre: str) -> Paleta:
    if not isinstance(nombre, str) or nombre not in PALETAS:
        raise ValueError("Elige una paleta de colores válida.")
    return PALETAS[nombre]
