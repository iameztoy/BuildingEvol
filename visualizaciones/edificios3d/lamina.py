"""Cámara de exportación. Chromium captura la misma escena Three.js que abre el lector."""

import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from PIL import Image
from playwright.sync_api import Error, sync_playwright

from atlas.exportacion import TAM


def chrome_local():
    rutas = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(variable):
            rutas.append(
                Path(os.environ[variable]) / "Google/Chrome/Application/chrome.exe"
            )
    return next((str(p) for p in rutas if p.is_file()), None) or next(
        (
            ruta
            for n in ("google-chrome", "chromium", "chromium-browser")
            if (ruta := shutil.which(n))
        ),
        None,
    )


@contextmanager
def capturar(archivo, tr, tam=TAM, *, anio_fijo: int | None = None):
    with sync_playwright() as p:
        ejecutable = chrome_local()
        # Un entorno sin Chrome obtiene el navegador gestionado y lo reutiliza en posteriores ediciones.
        if not ejecutable and not Path(p.chromium.executable_path).is_file():
            subprocess.run(
                [sys.executable, "-m", "playwright", "install", "chromium"], check=True
            )
        try:
            navegador = p.chromium.launch(
                executable_path=ejecutable or p.chromium.executable_path,
                chromium_sandbox=True,
                headless=True,
                args=["--enable-unsafe-swiftshader"],
            )
        except Error as exc:
            raise RuntimeError(
                tr("No se pudo iniciar Chromium para renderizar la escena 3D.")
            ) from exc
        try:
            pagina = navegador.new_page(
                viewport={"width": tam[0], "height": tam[1]}, device_scale_factor=1
            )
            pagina.goto(archivo.resolve().as_uri() + "#export", wait_until="load")
            pagina.wait_for_function(
                "() => Boolean(window.atlasFilm || window.atlasError)", timeout=180000
            )
            error = pagina.evaluate("window.atlasError")
            if error:
                raise RuntimeError(
                    tr("El motor 3D no pudo dibujar la escena.") + " " + error
                )

            def dibujar(t):
                pagina.evaluate("([t, anio]) => window.atlasFilm(t, undefined, anio)", [t, anio_fijo])
                imagen = pagina.screenshot(type="jpeg", quality=97, timeout=120000)
                return Image.open(BytesIO(imagen)).convert("RGB")

            yield dibujar
        except Error as exc:
            raise RuntimeError(
                tr("El motor 3D no pudo dibujar la escena.") + " " + str(exc)
            ) from exc
        finally:
            navegador.close()
