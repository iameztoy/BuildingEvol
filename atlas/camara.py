"""Opciones de cámara para las exportaciones urbanas."""

from dataclasses import dataclass, field

ZOOMS = ("acercar", "alejar", "fijo")
BARRIDOS = ("oeste-este", "este-oeste", "fijo")
TRAYECTORIAS = ("recorrido", "orbita-derecha", "orbita-izquierda", "fija")
SEGUNDOS_CENITAL = 4
AMPLIACION_CENITAL = 1.6
PAUSA_MUNICIPAL = 0.5
ZOOM_MUNICIPAL = 3.5
ZOOM_FINAL_MIN = 0.25
ZOOM_FINAL_MAX = 32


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
class EncuadreFinal:
    """Posición relativa del centro de referencia, que puede quedar fuera del fotograma al hacer zoom."""

    x: float
    y: float
    aumento: float | None = None

    def __post_init__(self):
        if self.aumento is not None:
            if (isinstance(self.aumento, bool) or not isinstance(self.aumento, (float, int))
                    or not ZOOM_FINAL_MIN <= self.aumento <= ZOOM_FINAL_MAX):
                raise ValueError("El zoom final debe estar entre 0,25× y 32×.")
            if not all(isinstance(v, (float, int)) and not isinstance(v, bool) and abs(v) <= 1e7 for v in (self.x, self.y)):
                raise ValueError("Elige una posición válida para el plano final.")
            return
        # Las ediciones antiguas guardaban un ancla sin zoom y ajustaban el municipio al marco.
        if not all(type(v) in (float, int) and 0.25 <= v <= 0.75 for v in (self.x, self.y)):
            raise ValueError("El centro del plano final debe quedar entre el 25 % y el 75 % de cada eje.")

    def limites(self, base, aspecto, municipal):
        a, b, c, d = base
        alto = max(d-b, (c-a)/aspecto)
        if self.aumento is not None:
            alto /= self.aumento
        elif municipal:
            # Conservar el término y las huellas completas al desplazar su centro.
            alto = max((d-b)/(2*min(self.y, 1-self.y)), (c-a)/(aspecto*2*min(self.x, 1-self.x)))
        ancho = alto * aspecto
        izquierda = (a+c)/2 - self.x*ancho
        arriba = (b+d)/2 + self.y*alto
        return izquierda, arriba-alto, izquierda+ancho, arriba


@dataclass(frozen=True)
class Camara:
    zoom: str = "acercar"
    barrido: str = "oeste-este"
    trayectoria: str = "recorrido"
    inicio: Posicion | None = None
    cierre_cenital: bool = False
    cierre_municipal: bool = False
    encuadre_final: EncuadreFinal | None = field(default=None, kw_only=True)

    @property
    def segundos_cierre(self) -> int:
        if self.cierre_municipal:
            return SEGUNDOS_CENITAL + int(PAUSA_MUNICIPAL + ZOOM_MUNICIPAL)
        return SEGUNDOS_CENITAL if self.cierre_cenital else 0

    def __post_init__(self):
        if self.encuadre_final is not None and (not self.cierre_cenital or not isinstance(self.encuadre_final, EncuadreFinal)):
            raise ValueError("El encuadre final requiere un cierre cenital en 3D.")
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
        if self.encuadre_final is not None:
            raise ValueError("El encuadre final requiere un cierre cenital en 3D.")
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
        "encuadre_final",
    }:
        raise ValueError("Elige un zoom y un desplazamiento válidos para la cámara.")
    campos = dict(valores)
    if campos.get("encuadre_final") is not None:
        final = campos["encuadre_final"]
        if not isinstance(final, dict) or set(final) not in ({"x", "y"}, {"x", "y", "aumento"}):
            raise ValueError("Elige una posición válida para el plano final.")
        campos["encuadre_final"] = EncuadreFinal(**final)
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
