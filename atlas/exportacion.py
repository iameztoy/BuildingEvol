"""Ediciones atómicas y secuencias de vídeo compartidas por las visualizaciones."""

import os
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
import imageio_ffmpeg
from PIL import Image
from .formato import TAM

FPS = 30
FPS_MIN = 1
FPS_MAX = 120


def validar_fps(fps: int) -> int:
    """Admite frecuencias enteras; la duración solicitada sigue expresada en segundos."""
    if type(fps) is not int or not FPS_MIN <= fps <= FPS_MAX:
        raise ValueError(f"Los fps deben ser un entero entre {FPS_MIN} y {FPS_MAX}.")
    return fps


def pasos_animados(segundos: int, fps: int) -> int:
    return segundos * fps - 2 * fps - fps // 2


def secuencia(
    carpeta: Path,
    portada: Image.Image,
    dibujar: Callable[[int], Image.Image],
    primero: int,
    ultimo: int,
    segundos: int,
    fps: int = FPS,
    *, intro_portada: bool = True,
) -> None:
    """Compone un año por paso, conservando la portada y el cierre."""
    validar_fps(fps)
    if portada.size not in (TAM, TAM[::-1]) or portada.mode != "RGB" or not 5 <= segundos <= 120 or primero > ultimo:
        raise ValueError("Dimensiones, periodo o duración de vídeo inválidos.")
    portada.save(carpeta / "portada.jpg", quality=95, subsampling=0)
    archivo = str(carpeta / "timelapse.mp4")
    escritor = imageio_ffmpeg.write_frames(
        archivo,
        portada.size,
        fps=fps,
        codec="libx264",
        pix_fmt_out="yuv420p",
        macro_block_size=1,
        quality=None,
        ffmpeg_log_level="error",
        output_params=["-crf", "17", "-preset", "fast", "-threads", "4", "-movflags", "+faststart"],
    )
    total = segundos * fps
    intro, cierre = fps, fps + fps // 2
    movimiento = pasos_animados(segundos, fps)
    try:
        escritor.send(None)
        imagen = (portada if intro_portada else dibujar(primero)).tobytes()
        for _ in range(intro):
            escritor.send(imagen)
        anterior = None
        for i in range(movimiento):
            anio = primero + (ultimo - primero) * i // (movimiento - 1)
            if anio != anterior:
                imagen = dibujar(anio).tobytes()
                anterior = anio
            escritor.send(imagen)
        for _ in range(cierre):
            escritor.send(imagen)
    finally:
        escritor.close()
    real, _ = imageio_ffmpeg.count_frames_and_secs(archivo)
    if real != total:
        raise RuntimeError(f"Vídeo incompleto. Se esperaban {total} fotogramas y se leyeron {real}.")


def guardar_edicion(destino: Path, escribir: Callable[[Path], None]) -> Path:
    """Prepara el conjunto en el mismo volumen y lo publica con nombre disponible."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destino.parent, prefix=".atlas-") as temporal:
        carpeta = Path(temporal) / "edicion"
        carpeta.mkdir()
        escribir(carpeta)
        candidato = destino
        indice = 1
        while True:
            if not candidato.exists():
                try:
                    os.rename(carpeta, candidato)
                    return candidato.resolve()
                except OSError:
                    if not candidato.exists():
                        raise
            indice += 1
            candidato = destino.with_name(f"{destino.name}-{indice}")
