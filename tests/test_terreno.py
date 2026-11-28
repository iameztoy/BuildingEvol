"""Relieve por teselas, geometría sobre pendientes y cámara durante el cierre."""

import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from pyproj import Transformer
from shapely import box

from atlas.camara import Camara, Posicion
from atlas.idiomas import traductor
from atlas.terreno import Terreno, cargar_terreno, decodificar, leer_tesela
from visualizaciones.edificios.cartografia import Fondo, Mascara, nivelar_mar, teselas
from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.lamina import capturar, chrome_local
from visualizaciones.edificios3d.visor import guardar_visor


class Relieve(unittest.TestCase):
    def test_terrarium_cotas_negativas_nodata_y_cache(self):
        pixeles = np.tile(np.uint8([127, 248, 128, 255]), (256, 256, 1))
        pixeles[0, 1] = [0, 0, 0, 0]
        memoria = BytesIO()
        Image.fromarray(pixeles).save(memoria, "PNG")
        png = memoria.getvalue()
        alturas = decodificar(png)
        self.assertEqual(alturas[0, 0], -7.5)
        self.assertTrue(np.isnan(alturas[0, 1]))
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            archivo = cache / "terrarium/9/1/2.png"
            archivo.parent.mkdir(parents=True)
            archivo.write_bytes(b"PNG incompleto")
            cliente = MagicMock()
            cliente.get.return_value.__enter__.return_value.iter_content.return_value = [
                png
            ]
            leer_tesela(9, 1, 2, cache, cliente)
            cliente.get.assert_called_once()
            sin_red = Mock()
            guardada, n = leer_tesela(9, 1, 2, cache, sin_red)
            sin_red.get.assert_not_called()
            np.testing.assert_equal(guardada, alturas)
            self.assertEqual(n, len(png))

    def test_crs_austral_antimeridiano_y_limite_polar(self):
        x, y = Transformer.from_crs(4326, 32760, always_xy=True).transform(
            179.999, -16.7
        )
        limites = (x - 1000, y - 1000, x + 1000, y + 1000)
        with patch(
            "atlas.terreno.leer_tesela", return_value=(np.full((256, 256), -12.0), 100)
        ):
            terreno = cargar_terreno(limites, 32760, Path("."))
        self.assertTrue((terreno.cotas == -24).all())
        self.assertLessEqual(len(terreno.teselas), 9)
        for zoom, indices in [
            (terreno.zoom, terreno.teselas),
            teselas(terreno.limites, 32760),
        ]:
            self.assertGreater(zoom, 6)
            self.assertTrue({0, 2**zoom - 1}.issubset({x for x, _ in indices}))
        with self.assertRaisesRegex(ValueError, "cobertura"):
            cargar_terreno((-100, -100, 100, 100), 3413, Path("."))
        with self.assertRaisesRegex(ValueError, "metros"):
            cargar_terreno((-2, 43, -1, 44), 4326, Path("."))

    def setUp(self):
        # Una ladera a cada lado del valle y una cresta al sur del objetivo de la cámara.
        x, y = 500000, 4700000
        filas, cols = np.indices((9, 9))
        cotas = np.abs(cols - 4) * 8 + np.where(filas == 6, 140, 0)
        self.terreno = Terreno(
            cotas.astype(np.int16),
            (x - 100, y - 100, x + 100, y + 100),
            25830,
            12,
            [],
            0,
        )
        inv = Inventario(
            np.array(["plano", "casa"]),
            np.array([1900, 2000]),
            np.array(
                [box(x - 36, y - 31, x - 4, y - 3), box(x + 4, y + 3, x + 36, y + 31)]
            ),
            25830,
            {},
        )
        self.vista = encuadrar(inv, None, 0.10)
        self.escena = crear(self.vista, Volumenes({"casa": 7}), 2000, self.terreno)

    def test_mar_a_cero_y_depresion_terrestre(self):
        self.terreno.cotas.fill(-20)
        mar = Image.new("L", (9, 9))
        mar.paste(255, (0, 0, 4, 9))
        capa = Mascara(mar, self.terreno.limites, 7, [(1, 1)])
        with (
            patch("visualizaciones.edificios.cartografia.edicion", return_value="2026"),
            patch(
                "visualizaciones.edificios.cartografia.mascara", return_value=capa
            ) as obtener,
        ):
            nivelar_mar(self.terreno, Path("."))
        self.assertTrue(obtener.call_args.kwargs["solo_mar"])
        self.assertTrue((self.terreno.cotas[:, :4] == 0).all())
        self.assertTrue((self.terreno.cotas[:, 4:] == -20).all())
        self.assertEqual(self.terreno.costa["edicion"], "2026")

    def test_huella_completa_en_el_borde_de_la_malla(self):
        x, y, _, _ = self.terreno.limites
        huella = box(x - 45, y - 15, x + 46, y + 49)
        trozos = list(self.terreno.facetas(huella))
        self.assertAlmostEqual(sum(t.area for t in trozos), huella.area)

    @unittest.skipUnless(chrome_local(), "La prueba del material usa Chromium")
    def test_tonos_de_tierra_respetan_el_agua_en_el_render(self):
        # Agua en la mitad oeste, tierra en la mitad este. El suelo cubre incluso las esquinas.
        agua = Image.new("L", (256, 256))
        agua.paste(255, (0, 0, 128, 256))
        self.vista.fondo = Fondo(
            "oscuro",
            "prueba",
            [Mascara(agua, (0, 0, ancho, ancho), 12, []) for ancho in (300, 2400)],
        )
        self.terreno.cotas.fill(0)
        camara = Camara(cierre_cenital=True)
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            datos = Descarga(
                Municipio("12345", "Valle", "", ""), "", "2025", carpeta, "", "", DGC
            )
            cuadros = []
            for tono in ("grafito", "mineral"):
                guardar_visor(
                    carpeta,
                    self.escena,
                    self.vista,
                    "Valle",
                    datos,
                    1800,
                    1890,
                    "es",
                    str,
                    "",
                    camara,
                    terreno=self.terreno,
                    tono_terreno=tono,
                )
                archivo = carpeta / "escena.html"
                archivo.write_text(
                    archivo.read_text().replace(
                        "</head>",
                        "<style>main{visibility:hidden}#mapa{visibility:visible}</style></head>",
                    )
                )
                with capturar(archivo, str, (640, 480)) as dibujar:
                    cuadros.append(np.asarray(dibujar(2), dtype=float))
        oscuro, claro = cuadros
        for y in (15, 235, 450):
            mar = np.s_[y : y + 10, 12:32]
            ladera = np.s_[y : y + 10, 608:628]
            self.assertLess(np.abs(oscuro[mar] - claro[mar]).mean(), 9)
            self.assertGreater(oscuro[ladera].mean() - oscuro[mar].mean(), 10)
            self.assertGreater(claro[ladera].mean() - oscuro[ladera].mean(), 45)

    def test_cubierta_horizontal_fachadas_y_huella_adaptada(self):
        triangulos = self.escena.vertices
        cubierta = triangulos[(triangulos[:, :, 2] == 7).all(axis=1)]
        self.assertEqual(np.ptp(cubierta[:, :, 3]), 0)
        for pared in triangulos[(triangulos[:, :, 2] == 7).any(axis=1)]:
            pie = pared[pared[:, 2] == 0]
            self.assertTrue(
                (pie[:, 3] <= self.terreno.altura(pie[:, 0], pie[:, 1])).all()
            )
        planas = triangulos[self.escena.anios == 1900]
        centros = planas.mean(axis=1)
        np.testing.assert_allclose(
            centros[:, 3],
            self.terreno.altura(centros[:, 0], centros[:, 1]) + 0.08,
            atol=0.0001,
        )

    @unittest.skipUnless(chrome_local(), "La prueba de cámara usa Chromium")
    def test_camara_sobre_cresta_y_cenital_sin_red(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            carpeta = Path(tmp)
            datos = Descarga(
                Municipio("12345", "Valle", "", ""), "", "2025", carpeta, "", "", DGC
            )
            camara = Camara(
                inicio=Posicion(0, 0, 0, 12, 1.4),
                trayectoria="fija",
                cierre_cenital=True,
            )
            guardar_visor(
                carpeta,
                self.escena,
                self.vista,
                "Valle",
                datos,
                1900,
                2000,
                "en",
                traductor("en"),
                "",
                camara,
                True,
                terreno=self.terreno,
            )
            navegador = pw.chromium.launch(
                executable_path=chrome_local(),
                chromium_sandbox=True,
                args=["--enable-unsafe-swiftshader"],
            )
            pagina = navegador.new_page(
                viewport={"width": 800, "height": 600}, offline=True
            )
            errores = []
            pagina.on("pageerror", lambda e: errores.append(str(e)))
            pagina.on(
                "console",
                lambda m: errores.append(m.text) if m.type == "error" else None,
            )
            pagina.goto((carpeta / "escena.html").as_uri() + "#export")
            pagina.wait_for_function("() => window.atlasFilm || window.atlasError")
            self.assertIsNone(pagina.evaluate("window.atlasError || null"))
            muestras = pagina.evaluate("""async () => {
              const prototipo = AtlasThree.PerspectiveCamera.prototype, original = prototipo.updateProjectionMatrix;
              let camera;
              prototipo.updateProjectionMatrix = function() {original.call(this); camera = this;};
              const relieve = await crearRelieve(cfg.terreno);
              return [0,1,1.25,1.5,1.75,2].map(t => {
                atlasFilm(t);
                const {x,y,z} = camera.position;
                return [y, relieve.cota(x,-z), document.querySelector('#cantidad').textContent,
                        camera.projectionMatrix.elements[11]];
              });
            }""")
            self.assertTrue(all(y > suelo + 1 for y, suelo, _, _ in muestras))
            self.assertGreater(muestras[0][0], 70)
            self.assertEqual([m[2] for m in muestras], ["1", "2", "2", "2", "2", "2"])
            self.assertEqual(muestras[-1][3], 0)
            self.assertEqual(errores, [])
            navegador.close()
