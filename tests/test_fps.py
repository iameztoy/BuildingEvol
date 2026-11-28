"""Verifica la frecuencia real, la duración y el último año en el MP4."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import imageio_ffmpeg
from PIL import Image

from atlas.exportacion import FPS, secuencia, validar_fps
from atlas.formato import dimensiones


class FrecuenciaVideo(unittest.TestCase):
    def test_valores_de_formulario_y_api(self):
        self.assertEqual(validar_fps(FPS), 30)
        self.assertEqual(validar_fps(120), 120)
        for valor in (0, -2, 121, 23.976, True, None, "24"):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                validar_fps(valor)

    @patch("atlas.exportacion.TAM", (64, 96))
    def test_mp4_a_frecuencias_distintas(self):
        for fps, tam in [(1, (64, 96)), (25, (96, 64)), (60, (64, 96))]:
            portada = Image.new("RGB", tam)
            with self.subTest(fps=fps, tam=tam), tempfile.TemporaryDirectory() as tmp:
                anios = []
                def dibujar(anio):
                    anios.append(anio)
                    return portada
                secuencia(Path(tmp), portada, dibujar, 1990, 2025, 5, fps=fps)
                ruta = str(Path(tmp) / "timelapse.mp4")
                lector = imageio_ffmpeg.read_frames(ruta)
                try:
                    meta = next(lector)
                    self.assertEqual(meta["fps"], fps)
                    self.assertEqual(meta["size"], tam)
                    with Image.open(Path(tmp) / "portada.jpg") as guardada:
                        self.assertEqual(guardada.size, tam)
                finally:
                    lector.close()
                self.assertEqual(imageio_ffmpeg.count_frames_and_secs(ruta), (fps * 5, 5.0))
                self.assertEqual((anios[0], anios[-1]), (1990, 2025))

    def test_dimensiones_de_las_ediciones(self):
        self.assertEqual(dimensiones("vertical"), (1080, 1920))
        self.assertEqual(dimensiones("horizontal"), (1920, 1080))
        for formato in (None, "", "cuadrado", True):
            with self.subTest(formato=formato), self.assertRaises(ValueError):
                dimensiones(formato)
