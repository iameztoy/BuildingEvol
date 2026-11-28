"""Continuidad de la cámara Three.js y encuadre de las cuatro esquinas al terminar."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from playwright.sync_api import sync_playwright
from shapely import box

from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.lamina import chrome_local
from visualizaciones.edificios3d.visor import guardar_visor


class CierreCenital(unittest.TestCase):
    @unittest.skipUnless(chrome_local(), "La prueba de proyección necesita Chromium")
    def test_continuidad_ultimo_anio_y_area_visible(self):
        ids = np.array(["a", "b"])
        inv = Inventario(ids, np.array([1900, 2025]), np.array([box(0, 0, 10, 12), box(35, 25, 41, 34)]), 25830, {})
        vista = encuadrar(inv, None, 0.16)
        escena = crear(vista, Volumenes({"a": 5, "b": 17}), 2025)
        datos = Descarga(Municipio("12345", "Barrio", "", ""), "", "2025", Path("."), "", "", DGC)
        camara = Camara(trayectoria="orbita-derecha", inicio=Posicion(0.3, -0.2, 171, 42, 2), cierre_cenital=True)

        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            guardar_visor(Path(tmp), escena, vista, "Barrio", datos, 1900, 2025, "es", str, "", camara, True)
            navegador = pw.chromium.launch(executable_path=chrome_local(), chromium_sandbox=True,
                                            args=["--enable-unsafe-swiftshader"])
            for w, h in ((1080, 1920), (1920, 1080)):
                with self.subTest(formato=(w, h)):
                    pagina = navegador.new_page(viewport={"width": w, "height": h})
                    pagina.goto((Path(tmp) / "escena.html").as_uri() + "#export")
                    pagina.wait_for_function("() => !!window.atlasFilm")
                    # Leer la proyección real del visor sin exponer la cámara en las ediciones.
                    pagina.evaluate("""() => {
                      const prototipo = AtlasThree.PerspectiveCamera.prototype, actualizar = prototipo.updateProjectionMatrix;
                      prototipo.updateProjectionMatrix = function() {
                        actualizar.call(this);
                        window.camaraPrueba = this;
                      };
                    }""")
                    muestras = pagina.evaluate("""() => [1-1e-5, 1, 1+1e-5, 1.25, 1.5, 1.75, 2].map(t => {
                      atlasFilm(t);
                      const c = window.camaraPrueba;
                      return {pos: c.position.toArray(), ori: c.quaternion.toArray(),
                              anio: document.querySelector('#fecha').value, n: document.querySelector('#cantidad').textContent};
                    })""")
                    for otra in (muestras[0], muestras[2]):
                        np.testing.assert_allclose(otra["pos"], muestras[1]["pos"], atol=1e-5)
                        np.testing.assert_allclose(otra["ori"], muestras[1]["ori"], atol=1e-8)
                    self.assertTrue(all(m["anio"] == "2025" and m["n"] == "2" for m in muestras[1:]))
                    alturas = [m["pos"][1] for m in muestras[2:]]
                    self.assertTrue(all(a < b for a, b in zip(alturas, alturas[1:])))
                    np.testing.assert_allclose(np.array(muestras[-1]["pos"])[[0, 2]], [0, 0], atol=1e-8)
                    esquinas_visibles = pagina.evaluate("""() => {
                      const c = window.camaraPrueba, lectura = document.querySelector('.lectura').getBoundingClientRect();
                      const arriba = document.querySelector('header').getBoundingClientRect().bottom;
                      return [-1, 1].every(x => [-1, 1].every(z => {
                        const p = c.position.clone().set(x * cfg.ancho / 2, 17, z * cfg.altoEncuadre / 2).project(c);
                        const u = (p.x + 1) * innerWidth / 2, v = (1 - p.y) * innerHeight / 2;
                        return u > 0 && u < innerWidth && v > arriba && v < innerHeight &&
                               (u > lectura.right || v < lectura.top);
                      }));
                    }""")
                    self.assertTrue(esquinas_visibles)
                    pagina.close()
            navegador.close()
