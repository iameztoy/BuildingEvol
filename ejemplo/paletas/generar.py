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
from visualizaciones.clima.paletas import PALETAS_TERMICAS
from visualizaciones.clima.pulso import LaminaPulso, PAPEL
from visualizaciones.edificios.cartografia import BASES, cargar_fondo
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
    # El mismo meandro permite comparar la paleta y el mapa base sin variar la cámara.
    op = Opciones(
        "Bilbao",
        desde=1870,
        hasta=2025,
        centro=(-2.9355, 43.26965),
        ancho_km=1.0,
        mapa_base="clasico",
    )
    cache = DESTINO.parents[1] / ".atlas-cache"
    prep = preparar(op, cache)
    with TemporaryDirectory() as tmp:
        for estilo in BASES:
            vista = replace(prep.vista, fondo=cargar_fondo(prep.vista, estilo, cache))
            escena = replace(
                prep,
                vista=replace(
                    vista, fondo=cargar_fondo(vista, estilo, cache, perspectiva=True)
                ),
            )
            for nombre, paleta in PALETAS.items():
                archivo = nombre if estilo == "clasico" else f"{nombre}-{estilo}"
                plano = Plano(vista, paleta).avanzar(op.hasta)
                guardar("edificios", archivo, plano.crop((0, 205, 1080, 644)))
                escena.visor(
                    Path(tmp), replace(op, mapa_base=estilo, paleta=nombre), Camara()
                )
                with capturar(Path(tmp) / "escena.html", str) as fotograma:
                    guardar(
                        "edificios3d", archivo, fotograma(1).crop((0, 630, 1080, 1069))
                    )
    generar_clima()


def generar_clima() -> None:
    clima = json.loads(
        (DESTINO.parent / "clima/sevilla/datos.json").read_text(encoding="utf-8")
    )
    for nombre, paleta in PALETAS_TERMICAS.items():
        disco = LaminaClima("Sevilla", clima, paleta=paleta).disco
        guardar("anillos", nombre, disco.crop((7, 0, 791, 318)))
        pulso = LaminaPulso("Sevilla", clima, paleta=paleta)
        guardar("pulso", nombre, ImageOps.pad(pulso.matriz, TAM, color=PAPEL))


if __name__ == "__main__":
    main()
