"""Reproduce la comparativa de Bilbao o un ejemplo municipal bilingüe con --galeria."""

import argparse
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from atlas.camara import Camara, EncuadreFinal, Posicion
from atlas.estilo import FONT_DIR
from atlas.exportacion import pasos_animados
from atlas.formato import dimensiones
from visualizaciones.edificios.catalogo import adquirir
from visualizaciones.edificios.edificios import cargar
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios3d.generar import generar, preparar
from visualizaciones.edificios3d.lamina import capturar
from visualizaciones.edificios3d.visor import Atmosfera

DESTINO = Path(__file__).resolve().parent
OP = Opciones("Bilbao", 1870, 2025, 8, (-2.9332, 43.2649), 1.2, fps=24, acumulativo=True,
              orientacion="horizontal", paleta="terracota", mapa_base="mineral", ambito="encuadre")
CAMARA = Camara(cierre_cenital=True, cierre_municipal=True, encuadre_final=EncuadreFinal(.64, .55, 2))
GALERIA = {
    "bilbao": (OP, CAMARA),
    # Desde el paseo de La Concha hacia Santa Clara. El plano final reúne la bahía y el casco urbano.
    "donostia": (replace(OP, ciudad="Donostia", desde=1850, centro=(-1.9842, 43.3178), ancho_km=1.65),
                 replace(CAMARA, inicio=Posicion(-.23, .04, 65, 32, .91),
                         encuadre_final=EncuadreFinal(.422, 1.184, 2.96))),
}
VARIANTES = (
    ("actual", "Estilo actual", Atmosfera()),
    ("rasante", "Luz rasante", Atmosfera(rasante=True)),
    ("bruma", "Luz rasante con bruma", Atmosfera(rasante=True, bruma=True)),
)


AGUA = ("solo-reflejo", "Reflejo tenue en la ría", Atmosfera(reflejo=True))


def vuelo_final(visor: Path, ruta: Path, op: Opciones, camara: Camara, tam: tuple[int, int]) -> None:
    """Recorre la escena manteniendo el último año durante el vuelo."""
    recorrido = pasos_animados(op.segundos, op.fps)
    cierre = camara.segundos_cierre * op.fps
    escritor = imageio_ffmpeg.write_frames(str(ruta), tam, fps=op.fps, codec="libx264", quality=None, macro_block_size=1,
        output_params=["-crf", "20", "-preset", "fast", "-movflags", "+faststart"])
    with capturar(visor, str, tam, anio_fijo=op.hasta) as dibujar:
        try:
            escritor.send(None)
            for i in range(recorrido + cierre):
                t = i / (recorrido - 1) if i < recorrido else 1 + (i - recorrido + 1) / cierre
                imagen = dibujar(t).tobytes()
                repeticiones = 1
                if i == 0:
                    repeticiones += op.fps
                if i == recorrido + cierre - 1:
                    repeticiones += op.fps + op.fps // 2
                for _ in range(repeticiones):
                    escritor.send(imagen)
        finally:
            escritor.close()
    if imageio_ffmpeg.count_frames_and_secs(str(ruta))[0] != (op.segundos + camara.segundos_cierre) * op.fps:
        raise RuntimeError(f"Vídeo incompleto: {ruta.name}")


def componer(carpeta, variantes, salida, ancho):
    n = len(variantes)
    cabecera = Image.new("RGB", (n * ancho, 54), "#152128")
    dibujo = ImageDraw.Draw(cabecera)
    fuente = ImageFont.truetype(str(FONT_DIR / "Barlow-SemiBold.ttf"), 26)
    comando = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y"]
    for i, (nombre, titulo, _) in enumerate(variantes):
        dibujo.text((ancho * (i + .5), 27), titulo, anchor="mm", font=fuente, fill="#f6f2eb")
        comando.extend(["-i", str(carpeta / (nombre + ".mp4"))])
    cabecera.save(carpeta / "cabecera.png")
    filtros = ";".join(f"[{i}:v]scale={ancho}:-2[v{i}]" for i in range(n))
    entradas = "".join(f"[v{i}]" for i in range(n))
    filtros += f";{entradas}hstack=inputs={n}[mapas];[{n}:v][mapas]vstack=shortest=1"
    subprocess.run([*comando, "-loop", "1", "-framerate", str(OP.fps), "-i", str(carpeta / "cabecera.png"),
                    "-filter_complex", filtros, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "20",
                    "-movflags", "+faststart", str(carpeta / salida)], check=True)


def comparar():
    prep = preparar(OP, Path(".atlas-cache"), print, camara=CAMARA, con_terreno=True)
    with TemporaryDirectory(dir=DESTINO) as tmp:
        carpeta = Path(tmp)
        for nombre, _, atmosfera in (*VARIANTES, AGUA):
            print(f"Renderizando {nombre}…", flush=True)
            prep.visor(carpeta, OP, CAMARA, atmosfera)
            vuelo_final(carpeta / "escena.html", carpeta / (nombre + ".mp4"), OP, CAMARA, (1280, 720))
        componer(carpeta, VARIANTES, "comparativa.mp4", 640)
        componer(carpeta, (VARIANTES[0], AGUA), "reflejo.mp4", 800)
        for nombre in ("comparativa", "reflejo", *(v[0] for v in VARIANTES)):
            (carpeta / f"{nombre}.mp4").replace(DESTINO / f"{nombre}.mp4")


def actualizar_galeria(ejemplo: str = "bilbao") -> None:
    """Renderiza las dos ediciones del ejemplo y las instala en la galería."""
    cache = Path(".atlas-cache")
    opciones, camara = GALERIA[ejemplo]
    datos = adquirir(opciones.ciudad, cache)
    inventario = cargar(datos)
    atmosfera = Atmosfera(rasante=True, bruma=True, reflejo=True)
    with TemporaryDirectory(dir=DESTINO.parent) as tmp:
        for idioma, nombre in (("es", ejemplo), ("en", ejemplo + "-en")):
            op = replace(opciones, idioma=idioma, ambito="municipio")
            print(f"Timelapse · {idioma}", flush=True)
            carpeta = generar(op, camara, salida=Path(tmp) / nombre, cache=cache, preparado=(datos, inventario),
                              con_terreno=True, tono_terreno="grafito", atmosfera=atmosfera, progreso=print)
            print(f"Vuelo {op.hasta} · {idioma}", flush=True)
            vuelo_final(carpeta / "escena.html", carpeta / "vuelo.mp4", op, camara, dimensiones(op.orientacion))
        for carpeta in Path(tmp).iterdir():
            destino = DESTINO.parent / carpeta.name
            destino.mkdir(exist_ok=True)
            for archivo in carpeta.iterdir():
                archivo.replace(destino / archivo.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--galeria", nargs="?", const="bilbao", choices=tuple(GALERIA),
                        help="regenera el ejemplo municipal en castellano e inglés (por defecto, Bilbao)")
    ejemplo = parser.parse_args().galeria
    if ejemplo:
        actualizar_galeria(ejemplo)
    else:
        comparar()
