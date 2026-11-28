import unittest
import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon, box

from atlas.catalogo import Municipio, municipios, resolver
from atlas.edificios import Inventario, huella
from atlas.generar import Opciones, periodo, validar
from atlas.mapa import COLORES, MAP_H, W, Plano, encuadrar


class Catalogo(unittest.TestCase):
    def test_indice_nombres_acentos_bilingues_y_homonimos(self):
        entrada = ET.fromstring("""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
            <title>Territorial office 03 Alicante</title><link rel="enclosure" href="http://ejemplo.es/03"/>
            <content><div id="scrolltable">03900-ALICANTE/ALACANT<br/>03901-ÁGUILAS<br/></div></content>
            </entry></feed>""")
        ms = municipios(entrada)
        self.assertEqual(resolver("Alacant", ms).codigo, "03900")
        self.assertEqual(resolver("aguilas", ms).codigo, "03901")
        ms.append(Municipio("88888", "ÁGUILAS", "Otra", ""))
        with self.assertRaisesRegex(ValueError, "03901.*88888"):
            resolver("Águilas", ms)
        self.assertEqual(resolver("88888", ms).oficina, "Otra")


class Geometria(unittest.TestCase):
    def test_poligono_con_patio_y_dos_partes(self):
        gml = '<Building xmlns:g="http://www.opengis.net/gml/3.2"><g:Surface><g:patches>'
        for ext, inner in [("0 0 10 0 10 10 0 10 0 0", "3 3 3 5 5 5 5 3 3 3"),
                           ("20 0 22 0 22 2 20 2 20 0", None)]:
            gml += "<g:PolygonPatch>"
            for tipo, ring in (("exterior", ext), ("interior", inner)):
                if ring:
                    gml += f"<g:{tipo}><g:LinearRing><g:posList>{ring}</g:posList></g:LinearRing></g:{tipo}>"
            gml += "</g:PolygonPatch>"
        geom, reparada = huella(ET.fromstring(gml + "</g:patches></g:Surface></Building>"))
        self.assertFalse(reparada)
        self.assertEqual(geom.area, 100)
        self.assertEqual(len(geom.geoms), 2)

    def test_inclusion_por_anio_patio_y_sin_fecha(self):
        exterior = [(0,0),(0,10),(10,10),(10,0),(0,0)]
        p = Polygon(exterior, [[(4,4),(6,4),(6,6),(4,6),(4,4)]])
        geometria = np.array([box(-4,-4,-3,-3), box(4.5,4.5,5.5,5.5), p, box(11,0,13,2)])
        inv = Inventario(np.array(["x","a","b","c"]), np.array([0,1850,1900,2000]), geometria, 25831, {})
        vista = encuadrar(inv, None, None)
        self.assertEqual(vista.sin_fecha, 1)
        self.assertEqual(periodo(vista, Opciones("Prueba", 1850, 2000), "2026"), (1850,2000))
        plano = Plano(vista)
        def px(x,y):
            x0, y0, x1, y1 = vista.limites
            return round((x-x0)*W/(x1-x0)), round((y1-y)*MAP_H/(y1-y0))
        muestras = [(px(5,5),1850,0),(px(2,2),1900,1),(px(12,1),2000,4)]
        for i, (_, anio, _) in enumerate(muestras):
            frame = plano.avanzar(anio)
            for j, (pos, _, grupo) in enumerate(muestras):
                esperado = COLORES[grupo] if j <= i else "#162630"
                actual = frame.getpixel(pos)
                rgb = tuple(bytes.fromhex(esperado[1:]))
                self.assertLess(max(abs(a-b) for a,b in zip(actual,rgb)), 25)

    def test_opciones_incompatibles(self):
        with self.assertRaises(ValueError):
            validar(Opciones("Barcelona", centro=(2.1,41.4)))
        with self.assertRaises(ValueError):
            validar(Opciones("Barcelona", segundos=0))


if __name__ == "__main__":
    unittest.main()
