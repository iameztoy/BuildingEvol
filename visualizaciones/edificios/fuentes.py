"""Procedencia y significado temporal de cada inventario de edificios."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Fuente:
    nombre: str
    credito: str
    producto: str
    catalogo: str
    licencia: str
    campo: str
    fecha: str


DGC = Fuente(
    "Dirección General del Catastro, INSPIRE Buildings", "Dirección General del Catastro", "INSPIRE BU",
    "https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml",
    "https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf",
    "dateOfConstruction/DateOfEvent/beginning", "Año de la unidad constructiva más antigua",
)
BIZKAIA = Fuente(
    "Diputación Foral de Bizkaia, INSPIRE Buildings", "©Bizkaiko Foru Aldundia", "INSPIRE BU",
    "https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml",
    "https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml",
    "dateOfConstruction/DateOfEvent/end", "Año de fin de construcción",
)
GIPUZKOA = Fuente(
    "Diputación Foral de Gipuzkoa, B5M Edificios", "Diputación Foral de Gipuzkoa", "B5M",
    "https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios",
    "https://b5m.gipuzkoa.eus/web5000/es/informacion-legal",
    "DATE_CONSTRUCTION", "Año de construcción registrado en B5M",
)
