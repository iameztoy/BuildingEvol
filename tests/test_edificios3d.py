"""Regresiones del relieve, la cronología y los controles de cámara."""

import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import shapely
from playwright.sync_api import sync_playwright
from pyproj import Transformer
from shapely import Polygon, box

from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import BIZKAIA, DGC
from visualizaciones.edificios.mapa import COLORES, ETIQUETAS, encuadrar
from visualizaciones.edificios3d.alturas import Volumenes, leer_volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion, leer_camara
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.generar import REVISION_COLOR
from visualizaciones.edificios3d.lamina import chrome_local
from visualizaciones.edificios3d.visor import Atmosfera, WEB, guardar_visor


class Edificios3D(unittest.TestCase):
    @unittest.skipUnless(chrome_local(), "El explorador necesita Chrome o Chromium con WebGL")
    def test_panel_separado_y_pantalla_completa_en_bilbao(self):
        archivo = Path(__file__).resolve().parents[1] / "ejemplo/edificios3d/bilbao-cierre-municipal.html"
        with sync_playwright() as pw:
            navegador = pw.chromium.launch(executable_path=chrome_local(), chromium_sandbox=True,
                                           args=["--enable-unsafe-swiftshader"])
            pag = navegador.new_page(offline=True)
            pag.goto(archivo.as_uri())
            pag.wait_for_function("() => !!window.atlasFilm")
            pag.evaluate("atlasFilm(.5)")
            estado = pag.locator("#fecha, #cantidad").all_text_contents()
            selector = pag.get_by_role("combobox", name="Vista de los datos")
            for ancho, alto in ((1280, 720), (390, 844)):
                with self.subTest(ancho=ancho):
                    pag.set_viewport_size({"width": ancho, "height": alto})
                    selector.select_option("flotante")
                    self.assertEqual(pag.locator("#mapa").bounding_box(),
                                     {"x": 0, "y": 0, "width": ancho, "height": alto})
                    selector.select_option("separado")
                    mapa = pag.locator("#mapa").bounding_box()
                    panel = pag.locator(".consola").bounding_box()
                    if ancho > alto:
                        self.assertLessEqual(panel["x"] + panel["width"], mapa["x"])
                    else:
                        self.assertLessEqual(mapa["y"] + mapa["height"], panel["y"])
                    selector.select_option("mapa")
                    self.assertTrue(pag.locator("#ficha").is_hidden())
                    self.assertEqual(pag.locator("#mapa").bounding_box()["width"], ancho)
                    self.assertTrue(pag.locator("#play").is_visible())
                    selector.select_option("flotante")
                    self.assertEqual(pag.locator("#fecha, #cantidad").all_text_contents(), estado)
            pag.get_by_role("button", name="Pantalla completa", exact=True).click()
            pag.wait_for_function("document.fullscreenElement === document.getElementById('escena')")
            pag.get_by_role("button", name="Salir de pantalla completa").click()
            pag.wait_for_function("!document.fullscreenElement")
            pag.evaluate("atlasFilm(2)")
            self.assertEqual(pag.locator("#cantidad").text_content(), "13.720")
            navegador.close()

    def test_union_por_identificador_y_plantas_positivas(self):
        with TemporaryDirectory() as tmp:
            for fuente, nombre, tipo, ids in [
                (
                    DGC,
                    "A.ES.SDGC.BU.12345.buildingpart.gml",
                    "BuildingPart",
                    ["A_part3", "A_part1", "A_part2", "B_part1", "C_part1"],
                ),
                (BIZKAIA, "ES.BFA.BU.gml", "Building", ["X", "A", "Y", "B", "C"]),
            ]:
                xml = '<g:FeatureCollection xmlns:g="http://www.opengis.net/gml/3.2">'
                poligono = '<g:Polygon srsName="EPSG:25830"><g:exterior><g:LinearRing><g:posList>0 0 2 0 2 2 0 2 0 0</g:posList></g:LinearRing></g:exterior></g:Polygon>'
                for ident, plantas in zip(ids, ["2", "5", "3", "", "0"]):
                    xml += (
                        f'<g:featureMember><{tipo} g:id="{ident}"><numberOfFloorsAboveGround>'
                        f"{plantas}</numberOfFloorsAboveGround>{poligono}</{tipo}></g:featureMember>"
                    )
                with zipfile.ZipFile(Path(tmp) / "datos.zip", "w") as z:
                    z.writestr(nombre, xml + "</g:FeatureCollection>")
                d = Descarga(
                    Municipio("12345", "Ciudad", "", ""),
                    "",
                    "2026",
                    Path(tmp) / "datos.zip",
                    "",
                    "",
                    fuente,
                )
                with self.subTest(fuente=fuente):
                    vol = leer_volumenes(
                        d, dict.fromkeys(["A", "B", "C"], box(0, 0, 1, 1)), 25830
                    )
                    self.assertEqual(vol.alturas, {"A": 15.0})
                    if fuente == DGC:
                        self.assertEqual(
                            sorted(h for _, h in vol.partes["A"]), [6, 9, 15]
                        )
                        self.assertTrue(all(g.area == 1 for g, _ in vol.partes["A"]))

    def test_patio_altura_desconocida_y_corte_temporal(self):
        pol = Polygon(
            box(0, 0, 30, 30).exterior.coords, [box(5, 5, 10, 10).exterior.coords]
        )
        geoms = np.array(
            [box(-2, -2, -1, -1), pol, box(32, 0, 35, 4), box(12, 35, 18, 40)]
        )
        inv = Inventario(
            np.array(["sin año", "casa", "suelo", "futuro"]),
            np.array([0, 1930, 1990, 2020]),
            geoms,
            25830,
            {},
        )
        vista = encuadrar(inv, None, None)
        escena = crear(vista, Volumenes({"casa": 8, "futuro": 15}), 2000)
        self.assertEqual(escena.anios.max(), 1990)
        techo = escena.vertices[
            (escena.anios == 1930) & (escena.vertices[:, :, 2] == 8).all(axis=1)
        ]
        cubierta = shapely.union_all([Polygon(t[:, :2]) for t in techo])
        self.assertAlmostEqual(cubierta.area, 875.0, places=3)
        self.assertEqual(len(cubierta.interiors), 1)
        self.assertTrue(np.all(escena.vertices[escena.anios == 1990, :, 2] == 0))

        self.assertTrue(np.all(np.diff(escena.anios) >= 0))

    def test_camara_valida_antes_de_renderizar(self):
        self.assertEqual(Camara("fijo", "fijo").zoom, "fijo")
        for zoom, barrido in [("bad", "fijo"), ("fijo", []), (None, "este-oeste")]:
            with self.assertRaises(ValueError):
                Camara(zoom, barrido)

    def test_seleccion_de_atmosfera(self):
        self.assertEqual(Atmosfera.leer({}), Atmosfera())
        self.assertEqual(Atmosfera.leer({"rasante": True}), Atmosfera(rasante=True))
        for invalido in (None, [], {"bruma": 1}, {"reflejo": "false"}, {"sol": True}):
            with self.subTest(atmosfera=invalido), self.assertRaises(ValueError):
                Atmosfera.leer(invalido)
        with self.assertRaisesRegex(ValueError, "mapa base con agua"):
            Atmosfera(reflejo=True).validar_mapa("clasico")

    def test_camara_del_formulario_y_ediciones_previas(self):
        self.assertEqual(
            leer_camara({"zoom": "alejar", "barrido": "este-oeste"}),
            Camara("alejar", "este-oeste"),
        )
        self.assertEqual(leer_camara({}).segundos_cierre, 0)
        self.assertEqual(leer_camara({"cierre_cenital": True}).segundos_cierre, 4)
        for invalido in (1, "true", None):
            with self.assertRaises(ValueError):
                leer_camara({"cierre_cenital": invalido})
        inicio = dict(este=-0.2, norte=0, azimut=25, elevacion=30, aumento=1.1)
        self.assertEqual(
            leer_camara({"trayectoria": "orbita-derecha", "inicio": inicio}).inicio,
            Posicion(**inicio),
        )
        for posicion in (
            {},
            dict(inicio, este=True),
            dict(inicio, norte=float("nan")),
            dict(inicio, elevacion=0),
            dict(inicio, aumento=10**400),
        ):
            with self.subTest(posicion=posicion), self.assertRaises(ValueError):
                leer_camara({"inicio": posicion})
        with self.assertRaises(ValueError):
            leer_camara({"trayectoria": "inexistente"})

    def test_colores_del_entorno_y_acumulado_del_encuadre(self):
        # El edificio de 1940 queda en el entorno. El de 1900 cae en el recuadro,
        # no tiene altura y ya existía antes del periodo que se representa.
        anios = np.array([1899, 1900, 1940, 1970, 2000])
        xs = [500000, 500020, 500400, 500040, 500060]
        geometrias = np.array([box(x, 4700000, x + 10, 4700010) for x in xs])
        inv = Inventario(np.array(list("abcde")), anios, geometrias, 25830, {})
        entorno = encuadrar(inv, None, None)
        escena = crear(entorno, Volumenes({"a": 5, "c": 6, "d": 7, "e": 8}), 2000)
        self.assertEqual(set(escena.anios), set(anios))

        centro = Transformer.from_crs(25830, 4326, always_xy=True).transform(
            500035, 4700005
        )
        vista = encuadrar(inv, centro, 0.1)
        datos = Descarga(
            Municipio("12345", "Prueba", "", ""), "", "2001", Path("."), "", "", DGC
        )
        with patch("visualizaciones.edificios3d.visor.empaquetar") as empaquetar:
            for activar in (True, False):
                guardar_visor(
                    Path("."),
                    escena,
                    vista,
                    "Prueba",
                    datos,
                    1969,
                    2000,
                    "es",
                    str,
                    "plantas",
                    Camara(),
                    activar,
                )
                cfg = empaquetar.call_args.args[1]
                self.assertEqual(cfg["colores"], COLORES)
                self.assertEqual(cfg["etiquetas"], list(ETIQUETAS))
                self.assertNotIn((1940, 1), cfg["serie"])
                self.assertIn(1940, cfg["anios"])
                # El color y la aparición de todas las superficies comparten estos cortes.
                np.testing.assert_array_equal(
                    np.repeat(cfg["anios"], np.diff([0, *cfg["vertices"]]) // 3),
                    escena.anios,
                )
                if activar:
                    self.assertEqual(cfg["acumulado"], [2] + [3] * 30 + [4])
                else:
                    self.assertNotIn("acumulado", cfg)

    def test_retranqueos_conservan_alturas_de_cada_parte(self):
        base = box(0, 0, 10, 10)
        partes = [(box(0, 0, 7, 10), 6), (box(7, 0, 10, 10), 15)]
        inv = Inventario(np.array(["a"]), np.array([1910]), np.array([base]), 25830, {})
        escena = crear(
            encuadrar(inv, None, None), Volumenes({"a": 15}, {"a": partes}), 2020
        )
        for altura, superficie in [(6, 70), (15, 30)]:
            techo = escena.vertices[(escena.vertices[:, :, 2] == altura).all(axis=1)]
            self.assertAlmostEqual(
                sum(Polygon(t[:, :2]).area for t in techo), superficie
            )

    def test_galeria_bilingue(self):
        from visualizaciones.registro import APLICACIONES

        app = APLICACIONES["edificios3d"]
        motor = (WEB / "motor.js").read_text(encoding="utf-8")
        muestras = app.ficha()["muestras"]
        self.assertEqual(
            [m["nombre"] for m in muestras], ["Barcelona", "Donostia/San Sebastián", "Bilbao", "Brooklyn"]
        )
        for m in muestras:
            for idioma, edicion in [("es", m), ("en", m["en"])]:
                self.assertEqual(edicion["idioma"], idioma)
                self.assertEqual(edicion["revisionColor"], REVISION_COLOR)
                visor = app.ejemplos[edicion["carpeta"]] / "escena.html"
                html = visor.read_text(encoding="utf-8")
                self.assertTrue(motor in html,
                                f"El visor de {edicion['nombre']} ({idioma}) usa un motor antiguo")
                datos = json.loads(visor.with_name("datos.json").read_text(encoding="utf-8"))
                seleccion = edicion["ambitoRecuento"] != "municipio_completo"
                if edicion["nombre"] in ("Bilbao", "Donostia/San Sebastián", "Brooklyn"):
                    self.assertFalse(seleccion)
                    self.assertEqual(edicion["hasta"], 2025)
                    self.assertEqual(datos["atmosfera"], {"rasante": True, "bruma": True, "reflejo": True})
                    self.assertTrue(edicion["cierreCenital"] and edicion["cierreMunicipal"] and edicion["acumulativo"])
                    if edicion["nombre"] == "Brooklyn":
                        self.assertEqual(datos["recuento_al_final"], 326713)
                        self.assertEqual(datos["limite_municipal"]["distrito_nyc"], "nyc-3")
                    else:
                        self.assertIn("vuelo.mp4", edicion["archivos"])
                    self.assertEqual(datos["acumulado_por_anio"]["2025"], datos["recuento_al_final"])
                    self.assertEqual(datos["pausa_entre_cierres_s"], 0.5)
                if edicion["nombre"] == "Brooklyn":
                    nota = "Recuentos del distrito completo" if idioma == "es" else "Counts cover the entire borough"
                elif idioma == "es":
                    nota = "Recuentos del área seleccionada" if seleccion else "Recuentos del municipio completo"
                else:
                    nota = "Counts for the selected area" if seleccion else "Counts for the whole municipality"
                self.assertTrue(f'<small class="ambito">{nota}</small>' in html,
                                f"Nota de ámbito incorrecta en {edicion['nombre']} ({idioma})")
                self.assertTrue(
                    all(
                        (app.ejemplos[edicion["carpeta"]] / f).is_file()
                        for f in edicion["archivos"]
                    )
                )
