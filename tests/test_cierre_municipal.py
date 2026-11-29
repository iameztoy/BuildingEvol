"""La misma serie municipal en 2D/3D y dos planos cenitales con una pausa real."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
from playwright.sync_api import sync_playwright
from pyproj import Transformer
from shapely import box

from atlas.camara import Camara, CamaraPlana, EncuadreFinal, leer_camara
from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.generar import Opciones, generar
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios.municipal import vistas_municipales
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.generar import preparar
from visualizaciones.edificios3d.lamina import chrome_local


class DobleCierre(unittest.TestCase):
    def setUp(self):
        lonlat = (-2.93, 43.26)
        x, y = Transformer.from_crs(4326, 25830, always_xy=True).transform(*lonlat)
        inventario = Inventario(
            np.array(["sin_año", "barrio", "sur", "norte", "futuro"]),
            np.array([0, 1880, 1930, 2000, 2026]),
            np.array(
                [
                    box(x + i, y + i, x + i + 8, y + i + 9)
                    for i in (150, 0, -200, 600, 220)
                ]
            ),
            25830,
            {},
        )
        datos = Descarga(
            Municipio("12345", "Prueba", "", ""), "", "2026", Path("."), "", ""
        )
        self.fuente = datos, inventario
        self.op = Opciones(
            "Prueba",
            1900,
            2025,
            centro=lonlat,
            ancho_km=0.1,
            acumulativo=True,
            idioma="en",
            mapa_base="clasico",
        )
        self.camara = Camara(cierre_cenital=True, cierre_municipal=True)
        self.oficial = {
            "fuente": "CartoCiudad · IGN",
            "bbox_m": (x - 300, y - 260, x + 900, y + 1100),
        }
        mock = patch(
            "visualizaciones.edificios.municipal._limite_oficial",
            return_value=self.oficial,
        )
        self.addCleanup(mock.stop)
        mock.start()
        volumenes = patch(
            "visualizaciones.edificios3d.generar.leer_volumenes",
            return_value=Volumenes(),
        )
        self.addCleanup(volumenes.stop)
        volumenes.start()

    def test_series_iguales_y_huellas_remotas(self):
        with (
            TemporaryDirectory() as tmp,
            patch("visualizaciones.edificios.generar.exportar_video"),
        ):
            raiz = Path(tmp)
            p = preparar(self.op, raiz, preparado=self.fuente, camara=self.camara)
            salida = generar(
                self.op,
                raiz / "salida",
                raiz,
                preparado=self.fuente,
                camara=CamaraPlana(cierre_cenital=True, cierre_municipal=True),
            )
            meta = json.loads((salida / "datos.json").read_text())
            self.assertEqual(p.seleccion.ids.tolist(), ["barrio"])
            self.assertEqual(p.vista.ids.tolist(), ["barrio", "sur", "norte", "futuro"])
            self.assertEqual(set(p.escena.anios), {1880, 1930, 2000})
            self.assertEqual(tuple(meta["bbox_m"]), p.vista.limites)
            self.assertEqual(meta["recuento_al_inicio"], 1)
            self.assertEqual(meta["recuento_al_final"], 3)
            self.assertEqual(meta["encuadre_sin_anio"], 1)
            self.assertEqual(meta["acumulado_por_anio"]["1930"], 2)
            self.assertEqual(meta["ambito_recuento"], "municipio_completo")
            self.assertTrue(box(*p.vista.limites).covers(box(*self.oficial["bbox_m"])))

    def test_cierres_anteriores_y_validacion(self):
        for plano in (True, False):
            self.assertEqual(leer_camara({}, plana=plano).segundos_cierre, 0)
            self.assertEqual(
                leer_camara({"cierre_cenital": True}, plana=plano).segundos_cierre, 4
            )
            for v in (True, "false", 1):
                with self.assertRaises(ValueError):
                    leer_camara({"cierre_municipal": v}, plana=plano)
        self.assertEqual(self.camara.segundos_cierre, 8)

    @unittest.skipUnless(chrome_local(), "Chromium necesario para verificar el encuadre WebGL")
    def test_solo_el_ultimo_plano_cambia_y_conserva_el_municipio(self):
        ancla = EncuadreFinal(.60, .55)
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            raiz = Path(tmp)
            browser = pw.chromium.launch(executable_path=chrome_local(), chromium_sandbox=True,
                                         args=["--enable-unsafe-swiftshader"])
            for formato, w, h in (("horizontal", 640, 360), ("vertical", 360, 640)):
                op = replace(self.op, orientacion=formato)
                muestras = []
                auto_municipal = preparar(op, raiz, preparado=self.fuente, camara=self.camara)
                a, b, c, d = auto_municipal.base_cierre
                sur = self.fuente[1].geometrias[2].centroid
                alto = max(d-b, (c-a)*h/w) / 8
                libre = EncuadreFinal(.5 + ((a+c)/2-sur.x)/(alto*w/h), .5 + (sur.y-(b+d)/2)/alto, 8)
                for final, ambito in ((None, "municipio"), (ancla, "municipio"), (libre, "encuadre"), (libre, "municipio")):
                    op = replace(op, ambito=ambito)
                    camara = replace(self.camara, encuadre_final=final)
                    p = preparar(op, raiz, preparado=self.fuente, camara=camara)
                    if final == libre:
                        self.assertEqual(p.vista.ids.tolist(), ["sur"])
                        self.assertEqual(set(p.escena.anios), {1880, 1930, 2000})
                    p.visor(raiz, op, camara)
                    pag = browser.new_page(viewport={"width": w, "height": h}, offline=True)
                    pag.goto((raiz / "escena.html").as_uri() + "#export")
                    pag.wait_for_function("() => !!window.atlasFilm")
                    muestras.append(pag.evaluate("""() => {
                      const proto = AtlasThree.PerspectiveCamera.prototype, update = proto.updateProjectionMatrix;
                      let cam;
                      proto.updateProjectionMatrix = function() { update.call(this); cam = this; };
                      return [0, 1, 1.5, 1.5625, 2].map(t => {
                        atlasFilm(t);
                        const {este, norte, ancho, alto} = cfg.mapaMunicipal;
                        const pantalla = (x,y) => {
                          const p = cam.position.clone().set(x,0,-y).project(cam);
                          return [(p.x+1)/2,(1-p.y)/2];
                        };
                        return {cam: [...cam.position.toArray(), ...cam.projectionMatrix.elements],
                          centro: pantalla(este,norte), esquinas: [pantalla(este-ancho/2,norte-alto/2),pantalla(este+ancho/2,norte+alto/2)],
                          cuenta: document.querySelector('#cantidad').textContent};
                      });
                    }"""))
                    pag.close()
                auto, manual, recorte, municipio = muestras
                self.assertEqual([f["cam"] for f in recorte], [f["cam"] for f in municipio])
                self.assertEqual([f["cuenta"] for f in municipio], [f["cuenta"] for f in auto])
                self.assertEqual(auto[:-1], manual[:-1])
                self.assertEqual(auto[-1]["cuenta"], manual[-1]["cuenta"])
                np.testing.assert_allclose(manual[-1]["centro"], [ancla.x, ancla.y], atol=1e-6)
                esquinas = np.array(manual[-1]["esquinas"])
                self.assertTrue(np.all((esquinas >= -1e-6) & (esquinas <= 1+1e-6)))
                for normal, acercado in zip(auto[:-1], recorte[:-1]):
                    np.testing.assert_allclose(acercado["cam"], normal["cam"])
                self.assertEqual(recorte[-1]["cuenta"], "1")
                np.testing.assert_allclose(recorte[-1]["centro"], [libre.x, libre.y], atol=1e-6)
                np.testing.assert_allclose(np.diff(recorte[-1]["esquinas"], axis=0),
                                           8*np.diff(auto[-1]["esquinas"], axis=0), atol=1e-6)
            browser.close()

    def test_municipio_sin_limite_oficial_y_sin_barrio_elegido(self):
        datos, inv = self.fuente
        original = encuadrar(inv, None, None)
        with patch(
            "visualizaciones.edificios.municipal._limite_oficial", return_value=None
        ):
            barrio, ciudad, fuente = vistas_municipales(datos, original, Path("."))
        self.assertEqual(fuente["fuente"], "inventario_municipal")
        np.testing.assert_allclose(ciudad.limites, original.limites)
        self.assertEqual(ciudad.ids.tolist(), original.ids.tolist())
        self.assertTrue(box(*ciudad.limites).contains(box(*barrio.limites)))

    @unittest.skipUnless(
        chrome_local(), "Chromium necesario para verificar el encuadre WebGL"
    )
    def test_pausa_y_aperturas_descentradas(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            raiz = Path(tmp)
            p = preparar(self.op, raiz, preparado=self.fuente, camara=self.camara)
            p.visor(raiz, self.op, self.camara)
            browser = pw.chromium.launch(
                executable_path=chrome_local(),
                chromium_sandbox=True,
                args=["--enable-unsafe-swiftshader"],
            )
            for w, h in ((1080, 1920), (1920, 1080)):
                pag = browser.new_page(viewport={"width": w, "height": h}, offline=True)
                pag.goto((raiz / "escena.html").as_uri() + "#export")
                pag.wait_for_function("() => !!window.atlasFilm")
                muestras = pag.evaluate("""() => {
                  const proto=AtlasThree.PerspectiveCamera.prototype, update=proto.updateProjectionMatrix;
                  let cam;
                  proto.updateProjectionMatrix=function(){update.call(this);cam=this;};
                  return [0,4,4.25,4.5,4.51,6,8].map(s=>{
                    atlasFilm(1+s/8);
                    const mapa=s===8?cfg.mapaMunicipal:cfg.mapaCenital;
                    const centro=cam.position.clone().set(mapa.este||0,17,-(mapa.norte||0)).project(cam);
                    const corner=cam.position.clone().set((mapa.este||0)+mapa.ancho/2,17,-(mapa.norte||0)-mapa.alto/2).project(cam);
                    return {pos:cam.position.toArray(), matrix:cam.projectionMatrix.toArray(),
                      sinRecorte:getComputedStyle(document.querySelector('#mapa')).clipPath === 'none',
                      error:Math.max(Math.abs(centro.x),Math.abs(centro.y),Math.abs(Math.max(corner.x,corner.y)-1)),
                      n:document.querySelector('#cantidad').textContent};
                  });
                }""")
                for i in (2, 3):
                    self.assertEqual(muestras[1], muestras[i])
                self.assertTrue(all(m["sinRecorte"] for m in muestras))
                self.assertLess(muestras[1]["error"], 1e-5)
                self.assertLess(muestras[-1]["error"], 1e-5)
                self.assertGreater(muestras[-1]["pos"][1], muestras[5]["pos"][1])
                self.assertGreater(muestras[5]["pos"][1], muestras[4]["pos"][1])
                self.assertTrue(all(v["n"] == "3" for v in muestras))
                pag.close()
            browser.close()
