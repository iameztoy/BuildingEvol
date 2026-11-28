"""Ediciones atómicas y secuencias de vídeo compartidas por las visualizaciones."""

import os
import logging
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import imageio_ffmpeg
from PIL import Image
from .formato import TAM
from .idiomas import traductor

FPS = 30
FPS_MIN = 1
FPS_MAX = 120


@dataclass(frozen=True)
class AvanceVideo:
    enviados: int
    total: int
    segundos_restantes: int | None = None


ObservadorVideo = Callable[[AvanceVideo], None]


def progreso_terminal(idioma: str) -> ObservadorVideo:
    tr = traductor(idioma)
    ultimo_aviso = float("-inf")
    estimacion_publicada = False

    def informar(avance: AvanceVideo):
        nonlocal ultimo_aviso, estimacion_publicada
        if avance.enviados == avance.total:
            logging.info(tr("Comprobando el vídeo y guardando los archivos…"))
            return
        ahora = monotonic()
        primera_estimacion = avance.segundos_restantes is not None and not estimacion_publicada
        if primera_estimacion or ahora - ultimo_aviso >= 5:
            ultimo_aviso = ahora
            texto = tr("{hechos}/{total} fotogramas").format(hechos=avance.enviados, total=avance.total)
            if avance.segundos_restantes is not None:
                estimacion_publicada = True
                texto += " · " + tr("Tiempo de renderizado restante") + f" ≈ {avance.segundos_restantes} s"
            logging.info("%d %% · %s", 100 * avance.enviados // avance.total, texto)

    return informar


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
    *, intro_portada: bool = True, segundos_extra: int = 0, al_avanzar: ObservadorVideo | None = None,
) -> None:
    """Compone un año por paso, conservando la portada y el cierre."""
    validar_fps(fps)
    if (portada.size not in (TAM, TAM[::-1]) or portada.mode != "RGB" or not 5 <= segundos <= 120
            or type(segundos_extra) is not int or segundos_extra < 0 or primero > ultimo):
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
    total = (segundos + segundos_extra) * fps
    intro, cierre = fps, fps + fps // 2
    movimiento = pasos_animados(segundos + segundos_extra, fps)
    dibujos_previstos = min(movimiento, ultimo - primero + 1)
    enviados = dibujos = 0
    tiempo_envio = tiempo_dibujo = 0.0
    ultimo_aviso = monotonic()

    def enviar(imagen: bytes):
        nonlocal enviados, tiempo_envio, ultimo_aviso
        inicio = monotonic()
        escritor.send(imagen)
        ahora = monotonic()
        tiempo_envio += ahora - inicio
        enviados += 1
        if al_avanzar and (ahora - ultimo_aviso >= 0.4 or enviados == total):
            ultimo_aviso = ahora
            restante = None
            # Los cuadros repetidos sólo se envían. Un nuevo cuadro 3D también se dibuja.
            if enviados < total and dibujos >= min(3, dibujos_previstos) and tiempo_envio + tiempo_dibujo >= 1:
                restante = ceil(tiempo_envio / enviados * (total - enviados)
                                + tiempo_dibujo / dibujos * (dibujos_previstos - dibujos))
            al_avanzar(AvanceVideo(enviados, total, restante))

    try:
        if al_avanzar:
            al_avanzar(AvanceVideo(0, total))
        escritor.send(None)
        imagen = (portada if intro_portada else dibujar(primero)).tobytes()
        for _ in range(intro):
            enviar(imagen)
        anterior = None
        for i in range(movimiento):
            anio = primero + (ultimo - primero) * i // (movimiento - 1)
            if anio != anterior:
                inicio_dibujo = monotonic()
                imagen = dibujar(anio).tobytes()
                tiempo_dibujo += monotonic() - inicio_dibujo
                dibujos += 1
                anterior = anio
            enviar(imagen)
        for _ in range(cierre):
            enviar(imagen)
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
