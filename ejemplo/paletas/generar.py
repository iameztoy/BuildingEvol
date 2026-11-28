"""Regenera las muestras del selector con los renderizadores del estudio.

Desde la raíz del proyecto: python -m ejemplo.paletas.generar
"""

import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from atlas.paletas import PALETAS
from visualizaciones.clima.lamina import LaminaClima
from visualizaciones.clima.pulso import LaminaPulso, PAPEL
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios.mapa import Plano
from visualizaciones.edificios3d.camara import Camara
from visualizaciones.edificios3d.generar import preparar
from visualizaciones.edificios3d.lamina import capturar

DESTINO = Path(__file__).resolve().parent
TAM = (640, 260)


def guardar(modulo: str, paleta: str, imagen: Image.Image) -> None:
    carpeta = DESTINO / modulo
    carpeta.mkdir(exist_ok=True)
    imagen.resize(TAM, Image.Resampling.LANCZOS).save(
        carpeta / f"{paleta}.webp", quality=89, method=6
    )


def main() -> None:
    op = Opciones(
        "Bilbao", desde=1870, hasta=2025, centro=(-2.9328, 43.2625), ancho_km=0.95
    )
    preparacion = preparar(op, DESTINO.parents[1] / ".atlas-cache")
    clima = json.loads(
        (DESTINO.parent / "clima/sevilla/datos.json").read_text(encoding="utf-8")
    )
    with TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        for nombre, paleta in PALETAS.items():
            plano = Plano(preparacion.vista, paleta).avanzar(op.hasta)
            guardar("edificios", nombre, plano.crop((0, 205, 1080, 644)))
            preparacion.visor(carpeta, replace(op, paleta=nombre), Camara())
            with capturar(carpeta / "escena.html", str) as fotograma:
                guardar("edificios3d", nombre, fotograma(1).crop((0, 630, 1080, 1069)))
            disco = LaminaClima("Sevilla", clima, paleta=paleta).disco
            guardar("anillos", nombre, disco.crop((7, 0, 791, 318)))
            pulso = LaminaPulso("Sevilla", clima, paleta=paleta)
            guardar("pulso", nombre, ImageOps.pad(pulso.matriz, TAM, color=PAPEL))


if __name__ == "__main__":
    main()
