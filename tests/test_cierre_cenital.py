"""Continuidad de la cámara Three.js y encuadre de las cuatro esquinas al terminar."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from playwright.sync_api import sync_playwright
from pyproj import Transformer
from shapely import box

from atlas.camara import EncuadreFinal, leer_camara
from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.generar import preparar, vista_cenital
from visualizaciones.edificios3d.lamina import chrome_local
from visualizaciones.edificios3d.visor import guardar_visor


class CierreCenital(unittest.TestCase):
    def test_municipio_con_edificios_anteriores_al_primer_edificio_del_barrio(self):
        centro = (-2.93, 43.26)
        x, y = Transformer.from_crs(4326, 25830, always_xy=True).transform(*centro)
        inv = Inventario(np.array(["lejos", "barrio"]), np.array([1900, 2000]),
                         np.array([box(x+900, y, x+910, y+10), box(x, y, x+10, y+10)]), 25830, {})
        datos = Descarga(Municipio("12345", "Barrio", "", ""), "", "2025", Path("."), "", "", DGC)
        op = Opciones("Barrio", 1900, 1950, centro=centro, ancho_km=.1, mapa_base="clasico")
        p = preparar(op, Path("."), preparado=(datos, inv))
        self.assertEqual(p.escena.vertices.shape, (0, 3, 3))
        self.assertEqual(p.censo.anios.searchsorted(p.fin, side="right"), 1)

    def test_encuadre_manual_selecciona_el_nuevo_censo_a_la_misma_escala(self):
        centro = (-2.93, 43.26)
        x, y = Transformer.from_crs(4326, 25830, always_xy=True).transform(*centro)
        inv = Inventario(np.array(["oeste", "centro", "este"]), np.array([1900, 1920, 2000]),
                         np.array([box(x+i, y, x+i+2, y+2) for i in (-130, 0, 100)]), 25830, {})
        datos = Descarga(Municipio("12345", "Prueba", "", ""), "", "2025", Path("."), "", "")
        op = Opciones("Prueba", 1900, 2025, centro=centro, ancho_km=.1, orientacion="horizontal", mapa_base="clasico")
        with patch("visualizaciones.edificios3d.generar.leer_volumenes", return_value=Volumenes()):
            auto = preparar(op, Path("."), preparado=(datos, inv), camara=Camara(cierre_cenital=True))
            ancla = EncuadreFinal(.65, .5)
            manual = preparar(op, Path("."), preparado=(datos, inv), camara=Camara(cierre_cenital=True, encuadre_final=ancla))
        self.assertEqual(list(auto.vista.ids), ["centro", "este"])
        self.assertEqual(list(manual.vista.ids), ["oeste", "centro"])
        self.assertEqual(auto.seleccion.limites, manual.seleccion.limites)
        self.assertEqual(set(manual.escena.anios), {1900, 1920, 2000})
        np.testing.assert_allclose(manual.vista.limites, ancla.limites(auto.vista.limites, 16/9, False))
        self.assertAlmostEqual(manual.vista.limites[2]-manual.vista.limites[0], auto.vista.limites[2]-auto.vista.limites[0])

    def test_validacion_encuadre_final(self):
        for zoom in (False, 0, .24, 33, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                leer_camara({"cierre_cenital": True, "encuadre_final": {"x": .5, "y": .5, "aumento": zoom}})
        libre = leer_camara({"cierre_cenital": True, "encuadre_final": {"x": 1.3, "y": -.4, "aumento": 2}})
        self.assertEqual(libre.encuadre_final.limites((0,0,200,100), 2, False), (-30, -20, 70, 30))
        for valor in ({}, {"x": True, "y": .5}, {"x": .5, "y": float("nan")}, {"x": .2, "y": .7}):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                leer_camara({"cierre_cenital": True, "encuadre_final": valor})
        ancla = {"encuadre_final": {"x": .75, "y": .25}}
        with self.assertRaises(ValueError):
            leer_camara(ancla)
        with self.assertRaises(ValueError):
            leer_camara({"cierre_cenital": True, **ancla}, plana=True)
        self.assertIsNone(leer_camara({}).encuadre_final)

    def test_recuento_del_barrio_se_ajusta_al_formato_del_fotograma(self):
        centro = (-2.93, 43.26)
        cx, cy = Transformer.from_crs(4326, 25830, always_xy=True).transform(*centro)
        huellas = [box(cx+x, cy+y, cx+x+2, cy+y+2) for x,y in ((0,0), (0,105), (98,0), (180,0))]
        inv = Inventario(np.array(["centro", "norte", "este", "fuera"]), np.full(4, 2000), np.array(huellas), 25830, {})
        for formato, aspecto, ids in (("vertical", 9/16, ["centro","norte"]), ("horizontal", 16/9, ["centro","este"])):
            vista = vista_cenital(inv, centro, .1, orientacion=formato)
            a,b,c,d = vista.limites
            self.assertAlmostEqual((c-a)/(d-b), aspecto)
            self.assertEqual(vista.ids.tolist(), ids)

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
        op = Opciones("Barrio", 1900, 2025, centro=centro, ancho_km=.1, mapa_base="clasico", ambito="encuadre")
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
                      return {sinRecorte:getComputedStyle(document.querySelector('#mapa')).clipPath === 'none',
                              pos: c.position.toArray(), ori: c.quaternion.toArray(),
                              anio: document.querySelector('#fecha').value, n: document.querySelector('#cantidad').textContent};
                    })""")
                    for otra in (muestras[0], muestras[2]):
                        np.testing.assert_allclose(otra["pos"], muestras[1]["pos"], atol=1e-5)
                        np.testing.assert_allclose(otra["ori"], muestras[1]["ori"], atol=1e-8)
                    self.assertTrue(all(m["anio"] == "2025" and m["n"] == "2" for m in muestras[1:]))
                    alturas = [m["pos"][1] for m in muestras[2:]]
                    self.assertTrue(all(a < b for a, b in zip(alturas, alturas[1:])))
                    np.testing.assert_allclose(np.array(muestras[-1]["pos"])[[0, 2]], [0, 0], atol=1e-8)
                    # Centrado en el fotograma entero; la dimensión limitante llega al borde.
                    esquinas = pagina.evaluate("""() => {
                      const c = window.camaraPrueba;
                      return [0,17].flatMap(altura => [-1,1].flatMap(x => [-1,1].map(n => {
                        const p=c.position.clone().set(x*cfg.mapaCenital.ancho/2, altura, -n*cfg.mapaCenital.alto/2).project(c);
                        return [p.x,p.y];
                      })));
                    }""")
                    puntos = np.array(esquinas)
                    np.testing.assert_allclose(puntos[0:4], puntos[4:], atol=1e-6)
                    np.testing.assert_allclose(puntos.mean(axis=0), [0,0], atol=1e-6)
                    self.assertAlmostEqual(np.abs(puntos).max(), 1, places=5)
                    self.assertTrue(all(m["sinRecorte"] for m in muestras))
                    pagina.close()
            navegador.close()
