"""Desde la raíz: python -m ejemplo.edificios3d.atmosferas.comparar"""

from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from atlas.camara import Camara, EncuadreFinal
from atlas.estilo import FONT_DIR
from atlas.exportacion import pasos_animados
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios3d.generar import preparar
from visualizaciones.edificios3d.lamina import capturar
from visualizaciones.edificios3d.visor import Atmosfera

DESTINO = Path(__file__).resolve().parent
OP = Opciones("Bilbao", 1870, 2025, 8, (-2.9332, 43.2649), 1.2, fps=24, acumulativo=True,
              orientacion="horizontal", paleta="terracota", mapa_base="mineral", ambito="encuadre")
CAMARA = Camara(cierre_cenital=True, cierre_municipal=True, encuadre_final=EncuadreFinal(.64, .55, 2))
VARIANTES = (
    ("actual", "Estilo actual", Atmosfera()),
    ("rasante", "Luz rasante", Atmosfera(rasante=True)),
    ("bruma", "Luz rasante con bruma", Atmosfera(rasante=True, bruma=True)),
)


AGUA = ("solo-reflejo", "Reflejo tenue en la ría", Atmosfera(reflejo=True))


def renderizar(prep, carpeta, nombre, atmosfera):
    prep.visor(carpeta, OP, CAMARA, atmosfera)
    tam = (1280, 720)
    recorrido = pasos_animados(OP.segundos, OP.fps)
    cierre = CAMARA.segundos_cierre * OP.fps
    ruta = carpeta / (nombre + ".mp4")
    escritor = imageio_ffmpeg.write_frames(str(ruta), tam, fps=OP.fps, codec="libx264", quality=None,
        output_params=["-crf", "20", "-preset", "fast", "-movflags", "+faststart"])
    with capturar(carpeta / "escena.html", str, tam, anio_fijo=OP.hasta) as dibujar:
        try:
            escritor.send(None)
            for i in range(recorrido + cierre):
                t = i / (recorrido - 1) if i < recorrido else 1 + (i - recorrido + 1) / cierre
                imagen = dibujar(t).tobytes()
                repeticiones = 1
                if i == 0:
                    repeticiones += OP.fps
                if i == recorrido + cierre - 1:
                    repeticiones += OP.fps + OP.fps // 2
                for _ in range(repeticiones):
                    escritor.send(imagen)
        finally:
            escritor.close()
    if imageio_ffmpeg.count_frames_and_secs(str(ruta))[0] != (OP.segundos + CAMARA.segundos_cierre) * OP.fps:
        raise RuntimeError(f"Vídeo incompleto: {nombre}")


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


def main():
    prep = preparar(OP, Path(".atlas-cache"), print, camara=CAMARA, con_terreno=True)
    with TemporaryDirectory(dir=DESTINO) as tmp:
        carpeta = Path(tmp)
        for nombre, _, atmosfera in (*VARIANTES, AGUA):
            print(f"Renderizando {nombre}…", flush=True)
            renderizar(prep, carpeta, nombre, atmosfera)
        componer(carpeta, VARIANTES, "comparativa.mp4", 640)
        componer(carpeta, (VARIANTES[0], AGUA), "reflejo.mp4", 800)
        for nombre in ("comparativa", "reflejo", *(v[0] for v in VARIANTES)):
            (carpeta / f"{nombre}.mp4").replace(DESTINO / f"{nombre}.mp4")


if __name__ == "__main__":
    main()
