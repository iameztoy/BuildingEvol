"""Trayectoria y encuadre inicial de la cámara. Las distancias son fracciones del ancho local."""

from dataclasses import dataclass

ZOOMS = ("acercar", "alejar", "fijo")
BARRIDOS = ("oeste-este", "este-oeste", "fijo")
TRAYECTORIAS = ("recorrido", "orbita-derecha", "orbita-izquierda", "fija")
SEGUNDOS_CENITAL = 4


@dataclass(frozen=True)
class Posicion:
    este: float
    norte: float
    azimut: float
    elevacion: float
    aumento: float

    def __post_init__(self):
        limites = (
            (self.este, -1, 1),
            (self.norte, -1, 1),
            (self.azimut, -180, 180),
            (self.elevacion, 10, 85),
            (self.aumento, 0.35, 8),
        )
        for valor, inferior, superior in limites:
            if type(valor) not in (float, int) or not inferior <= valor <= superior:
                raise ValueError(
                    "La posición inicial de la cámara está fuera de los límites."
                )


@dataclass(frozen=True)
class Camara:
    zoom: str = "acercar"
    barrido: str = "oeste-este"
    trayectoria: str = "recorrido"
    inicio: Posicion | None = None
    cierre_cenital: bool = False

    @property
    def segundos_cierre(self) -> int:
        return SEGUNDOS_CENITAL if self.cierre_cenital else 0

    def __post_init__(self):
        if type(self.cierre_cenital) is not bool:
            raise ValueError("La opción de cierre cenital debe ser verdadera o falsa.")
        if (
            self.zoom not in ZOOMS
            or self.barrido not in BARRIDOS
            or self.trayectoria not in TRAYECTORIAS
        ):
            raise ValueError(
                "Elige un zoom y un desplazamiento válidos para la cámara."
            )


def leer_camara(valores):
    if not isinstance(valores, dict) or valores.keys() - {
        "zoom",
        "barrido",
        "trayectoria",
        "inicio",
        "cierre_cenital",
    }:
        raise ValueError("Elige un zoom y un desplazamiento válidos para la cámara.")
    campos = dict(valores)
    if campos.get("inicio") is not None:
        pos = campos["inicio"]
        if not isinstance(pos, dict) or set(pos) != {
            "este",
            "norte",
            "azimut",
            "elevacion",
            "aumento",
        }:
            raise ValueError(
                "La posición inicial de la cámara está fuera de los límites."
            )
        campos["inicio"] = Posicion(**pos)
    return Camara(**campos)
