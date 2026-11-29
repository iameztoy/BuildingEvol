"""Regenera la prueba de Donostia con python -m ejemplo.edificios3d.panel_movil.comparar."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from atlas.estilo import FONT_DIR
from atlas.exportacion import pasos_animados, secuencia
from visualizaciones.edificios3d.lamina import capturar

DESTINO = Path(__file__).resolve().parent
SEGUNDOS = 22


def renderizar(origen: Path, carpeta: Path) -> None:
    """Aplica el panel a una copia de la escena publicada y alarga la cronología."""
    datos = json.loads((origen / "datos.json").read_text(encoding="utf-8"))
    html = (origen / "escena.html").read_text(encoding="utf-8")
    panel = (DESTINO / "panel.html").read_text(encoding="utf-8")
    visor = carpeta / "escena.html"
    visor.write_text(html.replace("</body>", panel + "</body>"), encoding="utf-8")
    fps = datos["fps"]
    cierre = datos["segundos"] - datos["opciones"]["segundos"]
    pasos = pasos_animados(SEGUNDOS - cierre, fps)
    pasos_cierre = cierre * fps

    with capturar(visor, str, tuple(datos["pixeles"])) as dibujar:
        def fotograma(i: int) -> Image.Image:
            if i < pasos:
                return dibujar(i / (pasos - 1))
            return dibujar(1 + (i - pasos + 1) / pasos_cierre)

        secuencia(carpeta, dibujar(2), fotograma, 0, pasos + pasos_cierre - 1,
                  SEGUNDOS - cierre, fps, intro_portada=False, segundos_extra=cierre)


def componer(origen: Path, carpeta: Path, idioma: str) -> None:
    """Apila las dos películas a velocidad real y sostiene el último plano de la más corta."""
    datos = json.loads((origen / "datos.json").read_text(encoding="utf-8"))
    es = idioma == "es"
    original = datos["segundos"]
    fps = datos["fps"]
    rotulos = [("Panel detallado" if es else "Detailed panel", original),
               ("Panel móvil" if es else "Mobile panel", SEGUNDOS)]
    # Separar la cartela del mapa permite ver el encuadre completo en las dos versiones.
    for i, (titulo, segundos) in enumerate(rotulos):
        cabecera = Image.new("RGB", (1080, 67), "#14232c")
        dibujo = ImageDraw.Draw(cabecera)
        fuente = ImageFont.truetype(str(FONT_DIR / "Barlow-SemiBold.ttf"), 36)
        dibujo.text((32, 31), titulo, font=fuente, fill="#f2f3ed", anchor="lm")
        dibujo.text((1048, 31), f"{segundos} s", font=fuente, fill="#efbb85", anchor="rm")
        cabecera.save(carpeta / f"rotulo-{i}.png")
    filtros = (
        "[0:v]scale=1080:608,setsar=1[a];"
        "[1:v]scale=1080:608,setsar=1[b];"
        f"[2:v][a][3:v][b]vstack=inputs=4:shortest=0,fps={fps}[comparativa]"
    )
    comando = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y",
               "-i", str(origen / "timelapse.mp4"), "-i", str(carpeta / "timelapse.mp4")]
    for i in range(len(rotulos)):
        comando.extend(["-loop", "1", "-framerate", str(fps), "-i", str(carpeta / f"rotulo-{i}.png")])
    subprocess.run([*comando, "-filter_complex", filtros, "-map", "[comparativa]", "-frames:v", str(SEGUNDOS*fps),
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-movflags",
                    "+faststart", str(carpeta / "comparativa.mp4")], check=True)
    if imageio_ffmpeg.count_frames_and_secs(str(carpeta / "comparativa.mp4")) != (SEGUNDOS*fps, SEGUNDOS):
        raise RuntimeError("La comparativa no tiene la duración prevista.")


def main() -> None:
    for idioma, sufijo in (("es", ""), ("en", "-en")):
        origen = DESTINO.parent / ("donostia" + sufijo)
        with TemporaryDirectory(dir=DESTINO) as tmp:
            carpeta = Path(tmp)
            print(f"Donostia · {idioma} · 22 s", flush=True)
            renderizar(origen, carpeta)
            componer(origen, carpeta, idioma)
            (carpeta / "timelapse.mp4").replace(DESTINO / f"donostia-22s{sufijo}.mp4")
            (carpeta / "comparativa.mp4").replace(DESTINO / f"comparativa{sufijo}.mp4")


if __name__ == "__main__":
    main()
