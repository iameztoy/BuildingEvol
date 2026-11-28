"""Colores de las cinco épocas urbanas y de las anomalías de −3 a +3 °C."""

from dataclasses import dataclass

PREDETERMINADA = "atlas"


@dataclass(frozen=True)
class Paleta:
    nombre: str
    epocas: tuple[str, ...]
    anomalias: tuple[str, ...]
    fondo_mapa: str
    fondo_radial: str
    acento_papel: str
    acento_radial: str
    # Tintas de los valores negativos y positivos sobre el papel claro del pulso.
    tintas_pulso: tuple[str, str]
    bandas_pulso: tuple[str, str]


ATLAS = Paleta(
    "Atlas",
    ("#FFD592", "#F39975", "#CFACD6", "#90B6E4", "#68D8CC"),
    ("#407CB3", "#65ACC5", "#A4D0D1", "#EFE7CF", "#F4BB86", "#EA876A", "#D65749"),
    "#162630",
    "#11272D",
    "#B4472B",
    "#FFA184",
    ("#306780", "#A44029"),
    ("#A7CDD4", "#F0B28D"),
)
PALETAS = {
    PREDETERMINADA: ATLAS,
    "terracota": Paleta(
        "Terracota",
        ("#C77C50", "#E4A56E", "#D6C7A3", "#8BB4C3", "#70CCB7"),
        ("#336C79", "#6C9B9F", "#AEC9BD", "#F3EAD5", "#EAC09A", "#CE855D", "#A95332"),
        "#232D30",
        "#222C2B",
        "#984729",
        "#EDA977",
        ("#306570", "#974323"),
        ("#AEC9BD", "#EAC09A"),
    ),
    "cyberpunk": Paleta(
        "Cyberpunk",
        ("#795AFF", "#FF44AB", "#FF9944", "#C5F64C", "#29E5F1"),
        ("#0086D8", "#33B7EE", "#91E1F3", "#F2EDF6", "#FFB6D8", "#F560B0", "#C61A77"),
        "#100E27",
        "#18112A",
        "#9A1363",
        "#FF87CA",
        ("#005E96", "#A71066"),
        ("#91E1F3", "#FFB6D8"),
    ),
    "pastel": Paleta(
        "Pastel",
        ("#F6B5C7", "#F8D7A5", "#B6DEC0", "#A4D7EF", "#CBB8EA"),
        ("#7896CE", "#9CB6DC", "#C4D5EA", "#F5EFE7", "#F2D5C3", "#EDAE9F", "#CD8394"),
        "#303449",
        "#2B3042",
        "#854B69",
        "#FFC5D5",
        ("#475988", "#88465E"),
        ("#C4D5EA", "#EDAE9F"),
    ),
    "atlantico": Paleta(
        "Atlántico",
        ("#F4DD9F", "#D88344", "#81C48C", "#39C3BE", "#538ADA"),
        ("#30629A", "#518CAF", "#9AC6CF", "#F1F0DB", "#ECD28B", "#CE9F4C", "#AA682C"),
        "#102B35",
        "#102D36",
        "#136B70",
        "#6DE0C9",
        ("#325F83", "#885222"),
        ("#9AC6CF", "#ECD28B"),
    ),
}


def obtener_paleta(nombre: str) -> Paleta:
    if not isinstance(nombre, str) or nombre not in PALETAS:
        raise ValueError("Elige una paleta de colores válida.")
    return PALETAS[nombre]
