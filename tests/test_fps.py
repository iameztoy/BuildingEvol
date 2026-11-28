"""Verifica la frecuencia real, la duración y el último año en el MP4."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import imageio_ffmpeg
from PIL import Image

from atlas.exportacion import FPS, AvanceVideo, secuencia, validar_fps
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

    @patch("atlas.exportacion.TAM", (64, 96))
    def test_avance_y_estimacion_miden_dibujos_y_fotogramas_repetidos(self):
        portada = Image.new("RGB", (64, 96))
        tiempo = 0
        avisos = []

        def dibujar(_):
            nonlocal tiempo
            tiempo += 1
            return portada

        def enviar(datos):
            nonlocal tiempo
            if datos is not None:
                tiempo += 0.125

        with (tempfile.TemporaryDirectory() as tmp, patch("atlas.exportacion.monotonic", lambda: tiempo),
              patch("imageio_ffmpeg.write_frames") as escritor,
              patch("imageio_ffmpeg.count_frames_and_secs", return_value=(20, 5))):
            escritor.return_value.send.side_effect = enviar
            secuencia(Path(tmp), portada, dibujar, 0, 9, 5, fps=4, al_avanzar=avisos.append)

        self.assertEqual(avisos[0], AvanceVideo(0, 20))
        self.assertEqual(avisos[-1], AvanceVideo(20, 20))
        self.assertEqual([a.enviados for a in avisos], sorted({a.enviados for a in avisos}))
        self.assertIn(AvanceVideo(4, 20), avisos)  # Introducción repetida, aún sin estimación.
        # Tras tres dibujos quedan siete nuevos y trece envíos (7 + 13 × 0,125 s).
        self.assertIn(AvanceVideo(7, 20, 9), avisos)
