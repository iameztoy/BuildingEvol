"""Ámbito fijo de los recuentos al mover la cámara y al cruzar el límite del área."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from shapely import box

from atlas.camara import CamaraPlana, InicioPlano, leer_camara
from visualizaciones.edificios.edificios import Inventario
from visualizaciones.edificios.generar import exportar_video
from visualizaciones.edificios.mapa import Plano, encuadrar, nota_recuentos, serie_acumulada, validar_ambito


class AmbitoUrbano(TestCase):
    def test_ambitos_admitidos(self):
        for opcion in ("encuadre", "municipio"):
            self.assertEqual(validar_ambito(opcion), opcion)
        for opcion in (None, "barrio", True, {}):
            with self.subTest(opcion=opcion), self.assertRaises(ValueError):
                validar_ambito(opcion)

    def setUp(self):
        # Los extremos sin fecha centran el recuadro de 100 m en (500000, 4700000).
        def casa(x, y, ancho):
            return box(500000 + x, 4700000 + y, 500000 + x + ancho, 4700000 + y + 2)
        inv = Inventario(np.array(["o", "e", "s", "a", "b", "c", "d"]), np.array([0, 0, 0, 1890, 2000, 2010, 2020]),
                         np.array([casa(-200,-51,2), casa(198,49,2), casa(-5,0,3), casa(3,0,5),
                                   casa(49,0,8), casa(50,0,5), casa(55,0,5)]), 25830, {})
        self.vista = encuadrar(inv, None, .1)

    def test_interseccion_con_superficie_y_alcance_bilingue(self):
        self.assertEqual(self.vista.ids.tolist(), ["a", "b"])
        self.assertEqual(self.vista.sin_fecha, 1)
        self.assertEqual(serie_acumulada(self.vista.anios, 1999, 2001), [1, 2, 2])
        for detalle, es, en in [(True, "área seleccionada", "selected area"), (False, "municipio completo", "whole municipality")]:
            self.assertIn(es, nota_recuentos(detalle, "es"))
            self.assertIn(en, nota_recuentos(detalle, "en"))

    def test_movimiento_seguido_del_plano_general(self):
        camara = CamaraPlana(zoom="acercar", trayectoria="recorrido", inicio=InicioPlano(.27,.60,1.7), cierre_cenital=True)
        capturas = []

        def secuencia(_, portada, dibujar, primero, ultimo, segundos, fps, **opciones):
            self.assertEqual((primero, ultimo, segundos, fps, opciones["segundos_extra"]), (0, 12, 5, 2, 4))
            for i in range(ultimo + 1):
                dibujar(i)

        avanzar = Plano.avanzar
        def registrar(plano, anio, ventana):
            capturas.append((anio, ventana))
            return avanzar(plano, anio, ventana)

        with patch("visualizaciones.edificios.generar.secuencia", secuencia), patch.object(Plano, "avanzar", registrar):
            exportar_video(Path("."), self.vista, "Prueba", "2025", 1890, 2020, 5, fps=2, camara=camara)
        fotogramas = capturas[1:]  # Descartar la portada.
        primero, ultimo = camara.extremos()
        self.assertEqual(fotogramas[0], (1890, primero))
        self.assertEqual(fotogramas[4], (2020, ultimo))
        self.assertTrue(all(anio == 2020 for anio, _ in fotogramas[4:]))
        anchos = [v[2]-v[0] for _, v in fotogramas[4:]]
        self.assertTrue(all(a < b for a,b in zip(anchos,anchos[1:])))
        self.assertEqual(fotogramas[-1][1], (0,0,1,1))

    def test_validacion_y_compatibilidad_de_la_camara_plana(self):
        self.assertEqual(leer_camara({}, plana=True).extremos(), ((0,0,1,1), (0,0,1,1)))
        for desc in ({"trayectoria":"orbita-derecha"}, {"inicio":{"x":False,"y":.5,"aumento":2}},
                     {"inicio":{"x":.3,"y":.5,"aumento":8}}, {"cierre_cenital":1}):
            with self.subTest(desc=desc), self.assertRaises(ValueError):
                leer_camara(desc, plana=True)
