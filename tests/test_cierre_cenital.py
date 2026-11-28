"""Continuidad de la cámara Three.js y encuadre de las cuatro esquinas al terminar."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from playwright.sync_api import sync_playwright
from pyproj import Transformer
from shapely import box

from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.generar import preparar
from visualizaciones.edificios3d.lamina import chrome_local
from visualizaciones.edificios3d.visor import guardar_visor


class CierreCenital(unittest.TestCase):
    def test_area_final_y_huellas_enteras_con_dos_puntos_de_partida(self):
        centro = (-2.93, 43.26)
        cx, cy = Transformer.from_crs(4326, 25830, always_xy=True).transform(*centro)
        def casa(oeste, este):
            return box(cx + oeste, cy, cx + este, cy + 3)
        ids = np.array(["sin-fecha", "cruza-inicio", "nueva", "toca-final", "contexto", "cruza-entorno", "posterior"])
        anios = np.array([0, 1880, 1930, 1940, 1990, 2000, 2026])
        inv = Inventario(ids, anios, np.array([casa(65, 67), casa(46, 61), casa(74, 84), casa(80, 86),
                                               casa(90, 96), casa(196, 209), casa(18, 20)]), 25830, {})
        datos = Descarga(Municipio("12345", "Barrio", "", ""), "", "2026", Path("."), "", "", DGC)
        op = Opciones("Barrio", 1900, 2025, centro=centro, ancho_km=.1, mapa_base="clasico")
        with patch("visualizaciones.edificios3d.generar.leer_volumenes", return_value=Volumenes()):
            for pose in (Posicion(-.3, .1, -60, 39, 1.4), Posicion(.7, -.4, 127, 65, 2.5)):
                p = preparar(op, Path("."), preparado=(datos, inv), camara=Camara(inicio=pose, cierre_cenital=True))
                self.assertEqual(p.seleccion.ids.tolist(), ["cruza-inicio", "posterior"])
                self.assertEqual(p.vista.ids.tolist(), ["cruza-inicio", "nueva", "posterior"])
                self.assertEqual(p.vista.sin_fecha, 1)
                self.assertEqual(p.edificios_entorno, 3)
                for anio, xmax in ((1880, 61), (1930, 84), (2000, 209)):
                    self.assertAlmostEqual(p.escena.vertices[p.escena.anios == anio, :, 0].max(), xmax)
            habitual = preparar(op, Path("."), preparado=(datos, inv))
            self.assertEqual(habitual.vista.ids.tolist(), habitual.seleccion.ids.tolist())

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
                    # Cada vértice geográfico del área estadística cae en el borde real
                    # del mapa, también en las azoteas. Lo exterior queda fuera de imagen.
                    error = pagina.evaluate(r"""() => {
                      const c = window.camaraPrueba, w = innerWidth, h = innerHeight;
                      const [t, r=t, b=t, l=r] = document.querySelector('#mapa').style.clipPath
                        .match(/[-.\d]+%/g).map(v => parseFloat(v) / 100);
                      return Math.max(...[-1,1].flatMap(x => [-1,1].flatMap(norte => [0,17].map(altura => {
                        const p = c.position.clone().set(x * cfg.mapaCenital.ancho/2, altura,
                                                       -norte * cfg.mapaCenital.alto/2).project(c);
                        return Math.max(Math.abs(w*((1+p.x)/2 - (x > 0 ? 1-r : l))),
                                        Math.abs(h*((1-p.y)/2 - (norte > 0 ? t : 1-b))));
                      }))));
                    }""")
                    self.assertLess(error, .02)
                    pagina.close()
            navegador.close()
