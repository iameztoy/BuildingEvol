"""Opciones de cámara para las exportaciones urbanas."""

from dataclasses import dataclass

ZOOMS = ("acercar", "alejar", "fijo")
BARRIDOS = ("oeste-este", "este-oeste", "fijo")
TRAYECTORIAS = ("recorrido", "orbita-derecha", "orbita-izquierda", "fija")
SEGUNDOS_CENITAL = 4
AMPLIACION_CENITAL = 1.6
PAUSA_MUNICIPAL = 0.5
ZOOM_MUNICIPAL = 3.5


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
    cierre_municipal: bool = False

    @property
    def segundos_cierre(self) -> int:
        if self.cierre_municipal:
            return SEGUNDOS_CENITAL + int(PAUSA_MUNICIPAL + ZOOM_MUNICIPAL)
        return SEGUNDOS_CENITAL if self.cierre_cenital else 0

    def __post_init__(self):
        if type(self.cierre_cenital) is not bool:
            raise ValueError("La opción de cierre cenital debe ser verdadera o falsa.")
        if type(self.cierre_municipal) is not bool or (self.cierre_municipal and not self.cierre_cenital):
            raise ValueError("Activa el primer alejamiento para añadir el cierre municipal.")
        if (
            self.zoom not in ZOOMS
            or self.barrido not in BARRIDOS
            or self.trayectoria not in TRAYECTORIAS
        ):
            raise ValueError(
                "Elige un zoom y un desplazamiento válidos para la cámara."
            )


@dataclass(frozen=True)
class InicioPlano:
    x: float
    y: float
    aumento: float

    def __post_init__(self):
        if not all(type(v) in (int, float) and lo <= v <= hi
                   for v, lo, hi in ((self.x, 0, 1), (self.y, 0, 1), (self.aumento, 1, 3))):
            raise ValueError("La posición inicial de la cámara está fuera de los límites.")


@dataclass(frozen=True)
class CamaraPlana(Camara):
    trayectoria: str = "fija"
    inicio: InicioPlano | None = None

    def __post_init__(self):
        super().__post_init__()
        if self.trayectoria not in ("recorrido", "fija"):
            raise ValueError("Las órbitas están disponibles en Edificios 3D.")

    @property
    def animada(self):
        return self.trayectoria == "recorrido" or self.cierre_cenital

    def extremos(self):
        """Rectángulos normalizados del recorrido, siempre dentro del área de recuento."""
        recorrido = self.trayectoria == "recorrido"
        pan = {"oeste-este": 1, "este-oeste": -1, "fijo": 0}[self.barrido] if recorrido else 0
        factor = {"acercar": 1.25, "alejar": 0.8, "fijo": 1}[self.zoom] if recorrido else 1
        automatico = 1.55 if factor < 1 else 1.25
        pos = self.inicio or InicioPlano(0.5 - pan * 0.04, 0.5, automatico if self.animada else 1)

        def rectangulo(x, y, zoom):
            lado = 1 / zoom
            izq = max(0, min(1 - lado, x - lado / 2))
            sup = max(0, min(1 - lado, y - lado / 2))
            return (izq, sup, min(1, izq + lado), min(1, sup + lado))

        return (rectangulo(pos.x, pos.y, pos.aumento),
                rectangulo(pos.x + 0.08 * pan, pos.y, max(1, min(3, pos.aumento * factor))))


def leer_camara(valores, *, plana=False):
    if not isinstance(valores, dict) or valores.keys() - {
        "zoom",
        "barrido",
        "trayectoria",
        "inicio",
        "cierre_cenital",
        "cierre_municipal",
    }:
        raise ValueError("Elige un zoom y un desplazamiento válidos para la cámara.")
    campos = dict(valores)
    if campos.get("inicio") is not None:
        pos = campos["inicio"]
        claves = {"x", "y", "aumento"} if plana else {
            "este",
            "norte",
            "azimut",
            "elevacion",
            "aumento",
        }
        if not isinstance(pos, dict) or set(pos) != claves:
            raise ValueError(
                "La posición inicial de la cámara está fuera de los límites."
            )
        campos["inicio"] = InicioPlano(**pos) if plana else Posicion(**pos)
    return CamaraPlana(**campos) if plana else Camara(**campos)
