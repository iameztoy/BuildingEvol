"""Máscaras XYZ, islas y alineación con el suelo del visor."""

import zlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import mapbox_vector_tile
import numpy as np
from PIL import Image, ImageDraw
from shapely import Polygon, box, LineString

from visualizaciones.edificios.cartografia import (
    BASE_INICIAL,
    DescargaAgua,
    Fondo,
    MUNDO,
    Mascara,
    cargar_fondo,
    mascara,
    validar_base,
    dibujar_mascara,
)
from visualizaciones.edificios.catalogo import Descarga, Municipio
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.fuentes import DGC
from visualizaciones.edificios.generar import Opciones
from visualizaciones.edificios.mapa import encuadrar
from visualizaciones.edificios3d.alturas import Volumenes
from visualizaciones.edificios3d.camara import Camara, Posicion
from visualizaciones.edificios3d.escena import crear
from visualizaciones.edificios3d.lamina import capturar, chrome_local
from visualizaciones.edificios3d.visor import Atmosfera, guardar_visor


class Cartografia(unittest.TestCase):
    def test_tesela_xyz_isla_eje_subterraneo_y_cache_sin_red(self):
        cuerpo = Polygon(
            box(400, 2100, 3800, 4000).exterior.coords,
            [box(1700, 2600, 2300, 3300).exterior.coords],
        )

        def entidad(geometria, **propiedades):
            return {"geometry": geometria, "properties": propiedades}

        pbf = mapbox_vector_tile.encode(
            [
                {"name": "building", "features": [entidad(box(0, 0, 4096, 4096))]},
                {"name": "water", "features": [entidad(cuerpo, **{"class": "lake"})]},
                {
                    "name": "waterway",
                    "features": [
                        entidad(LineString([(20, 1200), (4080, 1200)])),
                        entidad(LineString([(20, 300), (4080, 300)]), brunnel="tunnel"),
                    ],
                },
            ]
        )
        z, x, y = 14, 8101, 6000
        lado = MUNDO / 2**z
        oeste, sur = x * lado - MUNDO / 2, MUNDO / 2 - (y + 1) * lado
        limites = (oeste, sur, oeste + lado, sur + lado)
        with (
            TemporaryDirectory() as tmp,
            patch(
                "visualizaciones.edificios.cartografia.teselas",
                return_value=(z, [(x, y)]),
            ),
        ):
            cliente = MagicMock()
            respuesta = cliente.get.return_value.__enter__.return_value
            respuesta.iter_content.return_value = [pbf]
            descarga = DescargaAgua(Path(tmp), cliente, "muestra")
            resultado = mascara(limites, 3857, (256, 256), descarga)
            cliente.get.assert_called_once()
            recarga = mascara(limites, 3857, (256, 256), descarga)
            cliente.get.assert_called_once()
            self.assertEqual(resultado.imagen.tobytes(), recarga.imagen.tobytes())
            self.assertEqual(resultado.imagen.getpixel((64, 65)), 255)
            self.assertEqual(resultado.imagen.getpixel((125, 75)), 0)  # isla
            self.assertEqual(resultado.imagen.getpixel((64, 181)), 255)  # eje de río
            self.assertEqual(resultado.imagen.getpixel((64, 237)), 0)  # túnel
            ruta = next(Path(tmp).rglob("*.pbf.zlib"))
            self.assertNotIn(
                "building",
                mapbox_vector_tile.decode(zlib.decompress(ruta.read_bytes())),
            )
            ruta.write_bytes(b"error")
            self.assertEqual(
                mascara(limites, 3857, (256, 256), descarga).imagen.tobytes(),
                resultado.imagen.tobytes(),
            )
            self.assertEqual(cliente.get.call_count, 2)

    def test_lago_en_isla_dentro_de_un_anillo_de_agua_estrecho(self):
        anillo = box(0, 0, 100, 100).difference(box(1, 1, 99, 99))
        lago = box(10, 10, 90, 90)
        im = dibujar_mascara((0, 0, 100, 100), (100, 100), [lago, anillo])
        self.assertEqual([im.getpixel((x, 50)) for x in (0, 5, 50)], [255, 0, 255])

    def test_clasico_no_descarga_y_valida_la_eleccion(self):
        self.assertEqual(Opciones("Bilbao").mapa_base, BASE_INICIAL)
        with patch("visualizaciones.edificios.cartografia.sesion") as red:
            self.assertIsNone(cargar_fondo(None, "clasico", Path(".")))
            red.assert_not_called()
        for malo in ([], None, "nada"):
            with self.assertRaisesRegex(ValueError, "mapa base"):
                validar_base(malo)

    @unittest.skipUnless(chrome_local(), "Requiere Chrome o Chromium")
    def test_mascara_y_reflejo_del_agua_en_la_vista_3d(self):
        inv = Inventario(
            np.array(["casa"]),
            np.array([2000]),
            np.array([box(500000, 4700000, 500010, 4700010)]),
            25830,
            {},
        )
        vista = encuadrar(inv, None, 0.1)
        escena = crear(vista, Volumenes({"casa": 6}), 2000)
        imagen = Image.new("L", (256, 256))
        ImageDraw.Draw(imagen).rectangle((0, 0, 255, 127), fill=255)
        vista.fondo = Fondo(
            "mineral",
            "prueba",
            [Mascara(imagen, (0, 0, w, w), 14, []) for w in (300, 2400)],
        )
        datos = Descarga(
            Municipio("12345", "Prueba", "", ""), "", "2025", Path("."), "", "", DGC
        )
        with TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            def ver(elevacion, atmosfera=Atmosfera()):
                camara = Camara(trayectoria="fija", inicio=Posicion(0, 0, 0, elevacion, 1))
                guardar_visor(carpeta, escena, vista, "Prueba", datos, 1999, 2000, "es", str, "", camara,
                              atmosfera=atmosfera)
                html = carpeta / "escena.html"
                html.write_text(html.read_text().replace("</head>",
                    "<style>main{visibility:hidden}#mapa{visibility:visible}</style></head>"))
                with capturar(html, str, (640, 480)) as cuadro:
                    return np.asarray(cuadro(0), dtype=float)

            inicio = ver(85)
            agua = inicio[100:130, 290:350].mean(axis=(0, 1))
            tierra = inicio[330:360, 290:350].mean(axis=(0, 1))
            self.assertGreater(agua[2] - agua[0], 15)
            self.assertGreater(tierra.mean() - agua.mean(), 25)
            # La bruma y el reflejo desaparecen al mirar desde arriba.
            np.testing.assert_array_equal(inicio, ver(85, Atmosfera(bruma=True, reflejo=True)))
            antes = ver(32)
            despues = ver(32, Atmosfera(reflejo=True))
            cambio = despues - antes
            self.assertGreater(cambio[100:130, 290:350].mean(), 4)
            self.assertLess(np.abs(cambio[330:360, 290:350]).mean(), .5)
