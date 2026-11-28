"""Escalas divergentes de anomalías térmicas, con pasos de 1 °C de −3 a +3."""

from dataclasses import dataclass

PREDETERMINADA = "atlas"


@dataclass(frozen=True)
class PaletaTermica:
    nombre: str
    anomalias: tuple[str, ...]
    fondo_radial: str
    acento_radial: str
    tintas_pulso: tuple[str, str]
    bandas_pulso: tuple[str, str]


ORIGINAL = PaletaTermica(
    "Térmica original",
    ("#407CB3", "#65ACC5", "#A4D0D1", "#EFE7CF", "#F4BB86", "#EA876A", "#D65749"),
    "#11272D", "#FFA184", ("#306780", "#A44029"), ("#A7CDD4", "#F0B28D"),
)
PALETAS_TERMICAS = {
    PREDETERMINADA: ORIGINAL,
    "azul-rojo": PaletaTermica(
        "Azul y rojo",
        ("#497AC2", "#78A4DC", "#B3CDE8", "#EDEAE4", "#F0B5AD", "#E27978", "#CB4751"),
        "#142333", "#FF9F9F", ("#34588C", "#A32F40"), ("#B3CDE8", "#F0B5AD"),
    ),
    "hielo-fuego": PaletaTermica(
        "Hielo y fuego",
        ("#28899F", "#65ADBC", "#A6CFD2", "#EEE9DA", "#F5C689", "#EC9451", "#C65E27"),
        "#132A30", "#FFB274", ("#246977", "#994816"), ("#A6CFD2", "#F5C689"),
    ),
}


def obtener_paleta_termica(nombre: str) -> PaletaTermica:
    if not isinstance(nombre, str) or nombre not in PALETAS_TERMICAS:
        raise ValueError("Elige una paleta de temperatura válida.")
    return PALETAS_TERMICAS[nombre]
