"""Opciones de la cámara del vídeo."""

from dataclasses import dataclass

ZOOMS = ("acercar", "alejar", "fijo")
BARRIDOS = ("oeste-este", "este-oeste", "fijo")


@dataclass(frozen=True)
class Camara:
    zoom: str = "acercar"
    barrido: str = "oeste-este"

    def __post_init__(self):
        if self.zoom not in ZOOMS or self.barrido not in BARRIDOS:
            raise ValueError(
                "Elige un zoom y un desplazamiento válidos para la cámara."
            )
